"""Field mapping between systems. docs/06-field-mapping.md describes the same rules in words."""
from . import config


def missing_fields(account, contact):
    records = {"account": account, "contact": contact or {}}
    out = []
    for path, label in config.RULES["required_fields"].items():
        record, field = path.split(".")
        if not str(records[record].get(field) or "").strip():
            out.append(label)
    return out


def postal(code):
    return (code or "").replace(" ", "").replace("-", "").upper()


def to_billing(account, contact):
    return {
        "externalRef": account["Id"],
        "companyName": account["Name"].strip(),
        "street": account["BillingStreet"],
        "city": account["BillingCity"],
        "region": account.get("BillingState"),
        "postalCode": postal(account["BillingPostalCode"]),
        "country": account.get("BillingCountry"),
        "phone": account.get("Phone"),
        "billingEmail": contact["Email"].lower(),
    }


def to_desk_account(account):
    return {
        "name": account["Name"].strip(),
        "street": account["BillingStreet"],
        "city": account["BillingCity"],
        "state": account.get("BillingState") or "",
        "zip": account["BillingPostalCode"],
        "phone": account.get("Phone") or "",
    }


def to_desk_contact(contact, desk_account_id):
    return {
        "first_name": contact.get("FirstName") or "",
        "last_name": contact["LastName"],
        "email": contact["Email"].lower(),
        "phone": contact.get("Phone") or "",
        "account": desk_account_id,
    }


def to_case(account, opportunity, billing_id, desk_account_id, desk_contact_id):
    return {
        "short_description": f"Onboard new contract: {account['Name'].strip()}",
        "description": (f"Contract: {opportunity['Name']}\nValue: {opportunity.get('Amount')}\n"
                        f"Closed: {opportunity.get('CloseDate')}\nBilling customer: {billing_id}\n"
                        "First step: call the site contact within one business day."),
        "account": desk_account_id,
        "contact": desk_contact_id,
        "priority": "2",
    }
