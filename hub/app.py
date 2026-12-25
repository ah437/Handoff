"""Webhook endpoints, a small JSON API and the operations console."""
import threading
from contextlib import asynccontextmanager
from datetime import timezone
from pathlib import Path

import httpx
from fastapi import Depends, FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, PlainTextResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import AwareDatetime, BaseModel, Field, ValidationError
from starlette.exceptions import HTTPException as AnyHTTPException
from starlette.middleware.sessions import SessionMiddleware

from . import assess, assist, config, db, launch, matching, poc, success, support, worker
from .errors import Rejected, Temporary
from .security import Person, SignInNeeded, allow, current_person, finish_sign_in, record, start_sign_in, verify_webhook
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


app = FastAPI(title="Handoff integration hub", version="2.0", lifespan=lifespan,
              description="Moves a closed deal from the CRM into billing and the service desk.")
app.add_middleware(SessionMiddleware, secret_key=config.SESSION_SECRET, same_site="lax", https_only=config.HTTPS_ONLY, max_age=8 * 3600)
app.mount("/static", StaticFiles(directory=HERE / "static"), name="static")
templates = Jinja2Templates(directory=HERE / "templates")
LABELS = {"queued": "Queued", "running": "Running", "waiting_retry": "Retrying", "needs_data": "Needs data",
          "needs_review": "Needs review", "failed": "Failed", "completed": "Done"}
templates.env.globals.update(LABELS=LABELS, STEPS=STEPS, config=config, SEVERITY=support.SEVERITY, ARTICLES=support.ARTICLES)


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
def run_json(run_id: int, person: Person = Depends(allow("view"))):
    run = db.one("SELECT id, kind, status, message, attempts, account_name, context FROM runs WHERE id = %s", (run_id,))
    if not run:
        raise HTTPException(404, "No such run")
    ctx = run.pop("context")
    return {**run, "billing_id": ctx.get("billing_id"), "case_number": ctx.get("case_number"),
            "steps": db.all("SELECT name, status, summary, duration_ms FROM steps WHERE run_id = %s ORDER BY id", (run_id,))}


@app.post("/api/reconcile", tags=["operations"])
def reconcile(person: Person = Depends(allow("retry"))):
    """Find deals closed in the last 30 days that the hub has never seen."""
    try:
        won = crm.query("SELECT Id FROM Opportunity WHERE StageName = 'Closed Won' AND CloseDate = LAST_N_DAYS:30")
    except (Temporary, Rejected) as e:
        raise HTTPException(502, str(e))
    started = [i for o in won if (i := worker.enqueue(f"opp:{o['Id']}", "onboarding", "reconcile", {"opportunity_id": o["Id"]}))]
    return {"closed_deals_checked": len(won), "missed_deals_started": len(started)}


# ---- Signing in ----

@app.exception_handler(SignInNeeded)
def send_to_sign_in(request, exc):
    return RedirectResponse("/login", 303)


@app.exception_handler(AnyHTTPException)
def friendly_error(request: Request, exc: AnyHTTPException):
    if "text/html" in request.headers.get("accept", ""):
        return templates.TemplateResponse(request, "error.html", {"message": exc.detail, "person": current_person(request), "open_reviews": 0}, exc.status_code)
    return JSONResponse({"detail": exc.detail}, exc.status_code)


@app.exception_handler(RequestValidationError)
def friendly_form_error(request: Request, exc: RequestValidationError):
    fields = ", ".join(str(e["loc"][-1]).replace("_", " ") for e in exc.errors())
    return friendly_error(request, AnyHTTPException(422, f"Check these answers: {fields}"))


@app.get("/login", include_in_schema=False)
def login(request: Request):
    if current_person(request):
        return RedirectResponse("/", 303)
    return templates.TemplateResponse(request, "login.html", {})


@app.get("/auth/start", include_in_schema=False)
def sign_in_start(request: Request):
    try:
        return start_sign_in(request)
    except (httpx.HTTPError, ValueError, KeyError):
        raise HTTPException(502, "The identity provider can't be reached. Try again soon, or ask IT to use the local account.")


@app.get("/auth/callback", include_in_schema=False)
def sign_in_callback(request: Request, code: str = "", state: str = ""):
    record(finish_sign_in(request, code, state), "Signed in")
    return RedirectResponse("/", 303)


@app.post("/logout", include_in_schema=False)
def logout(request: Request):
    request.session.clear()
    return RedirectResponse("/login", 303)


# ---- Console pages ----

