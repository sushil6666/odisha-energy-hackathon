"""Small scoring service for complaint software. This computer only; keeps and logs nothing.
POST http://127.0.0.1:8777/score  {"complaints": [{"complaint_id": "1", "complaint_text": "...", "section": "S01"}]}
Header: X-Key, from service.key beside the data."""
import hmac, json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import pandas as pd
from common import auth
from common.safe import Refused, safe_main
from p6 import engine, predict, urgency

PORT, MAX_BYTES, MAX_ROWS = 8777, 1_000_000, 500


def handle(e, lim, body):
    """Returns (status, answer). Error answers never repeat what was sent."""
    try:
        rows = json.loads(body)["complaints"]
        if not isinstance(rows, list) or not 0 < len(rows) <= MAX_ROWS: return 400, {"error": f"send 1 to {MAX_ROWS} complaints"}
        return 200, {"results": json.loads(predict.predict(e, pd.DataFrame(rows), lim).to_json(orient="records"))}
    except Refused as x: return 400, {"error": str(x)}
    except (ValueError, KeyError, TypeError, AttributeError): return 400, {"error": "bad request"}
    except Exception: return 500, {"error": "could not score"}


def handler(e, lim, key):
    class H(BaseHTTPRequestHandler):
        def log_message(self, *a): pass
        def send(self, s, d):
            b = json.dumps(d).encode(); self.send_response(s); self.send_header("Content-Type", "application/json"); self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
        def ok(self):  # blocks web pages that try to reach a local service
            return self.headers.get("Host", "").split(":")[0] in ("127.0.0.1", "localhost") and not self.headers.get("Origin")
        def do_GET(self): self.send(200, {"status": "ready", "trained_on": e["n"]}) if self.ok() and self.path == "/health" else self.send(404, {"error": "not found"})
        def do_POST(self):
            try: n = int(self.headers.get("Content-Length", 0))
            except ValueError: n = 0
            if not hmac.compare_digest(self.headers.get("X-Key", "").encode(), key.encode()): return self.send(401, {"error": "key missing or wrong"})
            if not self.ok() or self.path != "/score": return self.send(404, {"error": "not found"})
            if not 0 < n <= MAX_BYTES: return self.send(413, {"error": "too large or empty"})
            self.send(*handle(e, lim, self.rfile.read(n)))
    return H


@safe_main
def main():
    e = engine.read()
    if e is None: raise Refused("Run ./run.sh desk first.")
    print(f"Scoring service on http://127.0.0.1:{PORT}/score (Ctrl+C to stop)")
    ThreadingHTTPServer(("127.0.0.1", PORT), handler(e, urgency.limits(), auth.service_key())).serve_forever()
if __name__ == "__main__": main()
