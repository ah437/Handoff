# Handoff

**When a deal closes, the customer shows up in billing and the service desk without anyone retyping it.**

![Closing a deal, reviewing a possible duplicate, and seeing all three systems agree](docs/images/demo.gif)

I'm a Business Technology Management student, and I built this to practise the whole job of working with a software customer: work out what they need, prove a solution, get it live, support it, and check that people actually use it.

The customer is made up. Brightwater Mechanical is a heating and refrigeration service company where sales emails billing, billing retypes the customer, and the service desk retypes it again. In the scenario, new customers wait three and a half days for a first call, and one was billed twice because its name was spelled two ways.

**Hiring for a specific role?** The [role guide](docs/ROLE-GUIDE.md) has a five-minute path for each one.

## What it does

A salesperson closes a deal. The hub checks the details, looks for the same company in billing, sets the customer up everywhere and writes the result back to the CRM. If it isn't sure about a match, it stops and asks a person. If a system is down, it waits and tries again without creating anything twice.

![Console showing customers that are done, retrying and missing data](docs/images/console.png)

Around that sits everything else a customer needs:

![Discover, prove, launch, support and success pages](docs/images/lifecycle.gif)

| Stage | What you can do | Why it's there |
|---|---|---|
| **Discover** | Enter a customer's numbers and get a recommendation, a business case and risks | It can say "don't do this" |
| **Prove** | Run six agreed checks that cause real outages and lost replies | Evidence instead of promises |
| **Launch** | Test the connections, check a customer list, collect sign-offs | Go-live stays blocked until it's safe |
| **Run** | Follow each customer, decide duplicates, change matching rules | Changes are tried on past pairs first |
| **Support** | Open a ticket with the facts attached, get a suggested article and a draft reply | Customer details stay out of bug reports |
| **Succeed** | See who uses it, a health score with reasons, and who to call | Points at causes, not just numbers |

## How it fits together

![Architecture](docs/images/architecture.svg)

| Tool | Why I chose it |
|---|---|
| Python and FastAPI | Python was the language named most often in the postings I read. FastAPI documents the API for me. |
| PostgreSQL | One database does the queue, the history and the reporting |
| REST, JSON, XML, OAuth 2.0, webhooks | What the three systems speak. Billing is XML on purpose, because older systems often are. |
| OpenID Connect | People sign in with their company account, and their groups decide what they can do |
| Postman | Lets someone check the APIs without reading my code |

## The hard parts

- **A reply gets lost after the work was done.** Trying again would create a second customer. Every record carries the CRM's ID, and the hub looks for it before creating anything.
- **Two names, one company.** "Harbour Foods Ltd" and "Harbor Foods Limited" score 85%. That's too close to ignore and not enough to merge, so billing decides.
- **A rule change could undo people's decisions.** The Settings page replays past pairs and warns about any it would now get wrong.
- **A good score can hide a problem.** Any failing part of the health score caps the overall status.

The [architecture notes](docs/04-architecture.md) explain these and the trade-offs, including when I'd recommend Zapier instead.

## Run it

You need Python 3.11 or newer and PostgreSQL. I tested on Python 3.13. If you have Docker, `docker compose up -d` starts the database.

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
docker compose up -d
./run.sh
```

1. Open the console at http://127.0.0.1:8000, sign in and pick **Sam Rivera** to see everything.
2. Open the sandbox at http://127.0.0.1:9000 and close the **Harbor Foods** deal.
3. Sign out and back in as **Priya** (billing) or **Tom** (service desk) to see what changes.

For the Success page, run `python tools/seed_history.py` to add eight weeks of simulated history. It's marked as simulated on screen.

<details><summary>Using your own PostgreSQL instead of Docker</summary>

```sql
CREATE ROLE handoff LOGIN PASSWORD 'handoff';
CREATE DATABASE handoff OWNER handoff;
CREATE DATABASE handoff_test OWNER handoff;
```
</details>

```bash
python -m pytest                                               # 78 tests
npx newman run postman/handoff.postman_collection.json --delay-request 250   # with the app running and a new database
```

## What's real and what isn't

- **Real:** the hub, the API calls, sign-in, retries, duplicate checks, tests and timings.
- **Stand-ins:** the CRM, service desk, billing and identity provider run locally. The first two copy the request shapes of Salesforce and ServiceNow.
- **Not proven yet:** the [Salesforce and ServiceNow packages](platforms) haven't been deployed to a live account. The AI reply helper was tested with a stand-in model.
- **Made up:** the company, its people, the usage history and every dollar figure.

## Documents

| Stage | |
|---|---|
| Before the sale | [Discovery](docs/01-discovery.md), [requirements](docs/02-requirements.md), [process maps](docs/03-process-maps.md), [business case](docs/12-business-value.md), [pitch deck](docs/pitch-deck.pptx), [demo script](docs/09-demo-script.md), [security questionnaire](docs/14-security-questionnaire.md) |
| Building it | [Architecture](docs/04-architecture.md), [API reference](docs/05-api-reference.md), [field mapping](docs/06-field-mapping.md), [implementation plan](docs/07-implementation-plan.md), [testing](docs/08-testing-and-uat.md), [connecting live accounts](docs/13-connect-live-accounts.md) |
| After go-live | [User and training guide](docs/10-user-and-training-guide.md), [support runbook](docs/11-runbook.md), [help articles](kb), [customer success plan](docs/15-customer-success-plan.md) |

## Why this project

I looked at internship postings in Canada and the US to see what employers ask for: 435 titles, and the available text of 66. Then I compared the project against them, found it stopped at go-live, and built the rest. [The research and its limits](research/README.md) · [What this covers and misses](research/COVERAGE_AUDIT.md)

## My role

This was an independent project. It covers the research, the customer scenario, the hub, the sandbox systems, the tests and the documents. I used an AI assistant for research, code and drafting.

## What I'd do next

Deploy the packages to a free Salesforce org and ServiceNow instance, then have two people run the acceptance scripts.