def page(request, name, person, **ctx):
    ctx.update(person=person, open_reviews=db.one("SELECT count(*) n FROM reviews JOIN runs ON runs.id = run_id WHERE decision IS NULL AND source <> 'simulated'")["n"])
    return templates.TemplateResponse(request, name, ctx)


def go(path):
    return RedirectResponse(path, 303)


def text(max_length, min_length=1):
    return Form(min_length=min_length, max_length=max_length)


@app.get("/", include_in_schema=False)
def home(request: Request, status: str = "", person: Person = Depends(allow("view"))):
    where = "WHERE kind = 'onboarding' AND source <> 'simulated'"
    runs = db.all(f"SELECT * FROM runs {where}" + (" AND status = %s" if status in LABELS else "") + " ORDER BY id DESC LIMIT 100", (status,) if status in LABELS else ())
    counts = {r["status"]: r["n"] for r in db.all(f"SELECT status, count(*) n FROM runs {where} GROUP BY status")}
    return page(request, "runs.html", person, runs=runs, counts=counts, status=status, found=request.query_params.get("found"))


@app.post("/missed", include_in_schema=False)
def missed(person: Person = Depends(allow("retry"))):
    found = reconcile(person)["missed_deals_started"]
    record(person, "Checked for missed deals", f"{found} found")
    return go(f"/?found={found}")


@app.get("/runs/{run_id}", include_in_schema=False)
def run_page(request: Request, run_id: int, person: Person = Depends(allow("view"))):
    run = db.one("SELECT * FROM runs WHERE id = %s", (run_id,))
    if not run:
        raise HTTPException(404, "No such customer")
    if run["status"] not in ("queued", "running"):
        record(person, "Opened a customer", str(run_id))
    return page(request, "run.html", person, run=run, steps=db.all("SELECT * FROM steps WHERE run_id = %s ORDER BY id", (run_id,)),
                article=support.suggest(run["message"]), severity=support.severity_for(run),
                tickets=db.all("SELECT * FROM tickets WHERE run_id = %s ORDER BY id", (run_id,)))


@app.get("/reviews", include_in_schema=False)
def reviews_page(request: Request, person: Person = Depends(allow("view"))):
    return page(request, "reviews.html", person, reviews=db.all("SELECT reviews.* FROM reviews JOIN runs ON runs.id = run_id WHERE source <> 'simulated' ORDER BY decision IS NOT NULL, reviews.id DESC LIMIT 50"))


@app.post("/reviews/{review_id}/{decision}", include_in_schema=False)
def decide(review_id: int, decision: str, person: Person = Depends(allow("review"))):
    if decision not in ("link", "create"):
        raise HTTPException(404)
    row = db.one("UPDATE reviews SET decision = %s, decided_by = %s, decided_at = now() WHERE id = %s AND decision IS NULL RETURNING run_id", (decision, person.name, review_id))
    if not row:
        raise HTTPException(409, "Already decided")
    record(person, "Decided a duplicate", decision)
    worker.requeue(row["run_id"])
    return go(f"/runs/{row['run_id']}")


@app.post("/runs/{run_id}/retry", include_in_schema=False)
def retry(run_id: int, person: Person = Depends(allow("retry"))):
    if db.one("SELECT 1 FROM reviews WHERE run_id = %s AND decision IS NULL", (run_id,)):
        raise HTTPException(409, "Decide the possible duplicate first")
    if not worker.requeue(run_id):
        raise HTTPException(409, "This customer can't be retried now")
    record(person, "Checked a customer again", str(run_id))
    return go(f"/runs/{run_id}")


# ---- Before the sale: discover and prove ----

@app.get("/discover", include_in_schema=False)
def discover(request: Request, person: Person = Depends(allow("presales"))):
    return page(request, "discover.html", person, b=config.BUSINESS, saved=db.all("SELECT * FROM assessments ORDER BY id DESC LIMIT 20"))


@app.post("/discover", include_in_schema=False)
def save_assessment(answers: assess.Answers = Form(), person: Person = Depends(allow("presales"))):
    row = db.one("INSERT INTO assessments (company, answers, created_by) VALUES (%s,%s,%s) RETURNING id", (answers.company, worker.Jsonb(answers.model_dump()), person.name))
    record(person, "Saved a discovery", answers.company)
    return go(f"/discover/{row['id']}")


@app.get("/discover/{assessment_id}", include_in_schema=False)
def assessment(request: Request, assessment_id: int, person: Person = Depends(allow("presales"))):
    row = db.one("SELECT * FROM assessments WHERE id = %s", (assessment_id,))
    if not row:
        raise HTTPException(404, "No such discovery")
    a = assess.Answers(**row["answers"])
    verdict, headline, reasons = assess.recommend(a)
    return page(request, "proposal.html", person, row=row, a=a, verdict=verdict, headline=headline, reasons=reasons,
                case=assess.business_case(a), risks=assess.risks(a), criteria=assess.poc_criteria(a))


