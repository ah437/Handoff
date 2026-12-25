"""The business case. Every number that goes in has a low and a high guess and a note on who said it."""

INPUTS = {  # key: (question, unit)
    "retype_hours": ("Office hours a week spent copying between spreadsheets", "hours"),
    "retype_saved": ("Part of that time the new system would save", "%"),
    "hour_cost": ("What an office hour costs, with benefits", "$"),
    "lapsed_value": ("Yearly value of contracts that ended without anyone noticing", "$"),
    "lapsed_kept": ("Part of those that would have renewed if someone had called", "%"),
    "margin": ("What's left of a renewed contract after paying for the visits", "%"),
    "setup_price": ("Setup, once", "$"),
    "year_price": ("Subscription, per year", "$"),
}
WEEKS = 48


def business_case(inputs):
    """inputs: {key: (low, high)}. The low case takes the worst end of every guess, so it's the one to plan with."""
    missing = [INPUTS[k][0] for k in INPUTS if k not in inputs]
    if missing:
        raise ValueError("Still needed: " + "; ".join(missing))
    cases = {}
    for i, name in enumerate(("low", "high")):
        v = {k: float(inputs[k][i]) for k in INPUTS}
        cost = {k: float(inputs[k][1 - i]) for k in ("setup_price", "year_price")}     # the low case pays the higher price
        time = v["retype_hours"] * WEEKS * v["retype_saved"] / 100 * v["hour_cost"]
        renewals = v["lapsed_value"] * v["lapsed_kept"] / 100 * v["margin"] / 100
        gain, monthly = time + renewals, (time + renewals - cost["year_price"]) / 12
        cases[name] = {"time": round(time), "renewals": round(renewals), "gain": round(gain), "cost": round(sum(cost.values())), "net": round(gain - sum(cost.values())),
                       "payback_months": round(cost["setup_price"] / monthly, 1) if monthly > 0 else None}
    return cases


def swing(inputs):
    """Which single guess moves the answer most? That's the one to go and check."""
    middle = {k: (sum(map(float, v)) / 2,) * 2 for k, v in inputs.items()}
    out = []
    for k, (low, high) in inputs.items():
        ends = [business_case({**middle, k: (x, x)})["low"]["net"] for x in (low, high)]
        out.append((k, abs(ends[1] - ends[0])))
    return sorted(out, key=lambda x: -x[1])
