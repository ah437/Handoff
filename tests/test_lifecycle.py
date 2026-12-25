"""Sign-in, roles, pre-sales, launch, settings, support and customer health."""
import base64
import hashlib
import hmac
import json
import time
from datetime import datetime, timedelta, timezone
from urllib.parse import parse_qs, urlparse

import httpx
import pytest
from psycopg.types.json import Jsonb

from conftest import HUB, LOGIN, SANDBOX
from hub import assess, assist, config, db, success, support
from test_flows import signed

HTML = {"accept": "text/html"}


def sign_in(who):
    c = httpx.Client(base_url=HUB, headers=HTML, follow_redirects=False)
    to_idp = c.get("/auth/start").headers["location"]
    back = httpx.get(f"{to_idp}&person={who}").headers["location"]
    r = c.get(back)
    c.callback, c.first = back, r
    return c


# ---- Sign-in and roles ----

def test_sign_in_with_each_role():
    billing = sign_in("priya")
    assert billing.first.headers["location"] == "/"
    page = billing.get("/").text
    assert "Priya Raman, Billing" in page and 'href="/reviews"' in page and 'href="/discover"' not in page


def test_visitor_is_sent_to_sign_in():
    r = httpx.get(HUB + "/", headers=HTML)
    assert r.status_code == 303 and r.headers["location"] == "/login"


def test_person_without_a_group_is_refused():
    c = sign_in("alex")
    assert c.first.status_code == 403 and "a Handoff group" in c.first.text
    assert c.get("/").status_code == 303


def test_sign_in_link_cannot_be_reused_or_moved():
    c = sign_in("elise")
    assert c.get(c.callback).status_code == 400  # same browser, second use
    assert httpx.get(c.callback, headers=HTML).status_code == 400  # another browser
    assert c.get("/auth/callback?code=x&state=wrong").status_code == 400


def test_identity_provider_checks_the_pkce_verifier():
    c = httpx.Client(base_url=HUB)
    back = httpx.get(c.get("/auth/start").headers["location"] + "&person=elise").headers["location"]
    code = parse_qs(urlparse(back).query)["code"][0]
    r = httpx.post(f"{SANDBOX}/idp/token", data=dict(grant_type="authorization_code", code=code, redirect_uri=f"{HUB}/auth/callback", client_id="handoff-console", client_secret="sandbox-oidc-secret", code_verifier="guess"))
    assert r.status_code == 400


@pytest.mark.parametrize("who,method,path,expected", [
    ("tom", "POST", "/reviews/1/link", 403), ("marcus", "GET", "/settings", 403), ("dana", "GET", "/support", 403),
    ("dana", "GET", "/success", 200), ("elise", "GET", "/launch", 200), ("priya", "POST", "/runs/1/retry", 403), ("marcus", "GET", "/api/success", 403)])
def test_roles_are_enforced_on_the_server(who, method, path, expected):
    assert sign_in(who).request(method, path).status_code == expected


def test_reviewer_name_is_recorded(env):
    env.close("harbor")
    env.wait("needs_review")
    sign_in("priya").post("/reviews/1/link")
    env.wait("completed")
    assert db.one("SELECT decided_by FROM reviews")["decided_by"] == "Priya Raman"
    assert db.one("SELECT role FROM activity WHERE action = 'Decided a duplicate'")["role"] == "billing"


def test_base64_signature_accepted(env):
    env.fault(webhooks_off=True)
    env.close("cedar")
    body, ts = json.dumps({"opportunity_id": env.OPP["cedar"]}).encode(), str(int(time.time()))
    digest = hmac.new(b"sandbox-webhook-secret", ts.encode() + b"." + body, hashlib.sha256).digest()
    r = httpx.post(f"{HUB}/webhooks/crm", content=body, headers={"X-Timestamp": ts, "X-Signature": base64.b64encode(digest).decode()})
    assert r.status_code == 202


# ---- Discover ----

GOOD = dict(company="Test Co", contracts_per_month=45, minutes_per_contract=65, rework_percent=12, rework_minutes=90, hourly_cost=42, days_to_first_contact=3.5,
            systems=3, crm_api=True, billing_api=True, desk_api=True, duplicates_hurt=True, has_it_owner=True)


