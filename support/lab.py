"""Recreate a support case against your local Odoo, then try to work out what's wrong before reading the answer.

    python support/lab.py 1

Needs the demo running with its data moved (./start.sh live).
"""
import json
import os
import sys
import time
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "examples" / "website"))
from northline import Northline  # noqa: E402

api = Northline(os.environ.get("NORTHLINE_URL", "http://localhost:8069"), "brightwater-web", "local-demo-key-not-secret")
PATH = "/service/v1/requests"


def post(customer, summary, id=None, now=None):
    return api.call("POST", PATH, json.dumps({"id": id or str(uuid.uuid4()), "customer": customer, "summary": summary, "phone": "416-555-0188"}).encode(), now)


def clock():
    """The website form stopped working last night. We didn't change anything."""
    return [post("C-1006", text, now=time.time() - 540) for text in ("No heat upstairs", "Loud fan on the roof", "Walk-in is at 9 degrees")]


def accents():
    """Some requests from the website never arrive. Marcus thinks it's mostly our Montreal customers."""
    out = []
    for text in ("No heat upstairs", "Pas de chaleur à l'étage", "Loud fan on the roof", "Fuite d'eau près du compresseur", "Thermostat is blank"):
        data = {"id": str(uuid.uuid4()), "customer": "C-1006", "summary": text}
        signed, sent = json.dumps(data).encode(), json.dumps(data, ensure_ascii=False).encode()     # signed one way, sent another
        headers, api.headers = api.headers(signed), lambda body, now=None: headers  # noqa: B023
        out.append(api.call("POST", PATH, sent))
        del api.headers
    return out


def retries():
    """Marcus has the same job on the calendar three times. The customer says she only sent it once."""
    return [post("C-1006", "Walk-in cooler is warm, food at risk") for _ in range(3)]


def contract():
    """Garrison Foods got a message saying they have no service plan. They've been with us for years!"""
    ref = os.environ.get("LAB_CUSTOMER", "C-1393")
    return [post(ref, "Freezer won't hold temperature")]


def total():
    """Priya adds up the contract file and doesn't get the number in the system. She wants to know which one is wrong."""
    return []


CASES = [clock, accents, retries, contract, total]

if __name__ == "__main__":
    if len(sys.argv) != 2 or sys.argv[1] not in "12345":
        sys.exit("\n".join([__doc__] + [f"  {i}  {c.__doc__}" for i, c in enumerate(CASES, 1)]))
    case = CASES[int(sys.argv[1]) - 1]
    print(f"From: Dana Okafor, Brightwater Mechanical\n\n  \"{case.__doc__}\"\n")
    for status, answer in case():
        print(" ", status, answer.get("error", {}).get("code") or answer.get("status"))
    print(f"\nLook in Odoo under Service Contracts > Connected Systems, or in the database.\nThe answer is in support/case-{sys.argv[1]}.md.")
