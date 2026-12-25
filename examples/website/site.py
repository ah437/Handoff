"""Brightwater's website, reduced to its "Request service" page.

    python examples/website/site.py        then open http://localhost:8080

The customer types their problem here. It shows up in Odoo as a booked visit.
"""
import html
import os
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs

from northline import Northline

api = Northline(os.environ.get("NORTHLINE_URL", "http://localhost:8069"), os.environ.get("NORTHLINE_CONNECTION", "brightwater-web"), os.environ.get("NORTHLINE_KEY", "local-demo-key-not-secret"))

PAGE = """<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>Request service | Brightwater Mechanical</title>
<style>*{box-sizing:border-box}body{font:17px/1.5 system-ui,sans-serif;margin:0;color:#14263a;background:#eef4f7}header{background:#0d3b54;color:#fff;padding:18px 24px;font-weight:700;font-size:20px}
main{max-width:560px;margin:36px auto;background:#fff;padding:30px;border-radius:12px}h1{font-size:27px;line-height:1.2;margin:0 0 6px}p{margin:0 0 18px;color:#47596b}label{display:block;margin:14px 0 0;font-weight:600}
input,textarea,select{width:100%%;font:inherit;padding:11px;border:1px solid #a9bac7;border-radius:8px;margin-top:5px}button{margin-top:22px;width:100%%;padding:13px;font:inherit;font-weight:700;border:0;border-radius:8px;background:#d9480f;color:#fff}
.ok{background:#e6f5ec;border-radius:8px;padding:16px 18px;margin-bottom:18px}.no{background:#fdeceb;border-radius:8px;padding:16px 18px;margin-bottom:18px}.ok p,.no p{margin:4px 0 0;color:inherit}:focus-visible{outline:3px solid #f59f00}</style>
<header>Brightwater Mechanical</header><main>%s<h1>Something not working?</h1><p>Tell us what's wrong. Your customer number is on any invoice.</p>
<form method="post"><input type="hidden" name="id" value="%s"><label>Customer number<input name="customer" required value="%s"></label><label>What's happening?<textarea name="summary" rows="3" required>%s</textarea></label>
<label>Phone<input name="phone" type="tel" value="%s"></label><label>How soon?<select name="urgency"><option value="routine">It can wait a few days</option><option value="urgent">It's urgent</option></select></label><button>Send request</button></form></main></html>"""


class Site(BaseHTTPRequestHandler):
    def page(self, message="", form=None):
        # The id is made with the form, so pressing Send twice is still one request.
        form = form or {}
        out = (PAGE % (message, html.escape(form.get("id") or str(uuid.uuid4())), *(html.escape(form.get(k, "")) for k in ("customer", "summary", "phone")))).encode()
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(out)))
        self.end_headers()
        self.wfile.write(out)

    def do_GET(self):
        self.page()

    def do_POST(self):
        raw = self.rfile.read(min(int(self.headers.get("Content-Length", 0)), 20000)).decode("utf-8", "replace")
        form = {k: v[0] for k, v in parse_qs(raw).items()}
        status, a = api.send(form.get("customer", ""), form.get("summary", ""), id=form.get("id"), phone=form.get("phone", ""), urgency=form.get("urgency", "routine"))
        if status in (200, 201):
            when = f"We'll be there by {a['visit_date']}." if a["visit_date"] else "You don't have an active service plan, so we'll call you with a price first."
            return self.page(f'<div class="ok" role="status"><b>Thanks, {html.escape(a["customer"]["name"].rstrip("."))}.</b><p>{when} Your request number is {a["request"]}.</p></div>')
        # Visitors get something they can act on. The technical reason is for us.
        print("refused:", status, a["error"]["code"], a["error"]["message"], flush=True)
        text = "We don't have that customer number. Check your invoice, or call the office." if a["error"]["code"] == "unknown_customer" else "We couldn't send your request. Please call the office at 905-555-0100."
        self.page(f'<div class="no" role="alert"><b>That didn\'t go through.</b><p>{text}</p></div>', form)

    def log_message(self, *a):
        pass


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 8080))
    print(f"Brightwater's website: http://localhost:{port}", flush=True)
    ThreadingHTTPServer((os.environ.get("BIND", "127.0.0.1"), port), Site).serve_forever()
