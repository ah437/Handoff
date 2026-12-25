{
    "name": "Handoff",
    "summary": "Move a new customer off spreadsheets, and prove nothing got lost",
    "version": "19.0.1.0.0",
    "category": "Services",
    "author": "ah437",
    "license": "LGPL-3",
    "depends": ["service_contracts", "portal"],
    "external_dependencies": {"python": ["openpyxl"]},
    "data": [
        "security/handoff_security.xml", "security/ir.model.access.csv", "views/handoff_project_views.xml",
        "views/portal_templates.xml", "report/handoff_report.xml",
    ],
    "assets": {"web.assets_frontend": ["handoff/static/src/scss/portal.scss"]},
    "application": True,
}
