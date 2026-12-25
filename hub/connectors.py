"""One small client per outside system. Each records its calls so the console can show them."""
import threading
import time
import xml.etree.ElementTree as ET

import httpx
from defusedxml.ElementTree import fromstring as safe_parse

from . import config
from .errors import Rejected, Temporary


class Connector:
    name = "system"

    def __init__(self, base_url):
        self.http = httpx.Client(base_url=base_url, timeout=10)
        self.calls = []

    def _send(self, method, path, log=True, **kw):
        try:
            r = self.http.request(method, path, **kw)
        except httpx.TransportError as e:
            if log:
                self.calls.append({"system": self.name, "request": f"{method} {path}", "status": "no reply"})
            raise Temporary(f"{self.name} did not reply ({type(e).__name__})")
        if log:
            sent = kw.get("json") or kw.get("content") or kw.get("params")
            self.calls.append({"system": self.name, "request": f"{method} {path}", "sent": sent,
                               "status": r.status_code, "returned": self._readable(r)})
        return r

    @staticmethod
    def _readable(r):
        if "json" in r.headers.get("content-type", ""):
            return r.json()
        return r.text[:2000]

    def _check(self, r):
        if r.status_code == 429 or r.status_code >= 500:
            wait = r.headers.get("retry-after", "")
            raise Temporary(f"{self.name} is unavailable (HTTP {r.status_code})", int(wait) if wait.isdigit() else None)
        if r.status_code >= 400:
            raise Rejected(f"{self.name} rejected the request (HTTP {r.status_code}): {r.text[:200]}")
        return r


class OAuthConnector(Connector):
    """Client credentials flow. A 401 triggers one token refresh, then one more try."""

    token_path = ""
    client_id = client_secret = ""

    def __init__(self, base_url):
        super().__init__(base_url)
        self._token, self._expires, self._lock = None, 0.0, threading.Lock()

    def token(self, force=False):
        with self._lock:
            if force or not self._token or time.time() > self._expires:
                # log=False keeps the secret and the token out of the step log.
                r = self._send("POST", self.token_path, log=False, data={
                    "grant_type": "client_credentials", "client_id": self.client_id, "client_secret": self.client_secret})
                if r.status_code in (400, 401):
                    raise Rejected(f"{self.name} refused our login. Check the client ID and secret.")
                body = self._check(r).json()
                self._token = body["access_token"]
                self._expires = time.time() + int(body.get("expires_in", 900)) - 30
            return self._token

    def call(self, method, path, **kw):
        r = self._send(method, path, headers={"Authorization": f"Bearer {self.token()}"}, **kw)
        if r.status_code == 401:
            r = self._send(method, path, headers={"Authorization": f"Bearer {self.token(force=True)}"}, **kw)
        return self._check(r)


class CRM(OAuthConnector):
    """Salesforce REST API shape."""

    name = "CRM"
    token_path = "/services/oauth2/token"
    client_id, client_secret = config.CRM_CLIENT_ID, config.CRM_CLIENT_SECRET
    data = f"/services/data/{config.CRM_API_VERSION}"

    def get(self, kind, record_id):
        return self.call("GET", f"{self.data}/sobjects/{kind}/{record_id}").json()

    def update(self, kind, record_id, fields):
        self.call("PATCH", f"{self.data}/sobjects/{kind}/{record_id}", json=fields)

    def query(self, soql):
        page = self.call("GET", f"{self.data}/query", params={"q": soql}).json()
        records = page["records"]
        while not page.get("done", True):
            page = self.call("GET", page["nextRecordsUrl"]).json()
            records += page["records"]
        return records


class ServiceDesk(OAuthConnector):
    """ServiceNow Table API shape."""

    name = "Service desk"
    token_path = "/oauth_token.do"
    client_id, client_secret = config.DESK_CLIENT_ID, config.DESK_CLIENT_SECRET

    def find(self, table, field, value):
        r = self.call("GET", f"/api/now/table/{table}", params={"sysparm_query": f"{field}={value}", "sysparm_limit": 1})
        rows = r.json()["result"]
        return rows[0] if rows else None

    def find_or_create(self, table, ref_field, ref, fields):
        """Look for our reference first, so a retry after a lost reply finds the earlier record."""
        found = self.find(table, ref_field, ref)
        if found:
            return found, False
        return self.call("POST", f"/api/now/table/{table}", json={**fields, ref_field: ref}).json()["result"], True


class Billing(Connector):
    """Older XML-over-HTTP API with a key in the header."""

    name = "Billing"

    def __init__(self, base_url):
        super().__init__(base_url)
        self.http.headers["X-Api-Key"] = config.BILLING_API_KEY

    def search(self, **params):
        root = safe_parse(self._check(self._send("GET", "/customers", params=params)).text)
        return [self._to_dict(c) for c in root.findall("customer")]

    def create(self, fields):
        root = ET.Element("customer")
        for k, v in fields.items():
            ET.SubElement(root, k).text = str(v or "")
        r = self._check(self._send("POST", "/customers", content=ET.tostring(root, encoding="unicode"),
                                   headers={"Content-Type": "application/xml"}))
        return self._to_dict(safe_parse(r.text)), r.status_code == 201

    @staticmethod
    def _to_dict(node):
        return {child.tag: child.text or "" for child in node}
