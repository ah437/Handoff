import json
import time

from psycopg2 import IntegrityError

from odoo import fields, http
from odoo.exceptions import ConcurrencyError
from odoo.http import request

from ..models.connection import Refused

MAX_BYTES = 64_000


class ServiceApi(http.Controller):
    """POST a service request, GET it back. Every call is logged, refused ones too, because those are the ones people ask about."""

    @http.route("/service/v1/requests", type="http", auth="public", methods=["POST"], csrf=False, save_session=False)
    def create(self, **kw):
        return self._answer(lambda connection, body: connection._receive(body))

    @http.route("/service/v1/requests/<string:external_id>", type="http", auth="public", methods=["GET"], csrf=False, save_session=False, readonly=False)
    def read(self, external_id, **kw):
        return self._answer(lambda connection, body: connection._look_up(external_id))

    def _answer(self, work):
        start, web = time.time(), request.httprequest
        body = web.get_data()[:MAX_BYTES + 1]
        Connection = request.env["service.connection"].sudo()
        connection, note = Connection, {}
        try:
            if len(body) > MAX_BYTES:
                raise Refused(413, "too_large", "The body is over 64 KB.", "Send the summary only. Photos aren't supported yet.")
            connection = Connection._find(web.headers.get("X-Connection"))
            connection._check_signature(web.headers.get("X-Timestamp"), web.headers.get("X-Signature"), body, note)
            with request.env.cr.savepoint():
                status, out = work(connection, body)
        except IntegrityError as e:
            # Two retries of the same request arrived together. Start over, and this one will find the other's result.
            raise ConcurrencyError("service.request") from e
        except Refused as e:
            status, out = e.status, {"error": {"code": e.code, "message": e.message, "fix": e.fix}}
        call = request.env["service.call"].sudo().create({
            "connection_id": connection.id, "method": web.method, "path": web.path[:200], "status": status, "code": out.get("error", {}).get("code") or ("repeat" if out.get("repeat") else "ok"),
            "body": body[:4000].decode("utf-8", "replace"), "answer": json.dumps(out)[:4000], "ms": round((time.time() - start) * 1000), "clock_off": note.get("clock_off", 0), "came_at": fields.Datetime.now(), **request.env["service.call"]._fingerprint(body)})
        out["call"] = call.id
        return request.make_json_response(out, status=status)
