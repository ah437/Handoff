# Internship research

Done on 24 December 2026.

## What was collected

| Level | Postings | Canada | US | Used for |
|---|--:|--:|--:|---|
| Title, employer, location and link | 421 | 82 | 339 | Which roles exist, where, and at which employers |
| Description text I could read | 50 | 16 | 34 | All skill percentages |

**The goal was 150 or more postings with skills extracted. I reached 421 tracked postings, but only 50 with readable descriptions.** Job boards mostly returned part of each description, so 48 of the 50 are excerpts and 2 are fuller page summaries. The percentages are based on 50, never on 421.

By closeness to solutions engineering work:

| | Canada | US |
|---|--:|--:|
| Core: solutions, sales, customer, implementation, integration, consulting | 31 | 158 |
| Adjacent: business systems, enterprise platforms, technology solutions | 36 | 100 |
| Related: business process automation | 15 | 81 |

## What stands out

1. **Few Canadian postings use the exact titles.** Only 31 of 82 are core roles. In Canada, also search for business systems analyst, technology consulting, ServiceNow or Salesforce developer, and automation co-ops.
2. **"Forward deployed engineer" has become a common title.** It is in 54 tracked titles. The work overlaps with solutions engineering but usually expects stronger coding.
3. **Teamwork, requirements, documentation and customer meetings lead the list.** Named tools come up much less often. Salesforce was in 14% of the postings I read and ServiceNow in 10%.
4. **Requirements, documentation and testing appear together.** That trio was in 7 of 50, the most common set of three. It is why this project follows one customer from discovery to handover.
5. **AI came up in 14 of 50.** This project doesn't cover it. See the [audit](COVERAGE_AUDIT.md).
6. **US postings mention demos and discovery more.** Demos: 12 of 34 in the US, 1 of 16 in Canada. Process improvement goes the other way: 3 of 34 and 6 of 16. The groups are small, so this is a hint and not a finding.

## What may separate strong candidates

This is my judgement, not something the data proves. Many students can list Python and SQL. Fewer can show that they:

- turned a vague request into written requirements and traced them to tests
- handled the parts of an integration that go wrong
- explained a trade-off, including when their own solution isn't the best choice
- told a customer that the money case is modest

## Limits

- The two public lists lean toward tech roles and may miss consulting, banking and co-op portal postings. LinkedIn, Handshake and university portals weren't searched directly.
- No tracked posting came from some target employers, including Microsoft, HubSpot, Stripe, Shopify and Accenture. That reflects these sources and filters, not whether those employers hire interns.
- Titles were sorted by rules in `build_tracker.py`, so some are misfiled. The same job may appear twice under different wording.
- One person coded the skills. Three US postings had no stated country, so it was inferred from the employer.
- Two Canadian postings have developer titles. They were kept because the listed work is integration.
- 104 postings were marked active in the lists, 277 expired and 40 unknown. Check each link before relying on it.

## Files

| File | What it is |
|---|---|
| [posting_tracker.csv](posting_tracker.csv) | All 421 postings with links, category and evidence level |
| [coded_descriptions.csv](coded_descriptions.csv) | The 50 read postings with their skills |
| [skills_matrix.csv](skills_matrix.csv) | Every skill: counts, countries, companies, categories, required or preferred, importance, where it is shown |
| [SKILLS_RANKING.md](SKILLS_RANKING.md) | The rankings |
| [skill_pairs.csv](skill_pairs.csv) | Skills that appear together |
| [COVERAGE_AUDIT.md](COVERAGE_AUDIT.md) | The finished project against the postings |

Listing data comes from the public [SimplifyJobs](https://github.com/SimplifyJobs/Summer2027-Internships) and [vanshb03](https://github.com/vanshb03/Summer2027-Internships) repositories. To rebuild, download their `listings.json` files, then run `build_tracker.py`, `rank_skills.py` and `audit.py` in that order.

## Choosing the technology

| Option | Decision | Reason |
|---|---|---|
| Python | Used | In 6 of 50 postings; useful in every target role |
| REST, JSON, webhooks, OAuth | Used | The core of integration work |
| PostgreSQL and SQL | Used | Free, and one tool covers the queue and history |
| Postman | Used | In 4 of 50; free |
| GitHub | Used | Where the project lives |
| Salesforce, ServiceNow | API shapes only | The two platforms named most. Live accounts need your own sign-up. |
| JavaScript | Minimal | In 3 of 50, always as a preference |
| Power Platform, Dynamics 365 | Not used | Seen in Canadian postings only; a second platform would add setup, not skills |
| Jira, Confluence | Not used | Useful, but better shown through real teamwork |
| Zapier, Make | Considered | Not mentioned in the 50; compared in the architecture notes |
| Figma | Not used | Not mentioned in the 50 |
