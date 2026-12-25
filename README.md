# Handoff

**When a deal closes, the customer shows up in billing and the service desk without anyone retyping it.**

![Closing a deal, reviewing a possible duplicate, and seeing all three systems agree](docs/images/demo.gif)

I'm a Business Technology Management student, and I built this to practise the work of a solutions engineer: figure out what a customer needs, design something, make it work, and explain it.

The customer is made up. Brightwater Mechanical is a heating and refrigeration service company where sales emails billing, billing retypes the customer, and the service desk retypes it again. In the scenario, customers wait three and a half days for a first call, and one was billed twice because its name was spelled two ways.

## What it does

1. A salesperson closes a deal in the CRM.
2. The hub checks that the record is complete. If not, it tells sales what's missing.
3. It looks for the same company in billing. If it isn't sure, it stops and asks a person.
4. It creates or links the billing customer, sets up the service desk account and opens a case.
5. It writes the new IDs and status back to the CRM.

If a system is down, it waits and tries again. If a reply gets lost halfway, it picks up where it stopped without creating anything twice.

![Console showing customers that are done, retrying and missing data](docs/images/console.png)

## How it fits together

![Architecture](docs/images/architecture.svg)

| Tool | Why I chose it |
|---|---|
| Python and FastAPI | Python was the language named most often in the postings I read. FastAPI documents the API for me. |
| PostgreSQL | One database does the queue, the history and the ID links |
| REST, JSON, XML, OAuth 2.0, webhooks | What the three systems speak. Billing is XML on purpose, because older systems often are. |
| Postman | Lets someone check the APIs without reading my code |

I considered Zapier and Make. They're quicker for the simple path but weaker at stopping for a decision and resuming. The [architecture notes](docs/04-architecture.md) cover that and the other trade-offs.

## Run it

You need Python 3.11 or newer and PostgreSQL. I tested on Python 3.13. If you have Docker, `docker compose up -d` starts the database.

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
docker compose up -d
./run.sh
```

- Sandbox systems: http://127.0.0.1:9000
- Console: http://127.0.0.1:8000 (login `admin` / `handoff-demo`)

Close the **Harbor Foods** deal in the sandbox to see the duplicate check.

<details><summary>Using your own PostgreSQL instead of Docker</summary>

```sql
CREATE ROLE handoff LOGIN PASSWORD 'handoff';
CREATE DATABASE handoff OWNER handoff;
CREATE DATABASE handoff_test OWNER handoff;
```
</details>

```bash
python -m pytest                                               # 32 tests
npx newman run postman/handoff.postman_collection.json --delay-request 250   # with the app running and a new database
```

## What's real and what isn't

- **Real:** the hub, the API calls, the retries, the duplicate checks, the tests and the timings.
- **Stand-ins:** the CRM, service desk and billing system run locally. The first two copy the request shapes of Salesforce and ServiceNow. I haven't connected live accounts yet. [The steps are here](docs/13-connect-live-accounts.md).
- **Made up:** the company, its people and every dollar figure.

## The consulting side

| Stage | Document |
|---|---|
| Understand | [Discovery](docs/01-discovery.md), [requirements](docs/02-requirements.md), [process maps](docs/03-process-maps.md) |
| Design | [Architecture and trade-offs](docs/04-architecture.md), [API reference](docs/05-api-reference.md), [field mapping](docs/06-field-mapping.md) |
| Deliver | [Implementation plan](docs/07-implementation-plan.md), [testing and UAT](docs/08-testing-and-uat.md), [demo script](docs/09-demo-script.md) |
| Hand over | [User and training guide](docs/10-user-and-training-guide.md), [support runbook](docs/11-runbook.md) |
| Prove value | [Business case](docs/12-business-value.md) |

The business case is modest at this company's size, and the document says so.

## Why this project

I first looked at internship postings in Canada and the US to see what employers ask for. I tracked 421 titles and read the available text of 50. Requirements, documentation, solution design and testing came up most often after teamwork and customer meetings, and they tended to appear together. [Research and its limits](research/README.md) · [What this project covers and misses](research/COVERAGE_AUDIT.md)

## My role

This was an independent project. It covers the research, the customer scenario, the hub, the sandbox systems, the tests and the documents. I used an AI assistant for research, code and drafting.

## What I'd do next

Connect a free Salesforce org and a ServiceNow developer instance, then have two people run the acceptance scripts.