@app.get("/prove", include_in_schema=False)
def prove(request: Request, person: Person = Depends(allow("presales"))):
    return page(request, "prove.html", person, runs=db.all("SELECT * FROM poc_runs ORDER BY id DESC LIMIT 5"), criteria=poc.CRITERIA)


@app.post("/prove", include_in_schema=False)
def prove_run(request: Request, person: Person = Depends(allow("presales"))):
    if not config.IS_SANDBOX:
        raise HTTPException(409, "These checks cause outages on purpose, so they only run against the sandbox")
    poc.start(person.name, str(request.base_url).rstrip("/"))
    record(person, "Ran the proof of concept")
    return go("/prove")


# ---- Launch and settings ----

@app.get("/launch", include_in_schema=False)
def launch_page(request: Request, person: Person = Depends(allow("launch"))):
    return page(request, "launch.html", person, r=launch.readiness(), signoffs=launch.SIGNOFFS, file=None, problem=None)


@app.post("/launch/checks", include_in_schema=False)
def launch_checks(person: Person = Depends(allow("launch"))):
    db.run("INSERT INTO preflight_runs (results, created_by) VALUES (%s,%s)", (worker.Jsonb(launch.preflight()), person.name))
    record(person, "Ran the connection checks")
    return go("/launch")


@app.post("/launch/sign/{item}", include_in_schema=False)
def launch_sign(item: str, person: Person = Depends(allow("launch"))):
    if item not in launch.SIGNOFFS:
        raise HTTPException(404)
    db.run("INSERT INTO signoffs (item, signed_by) VALUES (%s,%s) ON CONFLICT DO NOTHING", (item, person.name))
    return go("/launch")


@app.post("/launch/data", include_in_schema=False)
def launch_data(request: Request, upload: UploadFile = File(), person: Person = Depends(allow("launch"))):
    raw, report, problem = upload.file.read(2_000_001), None, None
    try:
        if len(raw) > 2_000_000:
            raise ValueError("The file is over 2 MB. Split it.")
        report = launch.check_file(raw, matching.current_rules())
    except (ValueError, launch.csv.Error) as e:
        problem = str(e)
    except (Temporary, Rejected) as e:
        problem = f"Couldn't compare with billing: {e}"
    record(person, "Checked a customer file")
    return page(request, "launch.html", person, r=launch.readiness(), signoffs=launch.SIGNOFFS, file=report, problem=problem)


@app.get("/settings", include_in_schema=False)
def settings(request: Request, auto: float | None = None, review: float | None = None, person: Person = Depends(allow("configure"))):
    rules, trial = matching.current_rules(), None
    if auto is not None and review is not None:
        if not 0 < review <= auto <= 1:
            raise HTTPException(422, "Use numbers from 0 to 1, with the review level at or below the automatic level")
        trial = {"auto": auto, "review": review, "changes": matching.try_rules(auto, review)}
    return page(request, "settings.html", person, rules=rules, trial=trial, history=db.all("SELECT * FROM rule_versions ORDER BY id DESC LIMIT 10"))


@app.post("/settings", include_in_schema=False)
def save_settings(auto: float = Form(), review: float = Form(), reason: str = text(300, 5), person: Person = Depends(allow("configure"))):
    if not 0 < review <= auto <= 1:
        raise HTTPException(422, "Use numbers from 0 to 1, with the review level at or below the automatic level")
    db.run("INSERT INTO rule_versions (auto_link_at, review_at, reason, changed_by) VALUES (%s,%s,%s,%s)", (auto, review, reason, person.name))
    record(person, "Changed the matching rules", reason)
    return go("/settings")


# ---- Support ----

@app.get("/support", include_in_schema=False)
def support_page(request: Request, person: Person = Depends(allow("support"))):
    return page(request, "support.html", person, tickets=db.all("SELECT *, respond_by < now() AND responded_at IS NULL AND status <> 'closed' overdue FROM tickets ORDER BY status = 'closed', severity, id DESC LIMIT 100"),
                report=support.report(56), simulated=db.one("SELECT EXISTS (SELECT 1 FROM tickets WHERE simulated) x")["x"])


@app.post("/support", include_in_schema=False)
def open_ticket(title: str = text(160, 3), severity: int = Form(ge=1, le=4), run_id: int | None = Form(None), person: Person = Depends(allow("support"))):
    if run_id and not db.one("SELECT 1 FROM runs WHERE id = %s", (run_id,)):
        raise HTTPException(404, "No such customer")
    ticket_id = support.open_ticket(person.name, title, severity, run_id)
    record(person, "Opened a ticket", title)
    return go(f"/support/{ticket_id}")


