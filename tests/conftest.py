"""Starts the real hub and sandbox over HTTP against a throwaway database."""
import os
import threading
import time

BASE_DB = os.getenv("TEST_DATABASE_URL", "postgresql://handoff:handoff@127.0.0.1:5432/handoff_test")
os.environ.update(DATABASE_URL=BASE_DB, SANDBOX_URL="http://127.0.0.1:9101", HUB_URL="http://127.0.0.1:8101",
                  RETRY_BASE_SECONDS="0.02", WORKER_POLL_SECONDS="0.02")

import httpx  # noqa: E402
import pytest  # noqa: E402
import uvicorn  # noqa: E402

from hub import db  # noqa: E402

HUB, SANDBOX, LOGIN = os.environ["HUB_URL"], os.environ["SANDBOX_URL"], ("admin", "handoff-demo")


def serve(target, port):
    server = uvicorn.Server(uvicorn.Config(target, host="127.0.0.1", port=port, log_level="warning"))
    threading.Thread(target=server.run, daemon=True).start()
    for _ in range(200):
        if server.started:
            return server
        time.sleep(0.05)
    raise RuntimeError(f"{target} did not start")


@pytest.fixture(scope="session", autouse=True)
def servers():
    s, h = serve("sandbox.app:app", 9101), serve("hub.app:app", 8101)
    yield
    h.should_exit = s.should_exit = True
    time.sleep(0.5)


@pytest.fixture(autouse=True)
def clean():
    db.run("TRUNCATE runs, steps, links, reviews, activity, match_log, rule_versions, assessments, poc_runs, preflight_runs, signoffs, tickets, ticket_notes RESTART IDENTITY CASCADE")
    httpx.post(f"{SANDBOX}/control/reset")


class Env:
    OPP = {n: f"006SBX{i:09}" for i, n in enumerate(["cedar", "harbor", "lakeview", "tamarack", "finch", "granite"], 1)}
    ACC = {n: o.replace("006", "001") for n, o in OPP.items()}

    def close(self, who):
        return httpx.post(f"{SANDBOX}/control/close/{self.OPP[who]}").json()

    def fault(self, **kw):
        httpx.post(f"{SANDBOX}/control/fault", json=kw)

    def state(self):
        return httpx.get(f"{SANDBOX}/control/state").json()

    def account(self, who):
        return self.state()["Account"][self.ACC[who]]

    def run(self, run_id=1):
        return httpx.get(f"{HUB}/api/runs/{run_id}", auth=LOGIN).json()

    def post(self, path, **kw):
        return httpx.post(f"{HUB}{path}", auth=LOGIN, **kw)

    def wait(self, *status, run_id=1, seconds=10):
        end = time.time() + seconds
        while time.time() < end:
            r = self.run(run_id)
            if r.get("status") in status:
                return r
            time.sleep(0.02)
        raise AssertionError(f"Run {run_id} is {r}, expected {status}")


@pytest.fixture
def env():
    return Env()
