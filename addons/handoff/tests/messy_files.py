"""Make a believable set of messy customer files, and the truth behind them.

The company, people and numbers are invented. Because the truth is known, the tests can check
that every record came out right, not just that nothing crashed.

    python tools/make_samples.py            # writes samples/
"""
import csv
import datetime
import io
import json
import random

A = "Maple,Cedar,Harbour,Granite,Lakeview,Northgate,Birch,Summit,Riverside,Elm,Stone,Prairie,Aurora,Beacon,Clover,Dundas,Eagle,Foxtail,Garrison,Heron,Iron,Juniper,Kingsway,Laurel,Meadow,Oak,Pine,Quarry,Rideau,Sterling,Tundra,Union,Valley,Willow,Yonge,Zephyr".split(",")
B = "Foods,Dental,Hotels,Logistics,Bakery,Arena,Pharmacy,Brewing,Clinic,Storage,Market,Fitness,Printing,Laundry,Dairy,Motors".split(",")
CITY = [("Toronto", "ON", "M5V"), ("Hamilton", "ON", "L8L"), ("Ottawa", "ON", "K1P"), ("Montréal", "QC", "H3B"), ("Québec", "QC", "G1R"), ("Buffalo", "NY", "142"), ("Rochester", "NY", "146"), ("London", "ON", "N6A")]
FIRST, LAST = "Nadia,Owen,Grace,Luis,Mei,Aaron,Émilie,Priya,Tom,Fatima,Jean,Sofia".split(","), "Tran,Mensah,Ortega,Zhang,Pike,Gagnon,Raman,Okafor,Lavoie,Singh,Novak,Bell".split(",")
KIND = [("Rooftop unit", "RTU"), ("Walk-in cooler", "WIC"), ("Furnace", "FRN"), ("Chiller", "CHL"), ("Exhaust fan", "EXH"), ("Heat pump", "HPM")]
PLANS = [("Basic", 1), ("Standard", 2), ("Premium", 4), ("Full care", 12)]
TODAY = datetime.date(2027, 1, 4)


