"""Set up the Brightwater demo. Run through odoo shell: odoo shell -d <db> < tools/demo.py"""
import base64
import os
from pathlib import Path

folder = Path(os.environ.get("HANDOFF_SAMPLES", "samples"))
partner = env["res.partner"].create({"name": "Dana Okafor", "email": "dana@brightwater.example", "company_name": "Brightwater Mechanical"})
project = env["handoff.project"].create({"name": "Brightwater Mechanical", "partner_id": partner.id, "go_live_date": "2027-01-04", "user_id": env.ref("base.user_admin").id})
for path in sorted(p for p in folder.iterdir() if p.suffix in (".csv", ".xlsx")):
    print(project.add_file(path.name, base64.b64encode(path.read_bytes()).decode()))
project.action_check()
link = project.get_base_url() + project.get_portal_url()
env.cr.commit()
print("Next:", project.blocker)
print("Customer's page:", link)