def get_ticket(ticket_id):
    t = db.one("SELECT *, respond_by < now() AND responded_at IS NULL AND status <> 'closed' overdue FROM tickets WHERE id = %s", (ticket_id,))
    if not t:
        raise HTTPException(404, "No such ticket")
    return t


@app.get("/support/{ticket_id}", include_in_schema=False)
def ticket_page(request: Request, ticket_id: int, draft: bool = False, person: Person = Depends(allow("support"))):
    t = get_ticket(ticket_id)
    words, source = assist.draft_reply(t) if draft else ("", None)
    return page(request, "ticket.html", person, t=t, draft=words, source=source, notes=db.all("SELECT * FROM ticket_notes WHERE ticket_id = %s ORDER BY id", (ticket_id,)),
                run=db.one("SELECT id, account_name, status FROM runs WHERE id = %s", (t["run_id"],)) if t["run_id"] else None)


@app.post("/support/{ticket_id}/note", include_in_schema=False)
def ticket_note(ticket_id: int, body: str = text(4000), kind: str = Form(pattern="^(internal|reply)$"), person: Person = Depends(allow("support"))):
    if get_ticket(ticket_id)["status"] == "closed":
        raise HTTPException(409, "This ticket is closed")
    support.note(ticket_id, kind, body, person.name)
    record(person, "Replied to a ticket" if kind == "reply" else "Added a note", str(ticket_id))
    return go(f"/support/{ticket_id}")


@app.post("/support/{ticket_id}/escalate", include_in_schema=False)
def ticket_escalate(ticket_id: int, person: Person = Depends(allow("support"))):
    if db.run("UPDATE tickets SET status = 'escalated' WHERE id = %s AND status NOT IN ('closed', 'escalated')", (get_ticket(ticket_id)["id"],)):
        support.note(ticket_id, "status", "Escalated to engineering. The bug report is ready to copy.", person.name)
    return go(f"/support/{ticket_id}")


@app.get("/support/{ticket_id}/report", include_in_schema=False, response_class=PlainTextResponse)
def ticket_report(ticket_id: int, person: Person = Depends(allow("support"))):
    return support.bug_report(get_ticket(ticket_id))


@app.post("/support/{ticket_id}/close", include_in_schema=False)
def ticket_close(ticket_id: int, root_cause: str = text(500, 3), resolution: str = text(500, 3), person: Person = Depends(allow("support"))):
    get_ticket(ticket_id)
    if not support.close(ticket_id, root_cause, resolution, person.name):
        raise HTTPException(409, "This ticket is already closed")
    record(person, "Closed a ticket", str(ticket_id))
    return go(f"/support/{ticket_id}")


@app.get("/help", include_in_schema=False)
def help_page(request: Request, q: str = "", person: Person = Depends(allow("view"))):
    return page(request, "help.html", person, q=q[:100], articles=support.search(q[:100]), article=None)


@app.get("/help/{slug}", include_in_schema=False)
def help_article(request: Request, slug: str, person: Person = Depends(allow("view"))):
    if slug not in support.ARTICLES:
        raise HTTPException(404, "No such article")
    record(person, "Read a help article", slug)
    return page(request, "help.html", person, q="", articles=[], article=support.ARTICLES[slug])


# ---- After go-live ----

@app.get("/success", include_in_schema=False)
def success_page(request: Request, person: Person = Depends(allow("success"))):
    h = success.health()
    return page(request, "success.html", person, h=h, trend=success.trend(), actions=success.actions(h), value=success.value(), simulated=success.has_simulated())


@app.get("/success/review", include_in_schema=False)
def success_review(request: Request, person: Person = Depends(allow("success"))):
    h = success.health()
    return page(request, "review.html", person, h=h, trend=success.trend(), actions=success.actions(h), value=success.value(56), simulated=success.has_simulated(), support=support.report(56),
                causes=db.all("SELECT title, root_cause, resolution FROM tickets WHERE status = 'closed' AND created_at > now() - interval '56 days' ORDER BY severity LIMIT 4"))


@app.get("/api/success", tags=["operations"])
def success_json(person: Person = Depends(allow("success"))):
    """The health score, what it's made of, and adoption by team. Useful for a reporting tool."""
    h = success.health()
    return {"score": h["score"], "status": h["status"], "parts": h["parts"], "teams": h["teams"], "value": success.value(), "includes_simulated_history": success.has_simulated()}
