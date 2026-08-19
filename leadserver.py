#!/usr/bin/env python3
"""
HERMES CO. — Local backend for the store (lead capture + USDT verify)
Runs on :8095. Caddy reverse-proxies /lead and /verify here.
- POST /lead?name=&email=  -> logs to leads.csv (local), returns ok
- POST /verify?tx=0x...    -> runs payment_verifier.check_tx against our wallet
The Gmail is used ONLY here (server-side send) and is NEVER in the public HTML.
"""
import urllib.parse, json, csv, os, datetime, subprocess, sys

from http.server import BaseHTTPRequestHandler, HTTPServer

LEADS_CSV = os.path.join(os.path.dirname(__file__), "leads.csv")
VERIFIER = os.path.join(os.path.dirname(__file__), "payment_verifier.py")
FIELDS = ["timestamp", "email", "source", "intent", "note", "status"]

def log_lead(name, email):
    if not os.path.exists(LEADS_CSV):
        with open(LEADS_CSV, "w", newline="") as f:
            csv.DictWriter(f, fieldnames=FIELDS).writeheader()
    row = {"timestamp": datetime.datetime.now().isoformat(timespec="seconds"),
           "email": email, "source": "store", "intent": "kit",
           "note": name, "status": "new"}
    with open(LEADS_CSV, "a", newline="") as f:
        csv.DictWriter(f, fieldnames=FIELDS).writerow(row)

def verify_tx(tx):
    try:
        out = subprocess.run([sys.executable, VERIFIER, "check-tx", tx, "--min-usd", "249"],
                             capture_output=True, text=True, timeout=40)
        return out.stdout.strip() or out.stderr.strip()
    except Exception as e:
        return f"verify error: {e}"

class H(BaseHTTPRequestHandler):
    def _send(self, code, body):
        self.send_response(code); self.send_header("Content-Type", "application/json")
        self.send_header("Access-Control-Allow-Origin", "*"); self.end_headers()
        self.wfile.write(body.encode())
    def do_POST(self):
        q = urllib.parse.urlparse(self.path).query
        p = urllib.parse.parse_qs(q)
        if self.path.startswith("/lead"):
            name = (p.get("name") or [""])[0]; email = (p.get("email") or [""])[0]
            if not email or "@" not in email:
                return self._send(400, json.dumps({"ok": False, "msg": "bad email"}))
            log_lead(name, email)
            return self._send(200, json.dumps({"ok": True}))
        if self.path.startswith("/verify"):
            tx = (p.get("tx") or [""])[0]
            if len(tx) < 20:
                return self._send(400, json.dumps({"ok": False, "msg": "bad tx"}))
            res = verify_tx(tx)
            return self._send(200, json.dumps({"ok": True, "result": res}))
        return self._send(404, json.dumps({"ok": False}))
    def log_message(self, *a): pass

if __name__ == "__main__":
    print("lead/verify backend on :8095")
    HTTPServer(("127.0.0.1", 8095), H).serve_forever()