@pytest.mark.parametrize("change,verdict", [
    ({}, "good_fit"), ({"has_it_owner": False}, "fit_with_risk"), ({"billing_api": False}, "not_ready"), ({"contracts_per_month": 5}, "too_small"),
    ({"duplicates_hurt": False, "systems": 2}, "simpler_tool"), ({"minutes_per_contract": 8, "rework_percent": 0}, "too_small")])
def test_recommendation_can_say_no(change, verdict):
    assert assess.recommend(assess.Answers(**{**GOOD, **change}))[0] == verdict


def test_business_case_by_hand():
    expected = assess.business_case(assess.Answers(**GOOD))["scenarios"][1]
    # 540 contracts: today 65 + 0.12*90 = 75.8 min, after 12 + 0.04*90 = 15.6 min, so 60.2 min saved each
    assert expected["hours_saved"] == pytest.approx(540 * 60.2 / 60)
    assert expected["net"] == pytest.approx(540 * 60.2 / 60 * 42 - 4200)


def test_never_claims_savings_that_cannot_exist():
    case = assess.business_case(assess.Answers(**{**GOOD, "minutes_per_contract": 1, "rework_percent": 0}))
    assert all(s["hours_saved"] == 0 for s in case["scenarios"])


def test_discovery_page_round_trip(env):
    form = {k: ("true" if v is True else v) for k, v in GOOD.items()}
    r = env.post("/discover", data=form)
    page = httpx.get(HUB + r.headers["location"], auth=LOGIN).text
    assert "Good fit" in page and "12 months" in page and "caught" in page
    assert env.post("/discover", data={**form, "contracts_per_month": 0}).status_code == 422


# ---- Prove ----

def test_proof_of_concept_passes_and_records_evidence(env):
    env.post("/prove")
    end = time.time() + 30
    while time.time() < end and (db.one("SELECT status FROM poc_runs") or {}).get("status") != "finished":
        time.sleep(.1)
    results = db.one("SELECT results FROM poc_runs")["results"]
    assert [r["name"] for r in results if not r["passed"]] == [] and len(results) == 6
    assert "try 2" in results[3]["evidence"]


def test_proof_of_concept_can_fail(env, monkeypatch):
    from hub import poc
    monkeypatch.setattr(poc, "copies", lambda a: {"billing": 2, "desk_accounts": 1, "cases": 1})
    with pytest.raises(AssertionError):
        poc.no_second_customer(HUB)


# ---- Launch and settings ----

def checks(env):
    env.post("/launch/checks")
    return {c["name"]: c for c in db.one("SELECT results FROM preflight_runs ORDER BY id DESC LIMIT 1")["results"]}


def test_connection_checks_find_real_problems(env):
    c = checks(env)
    assert c["CRM fields"]["ok"] and c["Service desk tables"]["ok"] and not c["Secrets replaced"]["ok"]
    env.fault(hidden=["Onboarding_Case__c"])
    assert checks(env)["CRM fields"]["detail"] == "Missing on Account: Onboarding_Case__c"
    env.fault(hidden=[], locked=["Onboarding_Status__c"])
    assert "Can't write to" in checks(env)["CRM fields"]["detail"]


def test_launch_lists_blockers_until_signed(env):
    page = httpx.get(f"{HUB}/launch", auth=LOGIN).text
    assert "Run the connection checks" in page and "Billing and service desk trained" in page
    env.post("/launch/sign/training")
    assert db.one("SELECT signed_by FROM signoffs")["signed_by"] == "admin"


def upload(env, text):
    return env.post("/launch/data", files={"upload": ("c.csv", text)}).text


def test_customer_file_check(env):
    page = upload(env, "name,street,city,postal_code,phone,email\n"
                       "Cedar Point,1 A St,Ajax,L1S 2J1,,a@b.example\nCedar Point Inc,1 A St,Ajax,L1S2J1,,a@b.example\n"
                       "Harbor Foods,88 Wharf St,Hamilton,L8L 1K3,,x@y.example\n,2 B St,Ajax,L1S 2J1,,bad\n<script>x</script>,3 C St,Ajax,L1S 2J9,,z@z.example\n")
    assert "Looks like row 2, Cedar Point" in page
    assert "May already be billing customer BC-2201" in page
    assert "No name. Email address looks wrong" in page
    assert "<script>x" not in page
    assert "Missing columns: street" in upload(env, "name,city,postal_code,phone,email\nA,B,C,D,E\n")
    assert "no customers in it" in upload(env, "name,street,city,postal_code,phone,email\n")


