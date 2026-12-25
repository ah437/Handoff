"""What the new system needs, in the order it has to be loaded."""
from collections import namedtuple

Field = namedtuple("Field", "name label kind required words")
ENTITIES = {"customer": "Customers", "equipment": "Equipment", "contract": "Service contracts"}

FIELDS = {
    "customer": [
        Field("ref", "Customer number", "key", True, "customer number|customer no|customer id|cust no|cust id|client number|account number|account no|acct|no client|numero client|code client|id"),
        Field("name", "Company name", "text", True, "customer name|company|company name|name|client|client name|account name|nom|nom du client|business name"),
        Field("contact", "Contact person", "text", False, "contact|contact name|contact person|attention|attn|site contact|personne contact"),
        Field("street", "Street", "text", False, "address|street|address 1|address line 1|street address|adresse|rue"),
        Field("city", "City", "text", False, "city|town|ville|municipality"),
        Field("province", "Province or state", "province", False, "province|state|prov|prov/state|state/province|region"),
        Field("postal", "Postal or zip code", "postal", False, "postal code|postal|zip|zip code|code postal|pc"),
        Field("phone", "Phone", "phone", False, "phone|telephone|tel|phone number|main phone|telephone no"),
        Field("email", "Email", "email", False, "email|e-mail|email address|courriel|mail"),
        Field("notes", "Notes", "text", False, "notes|comments|remarks|commentaires|memo"),
    ],
    "equipment": [
        Field("ref", "Serial number", "key", True, "serial number|serial|serial no|s/n|sn|serial #|no de serie|asset tag|unit id"),
        Field("name", "Description", "text", True, "description|equipment|unit|equipment name|unit description|equipement|asset"),
        Field("customer_ref", "Customer", "link", True, "customer number|customer no|customer id|customer|cust no|account no|client|site|location|no client|account"),
        Field("category", "Type", "text", False, "type|category|equipment type|unit type|class|categorie"),
        Field("model", "Model", "code", False, "model|model number|model no|make/model|modele"),
        Field("installed", "Install date", "date", False, "install date|installed|installation date|date installed|in service|commissioned|date installation"),
    ],
    "contract": [
        Field("ref", "Contract number", "key", True, "contract number|contract no|contract id|contract|agreement no|agreement number|no contrat|numero contrat"),
        Field("name", "Plan", "text", False, "plan|contract type|service plan|description|coverage|type|forfait"),
        Field("customer_ref", "Customer", "link", True, "customer number|customer no|customer id|customer|cust no|account no|client|no client|account"),
        Field("value", "Yearly value", "money", True, "annual value|yearly value|value|amount|annual amount|price|annual price|montant|montant annuel|contract value"),
        Field("start", "Start date", "date", True, "start date|start|from|effective date|begin|date debut|debut"),
        Field("end", "End date", "date", False, "end date|end|to|expiry|expiry date|expires|date fin|fin"),
        Field("visits", "Visits a year", "integer", False, "visits|visits per year|visits/year|frequency|pm visits|no of visits|visites"),
        Field("status", "Status", "status", False, "status|state|contract status|statut"),
    ],
}


def field(entity, name):
    return next(f for f in FIELDS[entity] if f.name == name)
