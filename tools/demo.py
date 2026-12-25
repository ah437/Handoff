"""Set up the Brightwater deal. Run through odoo shell. HANDOFF_STAGE picks how far to go:

    deal    files checked, requirements written down, questions waiting for the customer   (the default)
    live    questions answered, rehearsed, approved and moved
    month   the same, plus a month of made-up activity
"""
import base64
import json
import os
import random
from datetime import timedelta
from pathlib import Path

from odoo import fields

folder, stage = Path(os.environ.get("HANDOFF_SAMPLES", "samples")), os.environ.get("HANDOFF_STAGE") or "deal"
admin = env.ref("base.user_admin")
env = env(user=admin)
env.transaction.default_env = env      # otherwise saved records are signed by the shell's own user
if (folder / "northline.png").exists():
    env.company.write({"name": "Northline Software", "logo": base64.b64encode((folder / "northline.png").read_bytes())})
admin.name = "Alex Tran"
partner = env["res.partner"].create({"name": "Dana Okafor", "email": "dana@brightwater.example", "company_name": "Brightwater Mechanical"})
project = env["handoff.project"].create({
    "name": "Brightwater Mechanical", "partner_id": partner.id, "go_live_date": "2027-01-04", "user_id": admin.id, "share_proposal": True,
    "requirement_ids": [(0, 0, dict(zip(("name", "said_by", "reason", "priority", "fit", "how", "check", "target"), r))) for r in [
        ("Nothing from the spreadsheets gets lost", "Dana, office manager", "\"Last time we changed systems we were finding holes for a year.\"", "must", "yes", "Every row is loaded, merged, or left out with a reason, and you approve the result first.", "rows", 0),
        ("The contract total matches the books", "Priya, bookkeeper", "She reports the total to the bank.", "must", "yes", "We add up the file and the new system separately and compare them.", "money", 0),
        ("Every active contract has its next visit booked", "Marcus, dispatcher", "Visits are planned from memory today.", "must", "yes", "The next visit is planned from the number of visits in the contract.", "visits", 0),
        ("See which contracts are about to end", "Dana, office manager", "Nobody looks until the customer calls.", "must", "yes", "A list of contracts ending soon, with their value.", "renewals", 0),
        ("Website requests go straight to dispatch", "Marcus, dispatcher", "They arrive by email and he types them in again.", "must", "setup", "Your web developer adds one signed call to the form. We give him working code.", "website", 0),
        ("Old customer numbers keep working", "Priya, bookkeeper", "They're printed on years of invoices.", "should", "yes", "When two records are merged, both numbers lead to the same customer.", "old_numbers", 0),
        ("Down for less than an hour", "Marcus, dispatcher", "Emergency calls don't stop.", "must", "yes", "You keep using the spreadsheets until the move is done.", "time", 60),
        ("Invoices reach QuickBooks", "Priya, bookkeeper", "She types them in twice.", "should", "extra", "Not part of this. A monthly export would cover most of it. A live link is a separate project.", False, 0),
        ("Technicians can work without signal", "Marcus, dispatcher", "Basements and rooftops.", "later", "no", "We don't have this. If it becomes a must, you should look at a field service product built for it.", False, 0),
    ]],
    "input_ids": [(0, 0, dict(zip(("key", "low", "high", "source"), i))) for i in [
        ("retype_hours", 10, 16, "Dana and Marcus, on the first call"), ("retype_saved", 40, 70, "My guess, to check in the first month"), ("hour_cost", 30, 38, "Priya"),
        ("lapsed_kept", 20, 40, "Dana's guess"), ("margin", 25, 40, "Priya's estimate"), ("setup_price", 4500, 6000, "Made-up price list"), ("year_price", 6000, 6000, "Made-up price list")]],
    "measure_ids": [(0, 0, dict(zip(("name", "before", "target", "check"), m))) for m in [
        ("Maintenance visits happen on time", "Nobody knew", 90, "on_time"), ("No contract ends without a decision", "17, found in your files", 0, "lapsed"),
        ("Website requests get booked by themselves", "None, all retyped", 60, "typed"), ("The office uses the system every week", "4 people, 3 spreadsheets", 4, "people"), ("Every serial number is known", "3 damaged by Excel", 0, "temporary")]],
})
for path in sorted(p for p in folder.iterdir() if p.suffix in (".csv", ".xlsx")):
    print(project.add_file(path.name, base64.b64encode(path.read_bytes()).decode()))
