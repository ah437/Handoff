"""End-to-end checks. Every test goes through real HTTP and PostgreSQL."""
import json
import time
from datetime import datetime, timedelta, timezone

import httpx

from conftest import HUB, SANDBOX
from hub import db
from hub.security import sign


def signed(path, payload, secret="sandbox-webhook-secret", age=0):
    body, ts = json.dumps(payload).encode(), str(int(time.time()) - age)
    return httpx.post(HUB + path, content=body, headers={"X-Timestamp": ts, "X-Signature": sign(body, ts, secret)})


def test_happy_path(env):
    assert env.close("cedar") == {"webhook": 202}
    run = env.wait("completed")
    assert [s["status"] for s in run["steps"]] == ["ok"] * 6
    s = env.state()
    customer = s["billing"][run["billing_id"]]
    assert customer["postalCode"] == "L1S2J1"  # reshaped for billing
    account, = s["desk"]["customer_account"].values()
    contact, = s["desk"]["customer_contact"].values()
    case, = s["desk"]["sn_customerservice_case"].values()
    assert contact["account"] == case["account"] == account["sys_id"]
    crm = env.account("cedar")
    assert (crm["Billing_Customer_Id__c"], crm["Onboarding_Case__c"], crm["Onboarding_Status__c"]) == (customer["id"], case["number"], "Case opened")


def test_exact_match_links(env):
    before = len(env.state()["billing"])
    env.close("lakeview")
    assert env.wait("completed")["billing_id"] == "BC-2202"
    assert len(env.state()["billing"]) == before


def test_review_link(env):
    env.close("harbor")
    run = env.wait("needs_review")
    assert "Harbour Foods Ltd" in run["message"]
    assert not env.state()["desk"]["sn_customerservice_case"]  # nothing created while waiting
    assert env.post("/runs/1/retry").status_code == 409  # a retry can't skip the decision
    assert env.post("/reviews/1/link").status_code == 303
    assert env.wait("completed")["billing_id"] == "BC-2201"
    assert env.post("/reviews/1/create").status_code == 409  # decided only once


def test_review_create_new(env):
    env.close("harbor")
    env.wait("needs_review")
    env.post("/reviews/1/create")
    assert env.wait("completed")["billing_id"] == "BC-2206"


def test_similar_name_is_not_a_match(env):
    env.close("finch")  # billing has "Finchley Dental"
    assert env.wait("completed")["billing_id"] == "BC-2206"


def test_missing_data_then_fixed(env):
    env.close("tamarack")
    run = env.wait("needs_data")
    assert run["message"] == "Missing in the CRM: Site contact email"
    assert env.account("tamarack")["Onboarding_Status__c"] == "Needs data: Site contact email"
    httpx.post(f"{SANDBOX}/control/contact/{env.ACC['tamarack']}", json={"Email": "l.ortega@tamarack.example"})
    env.post("/runs/1/retry")
    env.wait("completed")


def test_duplicate_webhook_ignored(env):
    env.close("cedar")
    env.wait("completed")
    again = signed("/webhooks/crm", {"opportunity_id": env.OPP["cedar"]})
    assert again.status_code == 202 and again.json()["accepted"] is False
    assert db.one("SELECT count(*) n FROM runs")["n"] == 1


def test_outage_recovers(env):
    env.fault(down={"billing": 3})
    env.close("granite")
    run = env.wait("completed")
    assert run["attempts"] == 4
    assert [s["name"] for s in run["steps"]].count("Check CRM record") == 1  # finished work is not repeated


def test_outage_exhausts_then_manual_retry(env):
    env.fault(down={"servicedesk": 5})
    env.close("granite")
    run = env.wait("failed")
    assert run["attempts"] == 5 and "Service desk is unavailable" in run["message"]
    env.post("/runs/1/retry")
    env.wait("completed")


