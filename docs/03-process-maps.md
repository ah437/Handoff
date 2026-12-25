# 3. Process maps

## Today

```mermaid
flowchart LR
  A[Deal closed in CRM] --> B[Sales exports a spreadsheet]
  B --> C[Email to billing]
  C --> D[Billing retypes the customer]
  D --> E{Looks familiar?}
  E -- guess --> F[Email to service desk]
  F --> G[Service desk retypes it and opens a case]
  G --> H{Contact missing?}
  H -- yes --> I[Email sales and wait]
  I --> G
  H -- no --> J[First customer call]
```

Seven manual steps, two rounds of retyping, and no single place to see where a customer is stuck.

## Proposed

```mermaid
flowchart LR
  A[Deal closed in CRM] --> B[Hub checks required fields]
  B -- missing --> C[Shown as Needs data] --> B
  B -- complete --> D{Already in billing?}
  D -- clear match --> E[Link the existing customer]
  D -- not sure --> F[Person decides] --> E
  D -- no --> G[Create in billing]
  F --> G
  E --> H[Create service account and case]
  G --> H
  H --> I[IDs and status back to CRM]
  I --> J[First customer call]
```

People are still involved in two places on purpose: fixing incomplete records and deciding uncertain matches.

## Gap analysis

| Area | Today | Needed | How the gap is closed |
|---|---|---|---|
| Trigger | An email someone remembers to send | Automatic | CRM webhook, plus a check for missed deals |
| Data entry | Typed twice | Typed once | API calls with a documented field mapping |
| Duplicates | Memory | Consistent rules | Scored matching with a review step |
| Failures | Found days later | Visible straight away | Status, reason and retry on one screen |
| Sales visibility | Ask around | On the account | Status and IDs written back to the CRM |
| Ownership | Unclear | Clear | Billing owns reviews, IT owns failures |