project.action_check()
lapsed = next(f["value"] for f in project.found if f["key"] == "lapsed")
env["handoff.input"].create({"project_id": project.id, "key": "lapsed_value", "low": lapsed, "high": lapsed, "source": "Counted in your contract file"})
# The key is fixed so the example website and Postman work straight away. Never do this for a real connection.
site = env["service.connection"].create({"name": "Brightwater website", "code": "brightwater-web", "key": "local-demo-key-not-secret"})

if stage in ("live", "month"):
    planted = json.loads((folder / "truth.json").read_text())["planted"]
    while todo := project.question_ids.filtered(lambda q: not q.answered):
        for q in todo:
            q._answer(next(a for _kind, key, a in planted if q.key == key or q.key.startswith(key + ":")), "Dana Okafor")
        project.action_check()
    project.action_rehearse()
    project._approve("Dana Okafor")
    project.action_go_live()



def work(user, do):
    """Do something as one of the customer's staff, saved under their name."""
    env.flush_all()
    theirs = env(user=user, su=False)
    env.transaction.default_env = theirs
    do(theirs)
    theirs.flush_all()
    env.transaction.default_env = env


if stage == "month":
    r, today = random.Random(3), fields.Date.today()
    project.simulated = True
    team = env["res.users"].create([{"name": n, "login": n.split()[0].lower(), "group_ids": [(6, 0, [env.ref("base.group_user").id])]} for n in ("Dana Okafor", "Marcus Bell", "Priya Raman")])
    env.flush_all()
    env.cr.execute("UPDATE handoff_run SET create_date = create_date - interval '30 days' WHERE id = %s", [project.live_run_id.id])
    contracts = project._moved("contract").filtered(lambda c: c.state == "active")
    for c in contracts.filtered("next_visit")[:40]:
        visit = c.visit_ids.filtered(lambda v: v.state == "planned")[:1]
        visit.date = today - timedelta(days=r.randint(1, 28))
        if r.random() < .93:
            work(team[1], lambda env, v=visit: v.with_env(env).action_done())
    for n, text in enumerate(["No cooling in the walk-in", "Rooftop unit is loud", "Water under the furnace", "Thermostat is blank", "Heat pump keeps restarting", "Fan won't stop", "No heat on the second floor", "Freezer is at -2", "Burning smell from the unit", "Filter light is on", "Chiller alarm", "Quote for a new unit"]):
        owner = r.choice(contracts).partner_id if n % 4 else r.choice(project._moved("customer").filtered(lambda p: p.is_company and not p.service_contract_ids))
        env["service.request"].sudo()._receive(site, {"id": f"month-{n}", "customer": owner.ref, "summary": text, "phone": owner.phone or "", "urgency": r.choice(["urgent", "routine"])})
    # The office dealt with most of the contracts that were ending, and forgot two.
    ending = contracts.filtered(lambda c: c.date_end and c.date_end <= today + timedelta(days=60))
    for c in ending[2:]:
        work(team[0], lambda env, c=c: c.with_env(env).write({"date_end": c.date_end + timedelta(days=365)}))
    ending[:2].write({"date_end": today - timedelta(days=3)})
    for e in project._moved("equipment").filtered(lambda e: e.serial_no.startswith("TEMP-"))[:2]:
        work(team[1], lambda env, e=e: e.with_env(env).write({"serial_no": str(r.randint(10 ** 11, 10 ** 12))}))
    project._accept("Dana Okafor")

link = project.get_base_url() + project.get_portal_url()
env.cr.commit()
print("Next:", project.blocker)
print("Customer's page:", link)
