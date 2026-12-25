"""Compute skill frequencies from coded_descriptions.csv. Writes skills_matrix.csv, skill_pairs.csv and SKILLS_RANKING.md."""
import csv, itertools, math, collections as C
P=list(csv.DictReader(open("coded_descriptions.csv"))); T=list(csv.DictReader(open("posting_tracker.csv")))
S={ # code: (label, group, SE-intern importance 1-5, where the project shows it)
"rest_api":("REST APIs","technical",5,"hub clients, sandbox APIs, API reference"),"json":("JSON","technical",5,"field mapping, webhook payloads"),
"xml":("XML","technical",2,"billing connector"),"postman":("Postman","technical",4,"postman/ collection run with Newman"),
"api_testing":("API testing","technical",4,"Postman assertions, tests/"),"integration_testing":("Integration testing","technical",4,"tests/test_flows.py"),
"testing":("Testing and test cases","technical",4,"test report, UAT scripts"),"python":("Python","technical",4,"hub and sandboxes"),
"javascript":("JavaScript","technical",2,"small console script only"),"sql":("SQL","technical",3,"PostgreSQL schema and queries"),
"webhooks":("Webhooks","technical",4,"signed CRM and service desk webhooks"),"oauth":("OAuth 2.0 / API authentication","technical",4,"client credentials flow with token refresh"),
"api_docs":("API documentation","technical",3,"docs/05-api-reference.md, OpenAPI page"),"integrations":("Application integrations","technical",5,"three-system integration"),
"data_mapping":("Data mapping / transformation","technical",4,"docs/06-field-mapping.md, hub/mapping.py"),"data_migration":("Data migration","technical",2,"customer list check on the Launch page"),
"troubleshooting":("Troubleshooting","technical",5,"runbook with reproducible failures"),"coding":("Programming / scripting (general)","technical",4,"whole codebase"),
"ai":("AI tools / AI solutions","technical",3,"optional reply drafting, hub/assist.py"),"cloud":("Cloud platforms","technical",2,"container files only"),"networking":("Networking","technical",1,"not covered"),
"data_analysis":("Data analysis","technical",2,"health score, adoption and trend"),"automation":("Workflow automation","technical",4,"event-driven onboarding workflow"),
"version_control":("Version control","technical",3,"git repository"),"data_quality":("Data quality / duplicates","technical",3,"duplicate matching and review queue"),
"requirements":("Requirements gathering","consulting",5,"docs/02-requirements.md"),"documentation":("Technical documentation","consulting",5,"docs/"),
"solution_design":("Solution design","consulting",5,"docs/04-architecture.md"),"configuration":("Platform configuration","consulting",4,"Settings page with trial runs, platforms/"),
"implementation":("Implementation support","consulting",4,"docs/07-implementation-plan.md"),"process_improvement":("Process improvement","consulting",4,"before and after workflow"),
"process_mapping":("Process mapping","consulting",4,"docs/03-process-maps.md"),"future_state":("Future-state design","consulting",4,"docs/03-process-maps.md"),
"gap_analysis":("Gap analysis","consulting",3,"docs/03-process-maps.md"),"project_coordination":("Project coordination","consulting",3,"implementation plan with owners"),
"uat":("User acceptance testing","consulting",4,"docs/08-testing-and-uat.md"),"agile":("Agile delivery","consulting",2,"not covered"),
"training":("Training","consulting",3,"docs/10-user-and-training-guide.md"),"trade_offs":("Explaining trade-offs","consulting",4,"decision log in docs/04"),
"adoption":("Product adoption","customer",4,"Success page, activity log"),"customer_health":("Customer health and success measures","customer",4,"hub/success.py, config/health.json"),"support_tickets":("Technical support workflow","customer",4,"Support page, hub/support.py"),
"sso":("Single sign-on / identity","technical",3,"OpenID Connect sign-in, hub/security.py"),"power_bi":("Power BI","platform",2,"not covered"),
"onboarding":("Customer onboarding","consulting",4,"the automated process itself; onboarding guide"),
"cross_functional":("Cross-functional collaboration","customer",4,"stakeholder map only; needs real teamwork"),"customer_meetings":("Taking part in customer meetings","customer",4,"simulated; needs real practice"),
"demos":("Product demonstrations","customer",5,"docs/09-demo-script.md, live console"),"presentations":("Presentations","customer",4,"demo script; delivering it is up to you"),
"discovery":("Customer / technical discovery","customer",5,"docs/01-discovery.md"),"product_knowledge":("Product knowledge","customer",3,"vendor-specific; not covered"),
"business_value":("Demonstrating business value","customer",5,"docs/12-business-value.md, tools/roi.py"),"problem_solving":("Problem-solving","customer",4,"runbook, decision log"),
"communication":("Written and verbal communication","customer",4,"all documents"),"explain_technical":("Explaining technical ideas simply","customer",5,"demo script, plain-language console"),
"stakeholders":("Stakeholder management","customer",4,"stakeholder map"),"poc":("Proof of concepts","customer",5,"the working build"),"objection_handling":("Handling objections","customer",3,"objection table in demo script"),
"salesforce":("Salesforce","platform",4,"API shape only until connected to a developer org"),"servicenow":("ServiceNow","platform",4,"API shape only until connected to a developer instance"),
"ms_office":("Microsoft Office","platform",2,"not covered"),"jira":("Jira","platform",2,"not covered"),"confluence":("Confluence","platform",2,"not covered"),
"dynamics365":("Dynamics 365","platform",3,"not covered"),"power_platform":("Power Platform","platform",3,"not covered"),"sap":("SAP","platform",2,"not covered"),
"netsuite":("NetSuite","platform",2,"not covered"),"workday":("Workday","platform",2,"not covered"),"oracle":("Oracle","platform",2,"not covered"),
"crm":("CRM (vendor not named)","platform",3,"CRM connector"),"erp":("ERP (vendor not named)","platform",3,"billing connector")}
n=len(P); N={c:sum(p["country"]==c for p in P) for c in("Canada","United States")}
def allsk(p): return set((p["skills_in_duties"]+" "+p["skills_required"]+" "+p["skills_preferred"]).split())
unk={k for p in P for k in allsk(p)}-set(S); assert not unk,unk
def ci(k):
    p=k/n;z=1.96;d=1+z*z/n;m=(p+z*z/(2*n))/d;h=z*math.sqrt(p*(1-p)/n+z*z/(4*n*n))/d;return f"{max(0,m-h):.0%}-{m+h:.0%}"
