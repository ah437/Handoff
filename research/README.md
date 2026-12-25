# Internship research

Done on 24 December 2026.

## What was collected

| Level | Postings | Canada | US | Used for |
|---|--:|--:|--:|---|
| Title, employer, location and link | 435 | 88 | 347 | Which roles exist, where, and at which employers |
| Description text I could read | 66 | 22 | 44 | All skill percentages |

**The goal was 150 or more postings with skills extracted. I have 435 tracked postings, but only 66 with readable descriptions.** Job boards mostly returned part of each description, so 64 of the 66 are excerpts and 2 are fuller page summaries. The percentages are based on 66, never on 435.

The first round read 50. A second round added 16 for account management, customer success, professional services, pre-sales and customer engineering.

By closeness to solutions engineering work:

| | Canada | US |
|---|--:|--:|
| Core: solutions, sales, customer, implementation, integration, consulting | 37 | 166 |
| Adjacent: business systems, enterprise platforms, technology solutions | 36 | 100 |
| Related: business process automation | 15 | 81 |

## What stands out

1. **Working with people leads the list.** Customer meetings were in 44% of the postings I read and teamwork in 39%. Requirements, solution design and documentation were in a third each. Any single tool comes up much less: Salesforce 12%, ServiceNow 9%.
2. **After the sale, the words change.** Account management and customer success postings talk about adoption, onboarding, health and removing blockers. The first version of this project showed almost none of that.
3. **Support roles expect investigation.** The clearest support posting I found wanted logs, Postman, SQL and knowledge base articles. It didn't state a country, so it isn't in the counts, but it shaped the Support page.
4. **Few Canadian postings use the exact titles.** Only 37 of 88 are core roles.
5. **"Forward deployed engineer" is now common.** It is in 54 tracked titles. The work overlaps with solutions engineering but usually expects stronger coding.
6. **AI came up in 18 of 66.** The project has one small, optional AI feature. That shows judgement about where to use it more than depth.
7. **US postings mention demos more:** 15 of 44, against 1 of 22 in Canada. Process improvement goes the other way: 4 of 44 and 8 of 22. The groups are small, so this is a hint and not a finding.

## Titles worth adding to a search

| Title | Example seen |
|---|---|
| Forward Deployed Engineer | Salesforce, Element Fleet, GeoComply |
| Associate Delivery Consultant | Amazon Web Services, Toronto and US |
| Customer and Partner Solutions Engineering | Google |
| Associate Technical Account Manager | Adobe, Okta, Yardi (Toronto) |
| Technology or Advisory Summer Analyst | Accenture Canada |
| Technical Support Consultant | Adobe |
| Enterprise Platforms, Platforms Consulting | Kinaxis (Ottawa), West Monroe |
| Business Technology Solutions, BizApps | ZS, AbbVie, BDO Canada |
| Go-to-market automation, AI solutions | CrowdStrike, AstraZeneca Canada |
| Integration Analyst | Emerging Tech, SWBC |

## How deep interns are expected to go

From the two fullest descriptions: HireVue asked for classroom or project familiarity with APIs, HTTP status codes, JSON and XML. Kinaxis asked for hands-on scripting, basic API and authentication knowledge, and the ability to read and fix code. Neither expected production experience.

## What may separate strong candidates

This is my judgement, not something the data proves. Many students can list Python and SQL. Fewer can show that they:

- turned a vague request into written requirements and traced them to tests
- handled the parts of an integration that go wrong
- explained a trade-off, including when their own solution isn't the best choice
- told a customer that the money case is modest

## Limits

- The two public lists lean toward tech roles and may miss consulting, banking and co-op portal postings. LinkedIn, Handshake and university portals weren't searched directly.
- No tracked posting came from some target employers, including Microsoft, HubSpot, Stripe and Shopify. That reflects these sources and filters, not whether those employers hire interns.
- Titles were sorted by rules in `build_tracker.py`, so some are misfiled. The same job may appear twice under different wording.
- One person coded the skills. Three US postings had no stated country, so it was inferred from the employer.
- Two Canadian postings have developer titles. They were kept because the listed work is integration.
- 104 postings were marked active in the lists, 278 expired and 53 unknown. Check each link before relying on it.

## Files

| File | What it is |
|---|---|
| [posting_tracker.csv](posting_tracker.csv) | All 435 postings with links, category and evidence level |
| [coded_descriptions.csv](coded_descriptions.csv) | The 66 read postings with their skills |
| [skills_matrix.csv](skills_matrix.csv) | Every skill: counts, countries, companies, categories, required or preferred, importance, where it is shown |
| [SKILLS_RANKING.md](SKILLS_RANKING.md) | The rankings |
| [skill_pairs.csv](skill_pairs.csv) | Skills that appear together |
| [COVERAGE_AUDIT.md](COVERAGE_AUDIT.md) | The finished project against the postings |

Listing data comes from the public [SimplifyJobs](https://github.com/SimplifyJobs/Summer2027-Internships) and [vanshb03](https://github.com/vanshb03/Summer2027-Internships) repositories. To rebuild, download their `listings.json` files, then run `build_tracker.py`, `rank_skills.py` and `audit.py` in that order.

## Choosing the technology

| Option | Decision | Reason |
|---|---|---|
| Python | Used | In 8 of 66 postings; useful in every target role |
| REST, JSON, webhooks, OAuth | Used | The core of integration work |
| PostgreSQL and SQL | Used | Free, and one tool covers the queue and history |
| Postman | Used | In 4 of 66; free |
| GitHub | Used | Where the project lives |
| Salesforce, ServiceNow | API shapes, plus packages ready to deploy | The two platforms named most. Live accounts need a sign-up. |
| JavaScript | Minimal | In 5 of 66, always as a preference |
| Power Platform, Dynamics 365 | Not used | Seen in Canadian postings only; a second platform would add setup, not skills |
| Jira, Confluence | Not used | Useful, but better shown through real teamwork |
| Docker | Used | One command to run it, and it can be hosted later |
| Single sign-on (OpenID Connect) | Used | Named by Okta and by implementation and support roles |
| Power BI | Not used | In 1 of 66. The health data is available as JSON if a reporting tool needs it. |
| HubSpot | Not used | Not in the 66. A second CRM would repeat the same skill. |
| Zapier, Make | Considered | Not mentioned in the 66; compared in the architecture notes |
| Figma | Not used | Not mentioned in the 66 |
