"""Local stand-ins for a CRM, a service desk and an older billing system.

They copy the request shapes of the Salesforce REST API and the ServiceNow Table API for the
calls this project uses, plus an XML billing API of my own. All records are invented.
Data lives in memory and resets on restart. The /control routes exist only for demos and tests.
"""
import copy
import hashlib
import hmac
import json
import os
import re
import secrets
import threading
import time
import xml.etree.ElementTree as ET
from datetime import date, datetime, timezone
from pathlib import Path

import httpx
from defusedxml.ElementTree import fromstring as safe_parse
from fastapi import FastAPI, Request, Response
from fastapi.responses import JSONResponse
from fastapi.templating import Jinja2Templates

from . import idp

HUB = os.getenv("HUB_URL", "http://127.0.0.1:8000")
SECRET = os.getenv("WEBHOOK_SECRET", "sandbox-webhook-secret")
SEED = json.loads((Path(__file__).parent / "seed.json").read_text())
app = FastAPI(title="Sandbox systems")
app.include_router(idp.router)
templates = Jinja2Templates(directory=Path(__file__).parent)
S, lock = {}, threading.RLock()


def reset():
    S.clear()
    S.update(copy.deepcopy(SEED))
    S.update(desk={"customer_account": {}, "customer_contact": {}, "sn_customerservice_case": {}},
             tokens={}, down={}, drop_reply={}, webhooks_off=False, locked=[], hidden=[], calls={"crm": 0, "servicedesk": 0, "billing": 0})
    for o in S["Opportunity"].values():
        o["CloseDate"] = date.today().isoformat()


reset()


@app.middleware("http")
async def faults(request: Request, call_next):
    """Pretend a system is down, or do the work and then lose the reply."""
    system = request.url.path.split("/")[1]
    if system in S["calls"]:
        S["calls"][system] += 1
        if S["down"].get(system, 0) > 0:
            S["down"][system] -= 1
            return JSONResponse({"error": "maintenance"}, 503)
    response = await call_next(request)
    if request.method == "POST" and "token" not in request.url.path and S["drop_reply"].get(system, 0) > 0:
        S["drop_reply"][system] -= 1
        return JSONResponse({"error": "gateway timeout"}, 504)
    return response


def signed_post(path, payload):
    body = json.dumps(payload).encode()
    ts = str(int(time.time()))
    sig = hmac.new(SECRET.encode(), ts.encode() + b"." + body, hashlib.sha256).hexdigest()
    try:
        return httpx.post(HUB + path, content=body, timeout=5,
                          headers={"X-Timestamp": ts, "X-Signature": sig, "Content-Type": "application/json"}).status_code
    except httpx.TransportError:
        return "hub not reachable"


async def issue_token(request, system):
    form = await request.form()
    if (form.get("client_id"), form.get("client_secret")) != (f"sandbox-{system}-client", f"sandbox-{system}-secret"):
        return JSONResponse({"error": "invalid_client"}, 401)
    token = secrets.token_urlsafe(24)
    S["tokens"][token] = system
    return {"access_token": token, "token_type": "Bearer", "expires_in": 1800}


def allowed(request, system):
    return S["tokens"].get(request.headers.get("authorization", "").removeprefix("Bearer ")) == system


# ---- CRM (Salesforce REST shape) ----
CRM = "/crm/services/data/{version}"
EXPIRED = [{"message": "Session expired or invalid", "errorCode": "INVALID_SESSION_ID"}]


@app.post("/crm/services/oauth2/token")
async def crm_token(request: Request):
    return await issue_token(request, "crm")


@app.get(CRM + "/sobjects/{kind}/describe")
def crm_describe(request: Request, version: str, kind: str):
    if not allowed(request, "crm"):
        return JSONResponse(EXPIRED, 401)
    return {"name": kind, "fields": [{"name": f, "updateable": f != "Id" and f not in S["locked"]} for f in next(iter(S[kind].values())) if f not in S["hidden"]]}


@app.get(CRM + "/sobjects/{kind}/{rid}")
def crm_get(request: Request, version: str, kind: str, rid: str):
    if not allowed(request, "crm"):
        return JSONResponse(EXPIRED, 401)
    if rid not in S.get(kind, {}):
        return JSONResponse([{"message": "The requested resource does not exist", "errorCode": "NOT_FOUND"}], 404)
    return S[kind][rid]