def make(seed=7, customers=180):
    """Returns ({file name: bytes}, truth, planted problems)."""
    r = random.Random(seed)
    names = [f"{a} {b}" for a in A for b in B]
    r.shuffle(names)
    names += [f"{n} {w}" for w in ("West", "East", "North", "South") for n in names[:576]]
    cust, equip, contr = [], [], []
    for i in range(customers):
        city, prov, code = r.choice(CITY)
        postal = f"{code} {r.randint(1, 9)}{r.choice('ABCEGHJKLMN')}{r.randint(1, 9)}" if prov != "NY" else f"{code}{r.randint(10, 99)}"
        person = f"{r.choice(FIRST)} {r.choice(LAST)}"
        cust.append(dict(ref=f"C-{1000 + i * 3}", name=f"{names[i]} {r.choice(['Inc.', 'Ltd.', 'Limited', 'Corp.'])}", contact=person, street=f"{r.randint(1, 990)} {r.choice(A)} {r.choice(['St', 'Ave', 'Rd'])}",
                         city=city, province=prov, postal=postal, phone=f"{r.choice(['416', '905', '613', '514', '716'])}-555-{i:04}", email=f"info{i}@{names[i].split()[0].lower()}{i}.example"))
    serial = r.randint(10 ** 11, 2 * 10 ** 11)
    for c in cust:
        for _ in range(r.randint(1, 6)):
            serial += r.randint(3, 999)
            k, code = r.choice(KIND)
            equip.append(dict(ref=str(serial), name=f"{k} {len(equip) + 1}", customer_ref=c["ref"], category=k, model=f"{code}-{r.randint(100, 999)}", installed=datetime.date(r.randint(2008, 2026), r.randint(1, 12), r.randint(1, 28))))
        if r.random() < .8:
            plan, visits = r.choice(PLANS)
            start = datetime.date(r.choice([2024, 2025, 2026, 2026]), r.randint(1, 12), r.randint(1, 28))
            end = start.replace(year=start.year + r.choice([1, 2])) - datetime.timedelta(days=1)
            contr.append(dict(ref=f"SC-{5000 + len(contr)}", name=plan, customer_ref=c["ref"], value=r.randint(8, 900) * 10 + 400 + r.choice([0, 0, 50.5]), start=start, end=end, visits=visits, status="active" if end >= TODAY else "ended"))
    truth = json.loads(json.dumps(dict(customer=cust, equipment=equip, contract=contr), default=str))
    planted, C, E, K = [], [dict(c) for c in cust], [dict(e) for e in equip], [dict(k) for k in contr]

    # Customers: the same company twice, an exact copy, untidy values, a lost name
    for c in r.sample(cust, 4):
        twin = dict(c, ref=f"C-{9000 + len(planted)}", name=c["name"].replace("Inc.", "Incorporated").replace("Ltd.", "Limited").replace("Corp.", "Corporation").replace("Harbour", "Harbor"), contact="", email="")
        C.insert(r.randrange(len(C)), twin)
        planted.append(("duplicate", f"duplicate:{':'.join(sorted((c['ref'], twin['ref'])))}", "same"))
        for x in E:  # some of their equipment was filed under the second number
            if x["customer_ref"] == c["ref"] and r.random() < .5:
                x["customer_ref"] = twin["ref"]
    copy = r.choice(cust[10:])
    C.append(dict(copy))
    c = next(x for x in C if x["ref"] == cust[5]["ref"])
    planted.append(("no name", f"noname:{c['ref']}", c["name"]))
    c["name"] = ""
    for x in C:
        x["province"] = r.choice({"ON": ["ON", "Ontario", "Ont."], "QC": ["QC", "Québec", "P.Q."], "NY": ["NY", "New York"]}[x["province"]])
        x["postal"] = r.choice([x["postal"], x["postal"].lower().replace(" ", ""), x["postal"]])
        p = x["phone"].split("-")
        x["phone"] = r.choice([x["phone"], f"({p[0]}) {p[1]}-{p[2]}", f"1 {p[0]}.{p[1]}.{p[2]}"])
        x["email"] = r.choice([x["email"], x["email"].upper()])

    # Equipment: customers who aren't in the list, serials Excel shortened
    wrong = r.choice([x for x in E if not x["customer_ref"].startswith("C-9")])
    lost = wrong["customer_ref"]
    typo = lost[:-2] + lost[-1] + lost[-2] if lost[-1] != lost[-2] else lost + "0"
    if typo in {x["ref"] for x in C}:
        typo = lost + "X"
    for x in E:
        if x["customer_ref"] == lost:
            x["customer_ref"] = typo
    planted.append(("wrong customer number", f"owner:{typo}", lost))
    for x in r.sample(E, 3):
        x["_damaged"] = x["ref"]
        x["ref"] = f"{int(x['ref']):.5E}".replace("E+", "E+")
    planted.append(("damaged serials", "damaged:equipment", "temporary"))

    # Contracts: a lost value, switched dates, one number used twice, an odd status
    k = K[3]
    planted.append(("no value", f"value:{k['ref']}", str(k["value"])))
    k["value"] = None
    k = next(x for x in K[8:] if x["status"] == "active")
    planted.append(("switched dates", f"span:{k['ref']}:{k['end']}:{k['start']}", "swap"))
    k["start"], k["end"] = k["end"], k["start"]
    k = next(x for x in K[20:] if x["status"] == "active" and x["ref"] != K[3]["ref"] and x["end"] > x["start"])
    K.append(dict(k, value=round(k["value"] * .9, 2)))
    planted.append(("number used twice", f"same:contract:{k['ref']}", "0"))
    odd = [x for x in K if x["status"] == "active"][:3]
    for x in odd:
        x["status"] = "On hold - see Marcus"
    # Some contracts ran out and nobody changed the status. Not a question, but the customer will want to know.
    quiet = random.Random(seed + 1)
    for x in K:
        if x["status"] == "ended" and x["end"] > TODAY - datetime.timedelta(days=300) and quiet.random() < .45:
            x["status"] = "active"
    planted.append(("odd status", "status:on hold - see marcus", "active"))
    planted.append(("old contracts", "scope:ended", "all"))

    def dmy(d):
        return f"{d.day:02}/{d.month:02}/{d.year}"

    def mdy(d):
        return f"{d.month}/{d.day}/{d.year}"

    def quebec(v):
        return "" if v is None else f"{v:,.2f}".replace(",", "\u00a0").replace(".", ",") + " $"

    files, out = {}, io.StringIO()
    w = csv.writer(out, delimiter=";")
    w.writerow(["No client", "Customer Name", "Attention", "Address", "Town", "Prov/State", "Zip", "Tel", "E-mail", "Fax"])
    for x in C:
        w.writerow([x["ref"], x["name"], x["contact"], x["street"], x["city"], x["province"], x["postal"], x["phone"], x["email"], ""])
    files["Customer List - export FINAL (2).csv"] = out.getvalue().encode("cp1252")

    from openpyxl import Workbook
    book = Workbook()
    s = book.active
    s.title = "Equipment"
    s.append(["Brightwater Mechanical"]), s.append(["Equipment by customer, printed 2026-12-18"]), s.append([])
    s.append(["Serial No", "Unit Description", "Customer No", "Unit Type", "Model No", "Installed"])
    # Every install date in this file can be read two ways, so only the customer can say which it is.
    for x in E:
        if x["installed"].day > 12:
            x["installed"] = x["installed"].replace(day=x["installed"].day % 12 + 1)
    for t, x in zip(truth["equipment"], E):
        t["installed"] = x["installed"].isoformat()
    for x in E:
        s.append([x["ref"], x["name"], x["customer_ref"], x["category"], x["model"], dmy(x["installed"])])
    s.append([]), s.append(["Total", len(E)])
    b = io.BytesIO()
    book.save(b)
    files["Equipment by site.xlsx"] = b.getvalue()
    planted.append(("dates that read two ways", "date:equipment:installed", "day"))

    out = io.StringIO()
    w = csv.writer(out)
    w.writerow(["Contract #", "Coverage", "Client", "Montant annuel", "From", "To", "PM Visits", "Contract Status"])
    by_ref = {c["ref"]: c for c in cust}
    for i, x in enumerate(K):
        who = by_ref[x["customer_ref"]]["name"] if i % 15 == 7 and x["customer_ref"] != cust[5]["ref"] else x["customer_ref"]  # a few by name
        w.writerow([x["ref"], x["name"], who, quebec(x["value"]), mdy(x["start"]), mdy(x["end"]), x["visits"], x["status"].capitalize()])
    w.writerow(["", "", "Total", quebec(sum(x["value"] or 0 for x in K)), "", "", "", ""])
    files["contracts 2026.csv"] = out.getvalue().encode("utf-8")
    return files, truth, planted

