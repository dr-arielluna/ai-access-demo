"""A stage-friendly screen for the demo. Standard library only, works offline.

  python web.py

It opens in your browser and uses the same access check, files and log as demo.py.
Only this computer can reach it.
"""
import contextlib, io, json, re, sys, threading, time, webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

sys.dont_write_bytecode = True
import demo

PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 8000
PAGE = demo.HERE / "web.html"
LOCK = threading.Lock()
AI = {"ready": False}
sent_to_model = []  # questions that reached the model during the current "ask"
call_model = demo.ask_model


def recording_model(question, text):
    sent_to_model.append(question)
    return call_model(question, text)


demo.ask_model = recording_model


def keep_model_ready():
    """Load the local model early and keep it loaded, so answers on stage are quick."""
    while True:
        try:
            call_model("Say hello.", "Hello.")
            AI["ready"] = True
        except Exception:
            AI["ready"] = False
        time.sleep(200 if AI["ready"] else 10)


def state():
    access, details = demo.load_access(), demo.load_details()
    log = demo.LOG.read_text(encoding="utf-8").splitlines() if demo.LOG.exists() else []
    return {
        "ai": AI["ready"],
        "files": [{"name": n, "groups": sorted(a["groups"]), "label": a["label"], "kinds": demo.kinds(n),
                   "reach": demo.reach(a["groups"]), **{k: details[n][k] for k in ("owner", "updated", "shared")},
                   "open_to": [p for p in demo.PEOPLE if demo.may_use(p, a)]} for n, a in sorted(access.items())],
        "log": log, "company": demo.COMPANY,
    }


def ask(person, question, use_ai):
    sent_to_model.clear()
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        demo.ask(person, question, use_ai)
    text = out.getvalue()
    found = re.search(r"Assistant: (.*)\n\nSource: (\S+)\n", text, re.S)
    return {
        "answer": found[1] if found else "I couldn't find anything about that in the files you can open.",
        "source": found[2] if found else None,
        "model_called": bool(sent_to_model),
        "model_failed": "Local model unavailable" in text,
    }


class Handler(BaseHTTPRequestHandler):
    def reply(self, code, body, kind="application/json"):
        data = body if isinstance(body, bytes) else json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Type", kind + "; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def local(self):
        """Refuse requests that another website could send through the browser."""
        return self.headers.get("Host") in (f"localhost:{PORT}", f"127.0.0.1:{PORT}")

    def do_GET(self):
        if not self.local():
            return self.reply(403, {"error": "Local use only"})
        if self.path == "/":
            return self.reply(200, PAGE.read_bytes(), "text/html")
        if self.path == "/state":
            with LOCK:
                return self.reply(200, state())
        url = urlsplit(self.path)
        query = {k: v[0] for k, v in parse_qs(url.query).items()}
        with LOCK:
            access = demo.load_access()
            if url.path == "/file" and query.get("person") in demo.PEOPLE and query.get("name") in access:
                # Opening a file directly goes through the same access check as the assistant.
                allowed = demo.may_use(query["person"], access[query["name"]])
                return self.reply(200, {"text": demo.read(query["name"]) if allowed else None})
        self.reply(404, {"error": "Not found"})

    def do_POST(self):
        if not self.local() or self.headers.get("Content-Type") != "application/json":
            return self.reply(403, {"error": "Local use only"})
        try:
            data = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))))
            with LOCK:
                result = {}
                if self.path == "/ask" and data["person"] in demo.PEOPLE:
                    result = ask(data["person"], str(data["question"])[:200], bool(data["ai"]) and AI["ready"])
                elif self.path == "/change" and data["action"] in ("label", "fix") and data["name"] in demo.load_access():
                    with contextlib.redirect_stdout(io.StringIO()):
                        demo.change(data["action"], data["name"])
                elif self.path == "/reset":
                    demo.reset()
                else:
                    return self.reply(400, {"error": "Unknown request"})
                self.reply(200, {**result, "state": state()})
        except (KeyError, TypeError, ValueError):
            self.reply(400, {"error": "Unknown request"})

    def log_message(self, *args):
        pass


if __name__ == "__main__":
    try:
        server = ThreadingHTTPServer(("127.0.0.1", PORT), Handler)
    except OSError:
        sys.exit(f"Port {PORT} is busy. Try: python web.py {PORT + 1}")
    server.daemon_threads = True
    threading.Thread(target=keep_model_ready, daemon=True).start()
    print(f"\nThe demo is open at http://localhost:{PORT}\nKeep this window open. Press Ctrl+C to stop.\n")
    webbrowser.open(f"http://localhost:{PORT}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")