M=[]
for k,(l,g,imp,demo) in S.items():
    H=[p for p in P if k in allsk(p)]
    if not H: continue
    M.append(dict(skill=l,group=g,postings=len(H),percent=f"{len(H)/n:.0%}",ci95=ci(len(H)),
      canada=f"{sum(p['country']=='Canada' for p in H)}/{N['Canada']}",us=f"{sum(p['country']!='Canada' for p in H)}/{N['United States']}",
      listed_required=sum(k in p["skills_required"].split() for p in H),listed_preferred=sum(k in p["skills_preferred"].split() for p in H),listed_in_duties=sum(k in p["skills_in_duties"].split() for p in H),
      importance_1_to_5=imp,companies="; ".join(sorted({p["company"] for p in H})),categories="; ".join(sorted({p["category"] for p in H})),shown_in_project=demo))
M.sort(key=lambda r:(-r["postings"],-r["importance_1_to_5"],r["skill"]))
csv.DictWriter(f:=open("skills_matrix.csv","w",newline=""),M[0]).writeheader();csv.DictWriter(f,M[0]).writerows(M);f.close()
soft={"cross_functional","communication","problem_solving"}
pairs=C.Counter(x for p in P for x in itertools.combinations(sorted(allsk(p)-soft),2)); trip=C.Counter(x for p in P for x in itertools.combinations(sorted(allsk(p)-soft),3))
with open("skill_pairs.csv","w",newline="") as f:
    w=csv.writer(f);w.writerow(["skill_a","skill_b","postings"]);w.writerows([S[a][0],S[b][0],c] for (a,b),c in pairs.most_common(60))
tc=C.Counter((t["country"],t["relevance"]) for t in T)
def tab(g,m):
    R=[r for r in M if r["group"] in g][:m]
    return "| # | Skill | Postings | Share | 95% range | Canada | US | Required / preferred / in duties |\n|--:|---|--:|--:|---|--:|--:|---|\n"+"\n".join(f"| {i} | {r['skill']} | {r['postings']} | {r['percent']} | {r['ci95']} | {r['canada']} | {r['us']} | {r['listed_required']} / {r['listed_preferred']} / {r['listed_in_duties']} |" for i,r in enumerate(R,1))
import re
plat=[(x,sum(bool(re.search(x,t["title"],re.I)) for t in T)) for x in("salesforce","servicenow","power platform",r"\bsap\b","netsuite",r"d365|dynamics")]
o=f"""# Skills ranking

Generated by `rank_skills.py` from `coded_descriptions.csv`. Do not edit by hand.

**Read this first.** The percentages below come from **{n} postings whose text I could read** ({N['Canada']} Canadian, {N['United States']} US), not from the full tracker of {len(T)}. Of those {n}, {sum(p['evidence']=='full' for p in P)} were read through a detailed page summary and {sum(p['evidence']!='full' for p in P)} were partial excerpts. An excerpt can leave a skill out, so treat every number as a floor. With a sample this small the ranges are wide, and neighbours in a table are not reliably different.

## Technical skills (top 20)

{tab(['technical'],20)}

## Consulting and implementation skills (top 15)

{tab(['consulting'],15)}

## Customer-facing skills (all 13)

{tab(['customer'],13)}

## Technologies and platforms (top 15)

Named products and formats only.

{tab(['platform'],15)}

Python, JSON, Postman, SQL and JavaScript are ranked with the technical skills above.

Platform names in the titles of all {len(T)} tracked postings: {", ".join(f"{re.sub(r'[^a-zA-Z0-9| ]','',a).replace('bsapb','SAP').replace('d365|dynamics','Dynamics 365')} {c}" for a,c in plat)}. Titles are a separate signal and are not mixed into the shares above.

## Most common combinations

Generic traits (teamwork, communication, problem-solving) are left out.

| Pair | Postings |
|---|--:|
"""+"\n".join(f"| {S[a][0]} + {S[b][0]} | {c} |" for (a,b),c in pairs.most_common(10))+"\n\n| Set of three | Postings |\n|---|--:|\n"+"\n".join(f"| {S[a][0]} + {S[b][0]} + {S[c][0]} | {k} |" for (a,b,c),k in trip.most_common(6))+"\n"
open("SKILLS_RANKING.md","w").write(o); print(o); print(tc, C.Counter(t["evidence"] for t in T), C.Counter(t["status"] for t in T))
print(C.Counter((t["country"][:2],t["category"]) for t in T))
