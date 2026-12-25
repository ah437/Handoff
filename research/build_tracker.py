"""Build posting_tracker.csv from public internship listing data.

Usage: python build_tracker.py SIMPLIFY_listings.json VANSH_listings.json
Titles are kept only if they describe customer-facing technical, consulting,
implementation, integration or business-platform work. No skills are inferred
from a title; skills come only from coded_descriptions.csv.
"""
import csv, json, re, sys, datetime as dt

CA = re.compile(r"canada|, (ON|QC|BC|AB|MB|NS|NB|SK|NL)\b", re.I)
NOT_US = re.compile(r"\bUK\b|united kingdom|ireland|germany|france|india|singapore|spain|netherlands|poland|australia", re.I)

# First match wins. (category, relevance tier, pattern)
RULES = [
 ("Forward Deployed / Customer Engineer", "core", r"forward deployed|customer engineer|field engineering"),
 ("Solutions Architect", "core", r"solutions? architect"),
 ("Solutions / Sales Engineer", "core", r"pre-?sales|partner (solutions )?engineer|solutions? engineer|sales engineer|solution integration|solutions engineering"),
 ("Professional Services / Delivery", "core", r"professional services|delivery consultant|client consulting"),
 ("Customer Success / Technical Support", "core", r"customer success|technical account|support specialist|technical support|support engineer|customer solutions|client solutions"),
 ("Implementation", "core", r"implementation"),
 ("Integration", "core", r"integration (analyst|specialist|consult)|integrations|partner integration|ai integration|data integration|power platform integration"),
 ("Technical / Technology Consultant", "core", r"technical consult|technology consult|tech consult|consulting engineer|consult"),
 ("Enterprise Platforms", "adjacent", r"servicenow|salesforce|\bsap\b|power platform|\berp\b|enterprise solutions|enterprise software solutions"),
 ("Business / Technology Solutions", "adjacent", r"business technology solutions|technology solutions|business solutions|ai solutions|solution builder|m365 solutions"),
 ("Business Systems Analyst", "adjacent", r"business systems|systems analyst|business analyst|business & systems"),
 ("Process Automation", "related", r"automation (specialist|developer|intern|student|engineer)|ai automation|operations automation|automation and ai|ai (&|and) automation"),
]
# Hardware, chip, lab, actuarial, investment, pure cyber or pure data roles share these words but not the work.
DROP = re.compile(r"actuar|firmware|hardware|embedded|vehicle|chassis|thermal|asic|chip|camera|physical|body controls|optimus|low voltage|\blv\b|high voltage|battery|"
  r"crypto|cyber|red team|drone|risk|portfolio|treasury|finance|account|tax |investment|quant|data scien|research|market data|equity|equities|payment|"
  r"process integration|channel integration|signal integrity|materials|phd|scientist|product manage|product owner|apprentic|marketing|human resources|"
  r"repair|overhaul|robotics|pcb|test integration|test solutions|pension|geospatial|cloud solutions engineer|visa consulting|innovation consultant|media studio|student assistant|"
  r"people analytics|experience design|insurance solutions|governance|agricultural|new grad|associate$|sre|site reliability|factory|service tooling|si platforms|software integration engineer|power solutions|crimes|access control|content integration|race support|electrical|supercharger|service engineering|controls support|enzyme|investigator|quality engineering|personal lines|training and placement|energy systems|digital implementation|consultant relations|seller strategy|consumer business|software tool|test automation|qa automation|automation qa|design automation|hardware|characterization|tools and automation|industrial automation|network|plant|process systems|r&d|devops|software engineer co-op, backend|data engineer|product performance|gis\b|clinical|sap security|process control|controls|manufactur|mechanical|lab ", re.I)

PA_DROP = re.compile(r"test|validation|quality assurance|layout|photonic|optical|semiconductor|\brf\b|linux|laborator|cell |ot automation|phy |failure|vran|"
  r"infrastructure|security|ml ops|depot|module|duty|content|workplace|software engineering &|associate$|communications", re.I)

