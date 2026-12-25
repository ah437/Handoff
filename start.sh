#!/bin/sh
# Install Handoff in a new Odoo database, load the example customer, and start.
#   ./start.sh          before the sale: files checked, questions waiting for the customer
#   ./start.sh live     the data is moved, so the website and API have customers to find
#   ./start.sh month    the same, plus a made-up month of use
# To start over: docker compose down -v
set -e
docker compose run --rm odoo odoo -d handoff -i handoff --stop-after-init
docker compose run --rm -T -e HANDOFF_STAGE="${1:-deal}" odoo odoo shell -d handoff --no-http < tools/demo.py
docker compose up -d
echo "Open http://localhost:8069 and sign in with admin / admin."
