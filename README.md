# Handoff

When a company signs a new customer, someone usually has to copy that customer's details from the sales system into billing, and then again into the support system. It's slow, details get missed, and sometimes the same customer ends up in billing twice.

Handoff does that copying automatically, and asks a person when it isn't sure.

![A deal is closed, a possible duplicate is checked, and all three systems end up with the same customer](docs/images/demo.gif)

I'm a Business Technology Management student, and this is a personal project. I built it around a made-up heating and refrigeration company called Brightwater Mechanical, so I'd have realistic people and problems to design for.

## How it works

1. A salesperson marks a deal as closed.
2. Handoff checks that nothing important is missing, like a contact email.
3. It looks for the same company in billing. "Harbour Foods Ltd" and "Harbor Foods Limited" are probably the same customer, so it stops and lets someone in billing decide.
4. It sets the customer up in billing and opens a case for the support team.
5. It updates the sales system, so everyone can see it's done.

![The main page, showing which customers are done, retrying or missing details](docs/images/console.png)

## More than the integration

Connecting the systems is only part of the job, so I also built the parts that come before and after:

- **Discover:** enter a company's numbers to see if the project is worth doing. Sometimes the answer is no.
- **Prove:** run six live checks, including what happens when a system goes down.
- **Launch:** test the connections and look for bad data before going live.
- **Support:** open a ticket with the technical details already attached.
- **Success:** see which teams actually use it, and who might need a call.

![The discover, prove, launch, support and success pages](docs/images/lifecycle.gif)

## The hardest part

Say Handoff asks billing to create a customer. Billing does it, but the connection drops before the reply comes back. If Handoff just tries again, there are now two customers.

To avoid that, every record carries the ID from the sales system, and Handoff looks for that ID before creating anything. If something fails halfway, it picks up from the last finished step.

I wrote about this and other decisions, including when a tool like Zapier would be the better choice, in the [architecture notes](docs/04-architecture.md).

## Built with

- **Python and FastAPI** for the app and its API
- **PostgreSQL** for the data, the job queue and the history
- **REST APIs and webhooks** to connect the systems, using JSON for two of them and XML for the older billing system
- **OAuth 2.0 and single sign-on**, with different access for each team
- **pytest and Postman** for testing, with the tests running on GitHub after every push

![How the systems connect](docs/images/architecture.svg)

## Try it

You need Python 3.11 or newer, and Docker for the database.

```bash
git clone https://github.com/ah437/Handoff.git && cd Handoff
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
docker compose up -d
./run.sh
```

1. Open http://127.0.0.1:8000, sign in and pick **Sam Rivera**, who can see everything.
2. Open http://127.0.0.1:9000 and close the **Harbor Foods** deal.
3. Go back to Handoff and decide whether it's a duplicate.

To run the tests, use `python -m pytest`. To fill the Success page with sample history, use `python tools/seed_history.py`.

## What's real and what isn't

The app, the API calls, the sign-in and the tests all work. The sales, support and billing systems are small versions I run locally. The first two copy how the Salesforce and ServiceNow APIs work, but I haven't connected real accounts yet. The company, its people, the sample history and the dollar figures are made up.

I used an AI assistant while building this.

## Want to dig deeper?

- [Discovery notes](docs/01-discovery.md) and [requirements](docs/02-requirements.md)
- [Business case](docs/12-business-value.md) and [pitch deck](docs/pitch-deck.pptx)
- [API reference](docs/05-api-reference.md) and [testing](docs/08-testing-and-uat.md)
- [User guide](docs/10-user-and-training-guide.md) and [customer success plan](docs/15-customer-success-plan.md)

Next, I want to connect it to a real Salesforce developer account.