def test_rule_change_is_tried_then_used(env):
    env.close("harbor")
    env.wait("needs_review")
    env.post("/reviews/1/create")  # a person says they are different companies
    env.wait("completed")
    page = httpx.get(f"{HUB}/settings?auto=0.8&review=0.6", auth=LOGIN).text
    assert "1 of these would go against what a person already decided" in page
    assert env.post("/settings", data=dict(auto=.5, review=.9, reason="wrong way round")).status_code == 422
    env.post("/settings", data=dict(auto=.8, review=.6, reason="Billing asked for fewer reviews"))
    httpx.post(f"{SANDBOX}/control/reset")
    db.run("TRUNCATE runs, links CASCADE")
    env.close("harbor")
    time.sleep(.6)
    assert db.one("SELECT status FROM runs")["status"] == "completed"  # 0.85 now links by itself


# ---- Support ----

def failed_run(env):
    env.fault(down={"servicedesk": 5})
    env.close("granite")
    env.wait("failed")
    return db.one("SELECT * FROM runs")


def test_ticket_from_failure_to_close(env):
    run = failed_run(env)
    r = env.post("/support", data=dict(title="Granite Ridge is stuck", severity=2, run_id=run["id"]))
    url = HUB + r.headers["location"]
    t = db.one("SELECT * FROM tickets")
    assert t["article"] == "system-unavailable" and t["diagnostics"]["stopped_at"] == "Create service desk account"
    assert (t["respond_by"] - t["created_at"]).total_seconds() == pytest.approx(4 * 3600, abs=5)
    assert "Nothing was lost or duplicated" in httpx.get(url + "?draft=true", auth=LOGIN).text
    env.post("/support/1/note", data=dict(body="On it", kind="reply"))
    assert db.one("SELECT status FROM tickets")["status"] == "waiting"
    env.post("/support/1/escalate")
    report = httpx.get(url + "/report", auth=LOGIN).text
    assert "returned 503" in report
    assert env.post("/support/1/close", data=dict(root_cause="", resolution="x")).status_code == 422
    env.post("/support/1/close", data=dict(root_cause="Service desk maintenance", resolution="Retried after it came back"))
    assert db.one("SELECT status FROM tickets")["status"] == "closed"
    assert env.post("/support/1/note", data=dict(body="late", kind="reply")).status_code == 409


def test_diagnostics_leave_out_customer_details(env):
    run = failed_run(env)
    env.post("/support", data=dict(title="Stuck", severity=2, run_id=run["id"]))
    t = db.one("SELECT * FROM tickets")
    shared = json.dumps(t["diagnostics"]) + support.bug_report(t) + json.dumps(assist.facts_for(t))
    for private in ("Granite", "Pike", "graniteridge", "585-555-0186", "77 Commerce"):
        assert private not in shared


def test_ai_draft_sends_only_redacted_facts_and_falls_back(env, monkeypatch):
    run = failed_run(env)
    support.open_ticket("x", "Stuck", 2, run["id"])
    t = db.one("SELECT * FROM tickets")
    sent = {}

    def fake(url, **kw):
        sent.update(kw["json"])
        return httpx.Response(200, json={"content": [{"type": "text", "text": "Draft from the model"}]}, request=httpx.Request("POST", url))
    monkeypatch.setattr(config, "AI_API_KEY", "test")
    monkeypatch.setattr(assist.httpx, "post", fake)
    assert assist.draft_reply(t) == ("Draft from the model", "ai")
    assert "Granite" not in json.dumps(sent) and "Pike" not in json.dumps(sent)

    def broken(url, **kw):
        raise httpx.ConnectError("down")
    monkeypatch.setattr(assist.httpx, "post", broken)
    assert assist.draft_reply(t)[1] == "template"