def clean(s): return re.sub(r"[^a-z0-9]+", " ", s.lower()).strip()
def key(c, t):
    t = re.sub(r"\bengineering\b", "engineer", clean(re.sub(r"\(.*?\)", " ", t)))
    t = re.sub(r"\b(summer|winter|fall|spring|20\d\d|intern|interns|internship|co op|coop|student|program|undergraduate|and|the|summer|months)\b", " ", t)
    return re.sub(r"\b(inc|technologies|corporation|limited)\b", "", clean(c)).split()[0], " ".join(sorted(set(t.split())))

rows, seen, dropped = [], set(), 0
for src, path in (("SimplifyJobs", sys.argv[1]), ("vanshb03", sys.argv[2])):
    for x in json.load(open(path)):
        title = x["title"]
        locs = "; ".join(x["locations"])
        cat = next(((c, tier) for c, tier, p in RULES if re.search(p, title, re.I)), None)
        if not cat or DROP.search(title): continue
        if cat[1] == "related" and PA_DROP.search(title): continue
        if CA.search(locs): country = "Canada"
        elif NOT_US.search(locs): continue
        else: country = "United States"
        k = key(x["company_name"], title) + (country,)
        if k in seen: dropped += 1; continue
        seen.add(k)
        rows.append(dict(country=country, company=x["company_name"], title=title, category=cat[0], relevance=cat[1],
            locations=locs, posted=dt.date.fromtimestamp(x["date_posted"]).isoformat(),
            status="active" if x["active"] else "expired", url=x["url"], source=src, evidence="title and link only"))
# Add postings found by search whose descriptions were readable but which are not in the listing data.
from coded_source import D
TIER = {c: t for c, t, _ in RULES}
SEPARATE = {"Associate Technical Account Intern", "Associate Delivery Consultant Intern - AIML, Professional Services", "Salesforce Implementation Intern", "2027 Platforms & Business Consulting Intern", "Technology Solutions Co-op, Personal Insurance - Fall 2026"}
for d in D:
    k = key(d["company"], d["title"]) + (d["country"],)
    toks = set(k[1].split())
    separate = d["title"] in SEPARATE  # checked by eye: same employer, different posting
    hit = None if separate else next((r for r in rows if r["evidence"] == "title and link only" and r["country"] == d["country"] and key(r["company"], r["title"])[0] == k[0]
                and (r["category"] == d["category"]) and len(toks & set(key(r["company"], r["title"])[1].split())) >= max(1, len(toks) // 2)), None)
    if hit: hit["evidence"] = "description: " + d["evidence"]; d["_t"] = hit
    else:
        r = dict(country=d["country"], company=d["company"], title=d["title"], category=d["category"], relevance=TIER[d["category"]],
            locations=d["note"] or "see link", posted="", status="unknown", url=d["url"], source="web search", evidence="description: " + d["evidence"])
        rows.append(r); d["_t"] = r
rows.sort(key=lambda r: (r["country"], r["relevance"] != "core", r["category"], r["company"]))
for i, r in enumerate(rows, 1): r["id"] = f"T{i:03}"
with open("posting_tracker.csv", "w", newline="") as f:
    w = csv.DictWriter(f, ["id"] + [k for k in rows[0] if k != "id"]); w.writeheader(); w.writerows(rows)
with open("coded_descriptions.csv", "w", newline="") as f:
    w = csv.writer(f); w.writerow("tracker_id country company title category evidence skills_in_duties skills_required skills_preferred note description_url".split())
    for d in D: w.writerow([d["_t"]["id"], d["country"], d["company"], d["title"], d["category"], d["evidence"], *(" ".join(d[k]) for k in ("duties","required","preferred")), d["note"], d["url"]])
print(len(rows), "kept;", dropped, "duplicates removed")
