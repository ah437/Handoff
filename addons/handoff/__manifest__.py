{
    "name": "Handoff",
    "summary": "From a customer's first call to their first month, starting with their own data",
    "version": "19.0.2.0.0",
    "category": "Services",
    "author": "ah437",
    "license": "LGPL-3",
    "depends": ["service_api", "portal"],
    "external_dependencies": {"python": ["openpyxl"]},
    "data": [
        "security/handoff_security.xml", "security/ir.model.access.csv", "views/handoff_project_views.xml",
        "views/deal_templates.xml", "views/portal_templates.xml", "report/handoff_report.xml",
    ],
    "assets": {"web.assets_frontend": ["handoff/static/src/scss/portal.scss"]},
    "application": True,
}
