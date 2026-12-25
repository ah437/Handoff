"""Add eight weeks of SIMULATED history so the Success and Support pages have something to show.

The story: a good launch, then billing stops checking the console and work piles up.
Every row is marked simulated, and the pages say so. Remove it with: python tools/seed_history.py --remove
"""
import random
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

from psycopg.types.json import Jsonb

sys.path.insert(0, str(Path(__file__).parent.parent))
from hub import db  # noqa: E402

db.init()
db.run("DELETE FROM runs WHERE source = 'simulated'")
db.run("DELETE FROM activity WHERE simulated")
db.run("DELETE FROM tickets WHERE simulated")
if "--remove" in sys.argv:
    sys.exit("Simulated history removed")

rnd, now, n = random.Random(21), datetime.now(timezone.utc), 0
PEOPLE = {"billing": ["Priya Raman", "Jo Whitfield"], "service": ["Tom Lindqvist", "Ana Duarte"], "sales": ["Marcus Bell"], "it": ["Elise Caron"]}
FIRST = "Maple Ridge,Stonebridge,Harborview,Silver Birch,Eastgate,Riverbend,Oak Hollow,Pine Valley,Summit,Bluewater".split(",")
SECOND = "Foods,Hotels,Clinic,Logistics,Arena,Bakery,Storage,Market,Fitness,Labs".split(",")

for week in range(8, 0, -1):
    base = now - timedelta(weeks=week)
    billing_quiet = week <= 2
    for _ in range(rnd.randint(9, 12)):
        n += 1
        created = base + timedelta(hours=rnd.uniform(1, 160))
        name = f"{FIRST[n % 10]} {SECOND[(n // 10 + n) % 10]}"
        kind = rnd.random()
        status, finished, message, decision = "completed", created + timedelta(seconds=rnd.uniform(1, 20)), None, None
        if kind < .18:
            decision = "link" if rnd.random() < .7 else "create"
            wait = rnd.uniform(1, 20)
            if billing_quiet and created > now - timedelta(days=9):
                status, finished, message, decision = "needs_review", None, "Looks like an existing customer, 84% match", None
            else:
                finished = created + timedelta(hours=wait)
        elif kind < .27:
            finished = created + timedelta(hours=rnd.uniform(3, 40))
        if finished and finished > now:
            finished = now
        run = db.one("INSERT INTO runs (business_key, kind, source, account_name, payload, status, attempts, message, created_at, finished_at) "
                     "VALUES (%s,'onboarding','simulated',%s,'{}',%s,1,%s,%s,%s) RETURNING id", (f"sim:{n}", name, status, message, created, finished))["id"]
        if decision or status == "needs_review":
            rec = {"companyName": f"{name} Ltd", "street": "1 Example St", "city": "Toronto", "postalCode": "M5V1A1", "phone": "", "billingEmail": ""}
            db.run("INSERT INTO reviews (run_id, incoming, candidate, score, reasons, decision, decided_by, decided_at) VALUES (%s,%s,%s,.84,%s,%s,%s,%s)",
                   (run, Jsonb({**rec, "companyName": f"{name} Limited"}), Jsonb({**rec, "id": f"BC-{3000 + n}"}), Jsonb(["Simulated example"]), decision,
                    "Priya Raman" if decision else None, finished if decision else None))
    for role, people in PEOPLE.items():
        if role == "billing" and billing_quiet:
            continue
        for person in people:
            if person == "Ana Duarte" and week > 5:
                continue  # joined later
            for _ in range(rnd.randint(2, 9)):
                db.run("INSERT INTO activity (person, role, action, simulated, created_at) VALUES (%s,%s,%s,true,%s)",
                       (person, role, {"billing": "Decided a duplicate", "service": "Opened a customer", "sales": "Checked a customer again", "it": "Checked failures"}[role],
                        base + timedelta(hours=rnd.uniform(1, 160))))

for title, sev, article, days, reply_h, close_h, cause, fix in [
    ("Service desk shows customers without a phone number", 3, "missing-details", 44, 5, 30, "Phone was optional in the CRM", "Sales operations made phone required at closing"),
    ("New customers failing since this morning", 1, "login-refused", 31, 0.4, 3, "The service desk secret was rotated without telling IT", "Updated the secret and added a rotation reminder"),
    ("Billing customer linked to the wrong company", 2, "possible-duplicate", 23, 2, 26, "Two sites of one group share a name", "Corrected the link and added a note for reviewers"),
    ("How do I export the list?", 4, None, 12, 20, 24, "No export in the console", "Shared a database query and logged the request"),
]:
    created = now - timedelta(days=days)
    db.run("INSERT INTO tickets (title, severity, status, article, root_cause, resolution, opened_by, simulated, created_at, respond_by, responded_at, closed_at) "
           "VALUES (%s,%s,'closed',%s,%s,%s,'Elise Caron',true,%s,%s,%s,%s)",
           (title, sev, article, cause, fix, created, created + timedelta(hours={1: 1, 2: 4, 3: 24, 4: 72}[sev]), created + timedelta(hours=reply_h), created + timedelta(hours=close_h)))
print(f"Added {n} simulated handoffs, team activity and 4 closed tickets")
