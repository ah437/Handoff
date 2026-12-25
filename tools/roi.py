"""Print the business case from config/business_case.json. Change the inputs and run it again."""
import json
from pathlib import Path

A = json.loads((Path(__file__).parent.parent / "config" / "business_case.json").read_text())
n = A["contracts_per_month"] * 12


def hours(minutes, rework):
    return n * (minutes + rework * A["rework_minutes"]) / 60


before = hours(A["manual_minutes_per_contract"], A["rework_rate"])
print(f"Today: {n} contracts a year, {before:.0f} staff hours, ${before * A['loaded_hourly_cost']:,.0f}\n")
print("| | " + " | ".join(s.capitalize() for s in A["scenarios"]) + " |\n|---|" + "--:|" * len(A["scenarios"]))
rows = {k: [] for k in ("Hours saved a year", "Staff time value", "Running cost a year", "Net benefit a year", "Build cost", "Payback", "Three-year return")}
for s in A["scenarios"].values():
    saved = before - hours(s["minutes_left_per_contract"], s["rework_rate_after"])
    value = saved * A["loaded_hourly_cost"]
    net, build = value - s["yearly_run_cost"], s["build_hours"] * A["build_hourly_rate"]
    rows["Hours saved a year"].append(f"{saved:.0f}")
    rows["Staff time value"].append(f"${value:,.0f}")
    rows["Running cost a year"].append(f"${s['yearly_run_cost']:,.0f}")
    rows["Net benefit a year"].append(f"${net:,.0f}")
    rows["Build cost"].append(f"${build:,.0f}")
    rows["Payback"].append(f"{build / net * 12:.0f} months" if net > 0 else "never")
    rows["Three-year return"].append(f"{(3 * net - build) / build:+.0%}")
for k, v in rows.items():
    print(f"| {k} | " + " | ".join(v) + " |")
