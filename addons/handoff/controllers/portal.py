import base64

from odoo import _, http
from odoo.exceptions import AccessError, MissingError, UserError
from odoo.http import request

from odoo.addons.portal.controllers.portal import CustomerPortal

MAX_BYTES = 10_000_000


class HandoffPortal(CustomerPortal):
    """The customer's side. They open a private link, with no account, to answer questions and approve the move."""

    def _project(self, project_id, access_token):
        try:
            return self._document_check_access("handoff.project", project_id, access_token)
        except (AccessError, MissingError):
            raise request.not_found() from None

    def _page(self, project, **extra):
        return request.render("handoff.portal_page", {"project": project, "page_name": "handoff", "token": project.access_token, "here": "move", "error": None, "saved": None, "today": None, **extra})

    def _try(self, project, action, saved):
        """Run something the customer asked for. If it isn't allowed, undo it and say why in plain words."""
        try:
            with request.env.cr.savepoint():
                action()
        except UserError as e:
            return self._page(project, error=str(e))
        return self._page(project, saved=saved)

    @http.route("/my/handoff/<int:project_id>", type="http", auth="public", website=True)
    def show(self, project_id, access_token=None, **kw):
        return self._page(self._project(project_id, access_token))

    @http.route("/my/handoff/<int:project_id>/proposal", type="http", auth="public", website=True)
    def proposal(self, project_id, access_token=None, **kw):
        project = self._project(project_id, access_token)
        if not project.share_proposal:
            raise request.not_found()
        return request.render("handoff.proposal_page", {"project": project, "page_name": "handoff", "token": project.access_token, "here": "proposal"})

    @http.route("/my/handoff/<int:project_id>/proposal.pdf", type="http", auth="public", website=True)
    def proposal_pdf(self, project_id, access_token=None, **kw):
        project = self._project(project_id, access_token)
        if not project.share_proposal:
            raise request.not_found()
        return self._show_report(model=project, report_type="pdf", report_ref="handoff.action_proposal", download=True)

    @http.route("/my/handoff/<int:project_id>/results", type="http", auth="public", website=True)
    def results(self, project_id, access_token=None, **kw):
        project = self._project(project_id, access_token)
        if not project.live_run_id or not project.measure_ids:
            raise request.not_found()
        return request.render("handoff.results_page", {"project": project, "page_name": "handoff", "token": project.access_token, "here": "results"})

    @http.route("/my/handoff/<int:project_id>/answer", type="http", auth="public", methods=["POST"], website=True)
    def answer(self, project_id, access_token=None, who="", **form):
        project = self._project(project_id, access_token)
        who = who.strip()[:80] or project.partner_id.name or _("The customer")
        given = {}
        for q in project.question_ids:
            value = form.get(f"typed_{q.id}", "").strip() or form.get(f"q_{q.id}", "")
            if value and value != q.answer:
                given[q] = value

        def save():
            for q, value in given.items():
                try:
                    q._answer(value, who)
                except UserError as e:
                    raise UserError(f"{q.name} {e}") from e
            if given:
                project.action_check()
                project.message_post(body=_("%(who)s answered %(n)s questions.", who=who, n=len(given)))
        left = _("Saved. Thank you.") if given else _("Nothing new to save.")
        return self._try(project, save, left)

    @http.route("/my/handoff/<int:project_id>/file", type="http", auth="public", methods=["POST"], website=True)
    def new_file(self, project_id, access_token=None, upload=None, entity="", **kw):
        project = self._project(project_id, access_token)

        def save():
            if project.live_run_id:
                raise UserError(_("Your data is already live. Ask your consultant about changes."))
            raw = upload.read(MAX_BYTES + 1) if upload else b""
            if not raw:
                raise UserError(_("Choose a file first."))
            if len(raw) > MAX_BYTES:
                raise UserError(_("That file is over 10 MB."))
            if entity not in project.file_ids.mapped("entity"):
                raise UserError(_("Choose which list this file replaces."))
            f = project.env["handoff.file"].create({"project_id": project.id, "name": upload.filename[:120], "data": base64.b64encode(raw), "entity": entity})
            project.action_check()
            project.message_post(body=_("The customer sent a new file: %(name)s. %(changes)s.", name=f.name, changes=f.changes))
        return self._try(project, save, _("Got it. We've read the new file."))

    @http.route(["/my/handoff/<int:project_id>/<any(approve,accept):what>"], type="http", auth="public", methods=["POST"], website=True)
    def sign(self, project_id, what, access_token=None, who="", **kw):
        project = self._project(project_id, access_token)

        def save():
            if len(who.strip()) < 3:
                raise UserError(_("Type your full name to sign."))
            (project._approve if what == "approve" else project._accept)(who.strip()[:80])
        return self._try(project, save, _("Approved. Your consultant can now go live.") if what == "approve" else _("Accepted. Welcome aboard."))

    @http.route("/my/handoff/<int:project_id>/report", type="http", auth="public", website=True)
    def report(self, project_id, access_token=None, **kw):
        project = self._project(project_id, access_token)
        return self._show_report(model=project, report_type="pdf", report_ref="handoff.action_report", download=True)
