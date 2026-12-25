"""How a customer's system sends service requests. Standard library only, so it can be copied as it is."""
import hashlib
import hmac
import json
import time
import urllib.error
import urllib.request
import uuid


class Northline:
    def __init__(self, url, connection, key, timeout=10):
        self.url, self.connection, self.key, self.timeout = url.rstrip("/"), connection, key, timeout

    def headers(self, body, now=None):
        stamp = str(int(now if now is not None else time.time()))
        signature = hmac.new(self.key.encode(), stamp.encode() + b"." + body, hashlib.sha256).hexdigest()
        return {"Content-Type": "application/json", "X-Connection": self.connection, "X-Timestamp": stamp, "X-Signature": signature}

    def call(self, method, path, body=b"", now=None):
        """Returns (status, answer). A refused request is an answer too. Only a dead network raises."""
        request = urllib.request.Request(self.url + path, body or None, self.headers(body, now), method=method)
        try:
            with urllib.request.urlopen(request, timeout=self.timeout) as r:
                return r.status, json.load(r)
        except urllib.error.HTTPError as e:
            try:
                return e.code, json.load(e)
            except ValueError:
                return e.code, {"error": {"code": "http", "message": f"HTTP {e.code}", "fix": "Try again later."}}

    def send(self, customer, summary, id=None, tries=3, wait=1, **more):
        """The id is made once, before the first try. That's what makes it safe to try again."""
        body = json.dumps({"id": id or str(uuid.uuid4()), "customer": customer, "summary": summary, **more}).encode()
        for n in range(tries):
            try:
                status, answer = self.call("POST", "/service/v1/requests", body)
                if status < 500:
                    return status, answer
            except OSError:
                status, answer = 0, {"error": {"code": "network", "message": "No answer.", "fix": "Call us instead."}}
            time.sleep(wait * 2 ** n)
        return status, answer

    def look_up(self, id):
        return self.call("GET", f"/service/v1/requests/{id}")