@app.patch(CRM + "/sobjects/{kind}/{rid}")
async def crm_patch(request: Request, version: str, kind: str, rid: str):
    if not allowed(request, "crm"):
        return JSONResponse(EXPIRED, 401)
    fields = await request.json()
    unknown = set(fields) - set(S[kind][rid])
    if unknown:
        return JSONResponse([{"message": f"No such column '{sorted(unknown)[0]}'", "errorCode": "INVALID_FIELD"}], 400)
    S[kind][rid].update(fields)
    return Response(status_code=204)


@app.get(CRM + "/query")
def crm_query(request: Request, version: str, q: str):
    """Understands only the two queries the hub sends."""
    if not allowed(request, "crm"):
        return JSONResponse(EXPIRED, 401)
    if m := re.search(r"FROM Contact WHERE AccountId = '(\w+)'", q):
        rows = [c for c in S["Contact"].values() if c["AccountId"] == m[1]][:1]
    elif "FROM Opportunity WHERE StageName = 'Closed Won'" in q:
        rows = [{"Id": o["Id"]} for o in S["Opportunity"].values() if o["StageName"] == "Closed Won"]
    else:
        return JSONResponse([{"message": "unexpected token", "errorCode": "MALFORMED_QUERY"}], 400)
    return {"totalSize": len(rows), "done": True, "records": rows}


# ---- Service desk (ServiceNow Table API shape) ----
@app.post("/servicedesk/oauth_token.do")
async def desk_token(request: Request):
    return await issue_token(request, "desk")


@app.get("/servicedesk/api/now/table/{table}")
def desk_list(request: Request, table: str, sysparm_query: str = "", sysparm_limit: int = 100):
    if not allowed(request, "desk"):
        return JSONResponse({"error": {"message": "User Not Authenticated"}, "status": "failure"}, 401)
    if table not in S["desk"]:
        return JSONResponse({"error": {"message": "Invalid table"}, "status": "failure"}, 400)
    field, _, value = sysparm_query.partition("=")
    return {"result": [r for r in S["desk"][table].values() if not field or r.get(field) == value][:sysparm_limit]}


@app.post("/servicedesk/api/now/table/{table}", status_code=201)
async def desk_create(request: Request, table: str):
    if not allowed(request, "desk"):
        return JSONResponse({"error": {"message": "User Not Authenticated"}, "status": "failure"}, 401)
    with lock:
        record = {**await request.json(), "sys_id": secrets.token_hex(16)}
        if table == "sn_customerservice_case":
            record.update(number=f"CS{len(S['desk'][table]) + 1041:07}", state="1")
        S["desk"][table][record["sys_id"]] = record
    return {"result": record}


# ---- Billing (XML) ----
def xml(tag, records):
    root = ET.Element(tag)
    for r in records:
        node = ET.SubElement(root, "customer") if tag == "customers" else root
        for k, v in r.items():
            ET.SubElement(node, k).text = v
    return ET.tostring(root, encoding="unicode")


def xml_error(code, message):
    return Response(f"<error><code>{code}</code><message>{message}</message></error>", code, media_type="application/xml")


@app.get("/billing/customers")
def billing_search(request: Request, name: str = "", postalCode: str = ""):
    if request.headers.get("x-api-key") != "sandbox-billing-key":
        return xml_error(401, "Invalid key")
    rows = [c for c in S["billing"].values()
            if not (name or postalCode) or (name and name.lower() in c["companyName"].lower()) or (postalCode and c["postalCode"] == postalCode)]
    return Response(xml("customers", rows), media_type="application/xml")


@app.post("/billing/customers")
async def billing_create(request: Request):
    if request.headers.get("x-api-key") != "sandbox-billing-key":
        return xml_error(401, "Invalid key")
    try:
        data = {n.tag: n.text or "" for n in safe_parse(await request.body())}
    except ET.ParseError:
        return xml_error(400, "Not valid XML")
    if not data.get("companyName") or not data.get("externalRef"):
        return xml_error(422, "companyName and externalRef are required")
    if " " in data.get("postalCode", ""):
        return xml_error(422, "postalCode must not contain spaces")
    with lock:
        for c in S["billing"].values():
            if c["externalRef"] == data["externalRef"]:
                return Response(xml("customer", [c]), 200, media_type="application/xml")
        cid = f"BC-{2200 + len(S['billing']) + 1}"
        S["billing"][cid] = {"id": cid, **data}
    return Response(xml("customer", [S["billing"][cid]]), 201, media_type="application/xml")


# ---- Demo controls ----
@app.post("/control/reset")
def control_reset():
    reset()
    return {"ok": True}


@app.post("/control/close/{opp_id}")
def close_deal(opp_id: str):
    S["Opportunity"][opp_id]["StageName"] = "Closed Won"
    return {"webhook": "not sent" if S["webhooks_off"] else signed_post("/webhooks/crm", {"opportunity_id": opp_id})}


