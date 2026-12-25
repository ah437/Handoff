"""Run a move from the command line, through Odoo's JSON-2 API. Standard library only.

    export ODOO_URL=http://localhost:8069 ODOO_DB=handoff ODOO_KEY=<an API key from your Odoo profile>

    python tools/handoff_cli.py new "Brightwater Mechanical" 2027-01-04
    python tools/handoff_cli.py add 1 samples/*.csv samples/*.xlsx
    python tools/handoff_cli.py status 1
    python tools/handoff_cli.py rehearse 1

It can't answer the customer's questions, approve anything or go live. A person does those.
Exit codes: 0 fine, 1 the call failed, 2 the rehearsal didn't pass.
"""
import argparse
import base64
import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path


def call(model, method, **args):
    request = urllib.request.Request(f"{os.environ.get('ODOO_URL', 'http://localhost:8069').rstrip('/')}/json/2/{model}/{method}", json.dumps(args).encode(),
                                     {"Authorization": f"bearer {os.environ['ODOO_KEY']}", "X-Odoo-Database": os.environ.get("ODOO_DB", "handoff"), "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=300) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        try:
            problem = json.load(e)["message"]
        except (ValueError, KeyError):
            problem = e.reason
        sys.exit(f"Odoo said no ({e.code}): {problem}")
    except urllib.error.URLError as e:
        sys.exit(f"Couldn't reach Odoo: {e.reason}")


def show(project):
    s = call("handoff.project", "status", ids=[project])
    print(f"{s['stage'].upper()}: {s['next']}")
    for row in (s["summary"] or {}).get("table", []):
        print(f"  {row['name']:<20}{row['rows']:>6} rows{row['load']:>7} load{row['merged']:>5} merged{row['left_out']:>5} left out{row['waiting']:>6} waiting")
    for q in s["questions"]:
        print(f"  ? {q['text']}")
    return s


def main():
    p = argparse.ArgumentParser(description="Run a Handoff move from the command line.")
    sub = p.add_subparsers(dest="do", required=True)
    a = sub.add_parser("new"); a.add_argument("name"); a.add_argument("go_live")
    a = sub.add_parser("add"); a.add_argument("project", type=int); a.add_argument("files", nargs="+", type=Path)
    for name in ("status", "rehearse"):
        sub.add_parser(name).add_argument("project", type=int)
    o = p.parse_args()
    if not os.environ.get("ODOO_KEY"):
        sys.exit("Set ODOO_KEY to an API key from your Odoo profile first.")
    if o.do == "new":
        print("Project", call("handoff.project", "create", vals_list=[{"name": o.name, "go_live_date": o.go_live}])[0])
        return 0
    if o.do == "add":
        for path in o.files:
            r = call("handoff.project", "add_file", ids=[o.project], name=path.name, content=base64.b64encode(path.read_bytes()).decode())
            print(f"{path.name}: {r['list']}, {r['rows']} rows" + (f", {r['columns_to_check']} columns to check" if r["columns_to_check"] else "") + (f" ({r['changes']})" if r["changes"] else ""))
        call("handoff.project", "action_check", ids=[o.project])
    if o.do == "rehearse":
        call("handoff.project", "action_rehearse", ids=[o.project])
    s = show(o.project)
    if o.do == "rehearse":
        run = s["last_rehearsal"]
        for c in run["checks"]:
            print(f"  {'ok  ' if c['passed'] else 'LOOK'} {c['name']}: {c['expected']} / {c['actual']}")
        return 0 if run["passed"] else 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