@pytest.mark.parametrize("message,slug", [
    ("Billing is unavailable (HTTP 503). Will try again.", "system-unavailable"), ("CRM did not reply (ConnectError)", "system-unavailable"),
    ("Missing in the CRM: Site contact email", "missing-details"), ("CRM refused our login. Check the client ID and secret.", "login-refused"),
    ("Billing rejected the request (HTTP 422): x", "request-rejected"), ("Looks like A (BC-1), 85% match", "possible-duplicate")])
def test_every_error_leads_to_the_right_article(message, slug):
    assert support.suggest(message)["slug"] == slug


def test_help_search(env):
    assert "possible duplicate" in httpx.get(f"{HUB}/help?q=duplicate", auth=LOGIN).text
    assert "Nothing matches" in httpx.get(f"{HUB}/help?q=zzzz", auth=LOGIN).text


# ---- Success ----

def add_run(days, status="completed", hours=1.0):
    at = datetime.now(timezone.utc) - timedelta(days=days)
    return db.one("INSERT INTO runs (business_key, kind, source, payload, status, created_at, finished_at) VALUES (%s,'onboarding','simulated','{}',%s,%s,%s) RETURNING id",
                  (f"t{time.time_ns()}", status, at, at + timedelta(hours=hours) if status == "completed" else None))["id"]


def be_active(*roles, days=1):
    for r in roles:
        db.run("INSERT INTO activity (person, role, action, created_at) VALUES ('p',%s,'x', now() - %s * interval '1 day')", (r, days))


def test_health_is_perfect_when_everything_works():
    for d in (1, 2, 3):
        add_run(d)
    be_active("billing", "service", "sales", "it")
    h = success.health()
    assert h["score"] == 100 and h["status"] == "healthy" and success.actions(h) == []


def test_health_score_by_hand():
    for _ in range(3):
        add_run(3)
    add_run(6, hours=30)      # slow: 3 of 4 finished in time, 15 of 20 points
    add_run(4, "failed")      # 1 of 5 failed: 24 of 30. Waiting 96 h with a 48 h limit: 13.3 of 20
    be_active("billing", "service")  # 2 of 4 teams: 10 of 20
    h = success.health()
    assert {p["name"]: p["points"] for p in h["parts"]} == {"Reliability": 24, "Speed": 15, "Backlog": pytest.approx(13.3, abs=.1), "Adoption": 10, "Support": 10}
    assert h["score"] == 72 and h["status"] == "watch"


def test_good_total_cannot_hide_a_failing_part():
    for _ in range(20):
        add_run(1)
    add_run(8, "needs_review")  # waiting eight days: Backlog scores zero
    be_active("billing", "service", "sales", "it")
    h = success.health()
    assert h["score"] == 80 and h["status"] == "watch"


def test_quiet_billing_with_waiting_reviews_is_one_action():
    add_run(1)
    run = add_run(5, "needs_review")
    db.run("INSERT INTO reviews (run_id, incoming, candidate, score, reasons) VALUES (%s,%s,%s,.8,%s)", (run, Jsonb({}), Jsonb({}), Jsonb([])))
    be_active("billing", days=20)
    be_active("service", "sales", "it")
    todo = success.actions(success.health())
    assert [t[0] for t in todo] == ["Call the billing manager and clear the duplicate reviews together"]


def test_health_looks_back_in_time():
    add_run(20, hours=24 * 10)  # finished 10 days ago
    then = success.operations(datetime.now(timezone.utc) - timedelta(days=15))
    assert then["done"] == 0 and then["oldest_open_hours"] == pytest.approx(5 * 24, abs=.1)


def test_no_activity_gives_no_score(env):
    assert success.health()["score"] is None
    assert "nothing to score yet" in httpx.get(f"{HUB}/success", auth=LOGIN).text


def test_every_page_loads(env):
    env.close("harbor")
    env.wait("needs_review")
    env.post("/support", data=dict(title="Question", severity=4))
    for path in ("/", "/runs/1", "/reviews", "/discover", "/prove", "/launch", "/settings", "/support", "/support/1", "/help", "/help/login-refused", "/success", "/success/review", "/api/success"):
        assert httpx.get(HUB + path, auth=LOGIN, headers=HTML).status_code == 200, path
