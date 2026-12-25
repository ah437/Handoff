#!/bin/sh
# Install Handoff in a new Odoo database, add the example customer, and start.
set -e
docker compose run --rm odoo odoo -d handoff -i handoff --stop-after-init
docker compose run --rm -T odoo odoo shell -d handoff --no-http < tools/demo.py
docker compose up -d
echo "Open http://localhost:8069 and sign in with admin / admin."