def test_lost_reply_does_not_duplicate(env):
    env.fault(drop_reply={"billing": 1, "servicedesk": 2})
    env.close("cedar")
    env.wait("completed")
    s = env.state()
    ref = env.ACC["cedar"]
    assert sum(c["externalRef"] == ref for c in s["billing"].values()) == 1
    assert {t: len(r) for t, r in s["desk"].items()} == {"customer_account": 1, "customer_contact": 1, "sn_customerservice_case": 1}


def test_expired_token_is_refreshed(env):
    env.close("cedar")
    env.wait("completed")
    env.fault(expire_tokens=True)
    env.close("granite")
    assert env.wait("completed", run_id=2)["attempts"] == 1


def test_bad_signature_rejected(env):
    payload = {"opportunity_id": env.OPP["cedar"]}
    assert signed("/webhooks/crm", payload, secret="wrong").status_code == 401
    assert httpx.post(f"{HUB}/webhooks/crm", json=payload).status_code == 401
    assert db.one("SELECT count(*) n FROM runs")["n"] == 0


def test_old_signature_rejected(env):
    assert signed("/webhooks/crm", {"opportunity_id": env.OPP["cedar"]}, age=600).status_code == 401


def test_malformed_event_rejected(env):
    assert signed("/webhooks/crm", {"opportunity_id": "' OR 1=1"}).status_code == 422
    assert signed("/webhooks/servicedesk", {"case_number": "CS0001041", "state": "10", "updated_at": "soon"}).status_code == 422


def test_case_update_flows_back(env):
    env.close("cedar")
    case = env.wait("completed")["case_number"]
    httpx.post(f"{SANDBOX}/control/case/{case}/10")
    env.wait("completed", run_id=2)
    assert env.account("cedar")["Onboarding_Status__c"] == "In progress"


def test_out_of_order_case_update_ignored(env):
    env.close("cedar")
    case = env.wait("completed")["case_number"]
    now = datetime.now(timezone.utc)
    signed("/webhooks/servicedesk", {"case_number": case, "state": "6", "updated_at": now.isoformat()})
    env.wait("completed", run_id=2)
    signed("/webhooks/servicedesk", {"case_number": case, "state": "10", "updated_at": (now - timedelta(minutes=1)).isoformat()})
    env.wait("completed", run_id=3)
    assert env.account("cedar")["Onboarding_Status__c"] == "Onboarded"


def test_reconcile_finds_missed_deal(env):
    env.fault(webhooks_off=True)
    env.close("cedar")
    assert env.post("/api/reconcile").json() == {"closed_deals_checked": 1, "missed_deals_started": 1}
    env.wait("completed")
    assert env.post("/api/reconcile").json()["missed_deals_started"] == 0


def test_wrong_stage_is_not_processed(env):
    signed("/webhooks/crm", {"opportunity_id": env.OPP["cedar"]})  # deal was never closed
    assert "not Closed Won" in env.wait("needs_data")["message"]
    env.close("cedar")  # the real event must still get through
    env.wait("completed")


def test_console_requires_login(env):
    for path in ("/", "/reviews", "/runs/1", "/api/runs/1", "/launch", "/support", "/success"):
        assert httpx.get(HUB + path).status_code == 401
    assert httpx.get(HUB + "/", auth=("admin", "nope")).status_code == 401


def test_cross_site_post_blocked(env):
    assert env.post("/api/reconcile", headers={"Origin": "https://elsewhere.example"}).status_code == 403


def test_no_secrets_in_step_log(env):
    env.close("cedar")
    env.wait("completed")
    log = json.dumps(db.all("SELECT calls FROM steps"))
    assert "Bearer" not in log and "secret" not in log and "sandbox-billing-key" not in log


def test_console_pages_load(env):
    env.close("harbor")
    env.wait("needs_review")
    for path in ("/", "/?status=needs_review", "/runs/1", "/reviews"):
        r = httpx.get(HUB + path, auth=("admin", "handoff-demo"))
        assert r.status_code == 200 and "Harbor Foods Limited" in r.text
    assert httpx.get(SANDBOX + "/").status_code == 200