@app.post("/control/case/{number}/{state}")
def move_case(number: str, state: str):
    case = next(c for c in S["desk"]["sn_customerservice_case"].values() if c["number"] == number)
    case["state"] = state
    return {"webhook": signed_post("/webhooks/servicedesk", {
        "case_number": number, "state": state, "updated_at": datetime.now(timezone.utc).isoformat()})}


@app.post("/control/fault")
async def fault(request: Request):
    """{"down": {"billing": 3}} fails the next 3 calls. {"drop_reply": {"billing": 1}} works but loses the reply."""
    body = await request.json()
    S["down"].update(body.get("down", {}))
    S["drop_reply"].update(body.get("drop_reply", {}))
    S["webhooks_off"] = body.get("webhooks_off", S["webhooks_off"])
    S["locked"], S["hidden"] = body.get("locked", S["locked"]), body.get("hidden", S["hidden"])
    if body.get("expire_tokens"):
        S["tokens"].clear()
    return {"ok": True}


NAMES = ["Alder", "Birchmount", "Clearwell", "Dunmore", "Elmhurst", "Fairlawn", "Glenrock", "Hawthorn", "Ironbridge", "Juniper", "Kestrel", "Larkspur"]
TRADES = ["Dairy", "Printing", "Pharmacy", "Curling Club", "Brewing", "Seafoods", "Laundry", "Robotics"]


@app.post("/control/scenario")
async def scenario(request: Request):
    """Add a fresh invented customer, so checks never depend on or disturb the demo records."""
    kind = (await request.json()).get("kind", "clean")
    with lock:
        n = len(S["Account"]) + 1
        name = f"{NAMES[n % len(NAMES)]} {TRADES[n * 5 % len(TRADES)]} {n}"
        a, c, o = (f"{p}SBX{n:09}" for p in ("001", "003", "006"))
        code = f"M{n % 9 + 1}K 4T{n % 10}"
        S["Account"][a] = dict(Id=a, Name=f"{name} Limited", BillingStreet=f"{n} Test Road", BillingCity="Toronto", BillingState="ON", BillingPostalCode=code,
                               BillingCountry="Canada", Phone=f"647-555-{n:04}", Billing_Customer_Id__c=None, Service_Account_Id__c=None, Onboarding_Case__c=None, Onboarding_Status__c=None)
        S["Contact"][c] = dict(Id=c, AccountId=a, FirstName="Test", LastName="Contact", Email="" if kind == "no_email" else f"site{n}@example.com", Phone="")
        S["Opportunity"][o] = dict(Id=o, AccountId=a, Name="Proof of concept", Amount=1000, CloseDate=date.today().isoformat(), StageName="Negotiation")
        if kind == "lookalike":
            b = f"BC-{2200 + len(S['billing']) + 1}"
            S["billing"][b] = dict(id=b, externalRef="", companyName=f"{name} Ltd", street=f"{n} Test Rd", city="Toronto", region="ON", postalCode=code.replace(" ", ""),
                                   country="Canada", phone="", billingEmail="")
    return {"account_id": a, "opportunity_id": o}


@app.post("/control/count")
async def count(request: Request):
    ref = (await request.json())["account_id"]
    ids = [i for i, r in S["desk"]["customer_account"].items() if r["u_crm_id"] == ref]
    return {"billing": sum(c["externalRef"] == ref for c in S["billing"].values()), "desk_accounts": len(ids),
            "cases": sum(c["account"] in ids for c in S["desk"]["sn_customerservice_case"].values())}


@app.post("/control/contact/{account_id}")
async def fix_contact(account_id: str, request: Request):
    next(c for c in S["Contact"].values() if c["AccountId"] == account_id).update(await request.json())
    return {"ok": True}


@app.get("/control/state")
def state():
    return {k: S[k] for k in ("Account", "Contact", "Opportunity", "billing", "desk", "calls", "down")}


@app.get("/")
def screen(request: Request):
    rows = []
    for o in [o for o in S["Opportunity"].values() if o["Name"] != "Proof of concept"]:
        a = S["Account"][o["AccountId"]]
        rows.append({"opp": o, "account": a,
                     "billing": S["billing"].get(a["Billing_Customer_Id__c"] or "") or next((c for c in S["billing"].values() if c["externalRef"] == a["Id"]), None),
                     "case": next((c for c in S["desk"]["sn_customerservice_case"].values() if c["correlation_id"] == o["Id"]), None)})
    return templates.TemplateResponse(request, "screen.html", {"rows": rows, "hub": HUB, "down": S["down"]})
