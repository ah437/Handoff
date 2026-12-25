"""Webhook endpoints, a small JSON API and the operations console."""
import threading
from contextlib import asynccontextmanager
from datetime import timezone
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import AwareDatetime, BaseModel, Field, ValidationError

from . import db, worker
from .errors import Rejected, Temporary
from .security import console_user, verify_webhook
from .workflow import STEPS, crm

HERE = Path(__file__).parent


@asynccontextmanager
async def lifespan(app):
    db.init()
    stop = threading.Event()
    thread = threading.Thread(target=worker.loop, args=(stop,), daemon=True)
    thread.start()
    yield
    stop.set()
    thread.join(timeout=15)


app = FastAPI(title="Handoff integration hub", version="1.0", lifespan=lifespan,
              description="Moves a closed deal from the CRM into billing and the service desk.")
app.mount("/static", StaticFiles(directory=HERE / "static"), name="static")
templates = Jinja2Templates(directory=HERE / "templates")
LABELS = {"queued": "Queued", "running": "Running", "waiting_retry": "Retrying", "needs_data": "Needs data",
          "needs_review": "Needs review", "failed": "Failed", "completed": "Done"}
templates.env.globals.update(LABELS=LABELS, STEPS=STEPS)


class OpportunityClosed(BaseModel):
    opportunity_id: str = Field(pattern=r"^[A-Za-z0-9]{15,18}$")


class CaseMoved(BaseModel):
    case_number: str = Field(pattern=r"^[A-Z]{2,6}[0-9]{4,12}$")
    state: str = Field(max_length=10)
    updated_at: AwareDatetime


async def signed(request: Request, model):
    body = await request.body()
    verify_webhook(body, request.headers.get("x-timestamp"), request.headers.get("x-signature"))
    try:
        return model.model_validate_json(body)
    except ValidationError as e:
        raise HTTPException(422, [{"field": ".".join(map(str, x["loc"])), "problem": x["msg"]} for x in e.errors()])


@app.post("/webhooks/crm", status_code=202, tags=["webhooks"])
async def crm_webhook(request: Request):
    """An opportunity became Closed Won. Needs X-Timestamp and X-Signature headers."""
    event = await signed(request, OpportunityClosed)
    key = f"opp:{event.opportunity_id}"
    run_id = worker.enqueue(key, "onboarding", "webhook", event.model_dump())
    if run_id:
        return {"accepted": True, "run_id": run_id, "note": None}
    # The CRM may be telling us the record we were waiting on has changed, so look again.
    waiting = db.one("SELECT id FROM runs WHERE business_key = %s AND status = 'needs_data'", (key,))
    if waiting and worker.requeue(waiting["id"]):
        return {"accepted": True, "run_id": waiting["id"], "note": "Checking the record again"}
    return {"accepted": False, "run_id": None, "note": "Already received"}


@app.post("/webhooks/servicedesk", status_code=202, tags=["webhooks"])
async def desk_webhook(request: Request):
    """An onboarding case changed state."""
    event = await signed(request, CaseMoved)
    data = event.model_dump()
    data["updated_at"] = event.updated_at.astimezone(timezone.utc).isoformat()
    run_id = worker.enqueue(f"case:{event.case_number}:{event.state}:{data['updated_at']}", "case_update", "webhook", data)
    return {"accepted": bool(run_id), "run_id": run_id, "note": None if run_id else "Already received"}


@app.get("/health", tags=["operations"])
def health():
    db.one("SELECT 1")
    return {"status": "ok"}


@app.get("/api/runs/{run_id}", tags=["operations"])
def run_json(run_id: int, user: str = Depends(console_user)):
    run = db.one("SELECT id, kind, status, message, attempts, account_name, context FROM runs WHERE id = %s", (run_id,))
    if not run:
        raise HTTPException(404, "No such run")
    ctx = run.pop("context")
    return {**run, "billing_id": ctx.get("billing_id"), "case_number": ctx.get("case_number"),
            "steps": db.all("SELECT name, status, summary, duration_ms FROM steps WHERE run_id = %s ORDER BY id", (run_id,))}


@app.post("/api/reconcile", tags=["operations"])
def reconcile(user: str = Depends(console_user)):
    """Find deals closed in the last 30 days that the hub has never seen."""
    try:
        won = crm.query("SELECT Id FROM Opportunity WHERE StageName = 'Closed Won' AND CloseDate = LAST_N_DAYS:30")
    except (Temporary, Rejected) as e:
        raise HTTPException(502, str(e))
    started = [i for o in won if (i := worker.enqueue(f"opp:{o['Id']}", "onboarding", "reconcile", {"opportunity_id": o["Id"]}))]
    return {"closed_deals_checked": len(won), "missed_deals_started": len(started)}


# ---- Console pages ----

def page(request, name, **ctx):
    ctx["open_reviews"] = db.one("SELECT count(*) n FROM reviews WHERE decision IS NULL")["n"]
    return templates.TemplateResponse(request, name, ctx)


@app.get("/", include_in_schema=False)
def home(request: Request, status: str = "", user: str = Depends(console_user)):
    where = "WHERE kind = 'onboarding'" + (" AND status = %s" if status in LABELS else "")
    args = (status,) if status in LABELS else ()
    runs = db.all(f"SELECT * FROM runs {where} ORDER BY id DESC LIMIT 100", args)
    counts = {r["status"]: r["n"] for r in db.all("SELECT status, count(*) n FROM runs WHERE kind = 'onboarding' GROUP BY status")}
    return page(request, "runs.html", runs=runs, counts=counts, status=status)


@app.get("/runs/{run_id}", include_in_schema=False)
def run_page(request: Request, run_id: int, user: str = Depends(console_user)):
    run = db.one("SELECT * FROM runs WHERE id = %s", (run_id,))
    if not run:
        raise HTTPException(404, "No such run")
    steps = db.all("SELECT * FROM steps WHERE run_id = %s ORDER BY id", (run_id,))
    return page(request, "run.html", run=run, steps=steps)


@app.get("/reviews", include_in_schema=False)
def reviews_page(request: Request, user: str = Depends(console_user)):
    return page(request, "reviews.html", reviews=db.all("SELECT * FROM reviews ORDER BY decision IS NOT NULL, id DESC LIMIT 50"))


@app.post("/reviews/{review_id}/{decision}", include_in_schema=False)
def decide(review_id: int, decision: str, user: str = Depends(console_user)):
    if decision not in ("link", "create"):
        raise HTTPException(404)
    row = db.one("UPDATE reviews SET decision = %s, decided_by = %s, decided_at = now() "
                 "WHERE id = %s AND decision IS NULL RETURNING run_id", (decision, user, review_id))
    if not row:
        raise HTTPException(409, "Already decided")
    worker.requeue(row["run_id"])
    return RedirectResponse(f"/runs/{row['run_id']}", 303)


@app.post("/runs/{run_id}/retry", include_in_schema=False)
def retry(run_id: int, user: str = Depends(console_user)):
    if db.one("SELECT 1 FROM reviews WHERE run_id = %s AND decision IS NULL", (run_id,)):
        raise HTTPException(409, "Decide the possible duplicate first")
    if not worker.requeue(run_id):
        raise HTTPException(409, "This run cannot be retried now")
    return RedirectResponse(f"/runs/{run_id}", 303)
