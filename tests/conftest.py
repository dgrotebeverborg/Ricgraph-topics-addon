import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread
import time
import pytest


@pytest.fixture
def server():
    state = {
        "digest": "a" * 64,
        "reply": '{"topic_ids":[]}',
        "calls": 0,
        "status": 200,
        "delay": 0,
        "remote": False,
    }

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_GET(self):
            state["get_calls"] = state.get("get_calls", 0) + 1
            if state.get("redirect") and self.path == "/api/tags":
                self.send_response(302)
                self.send_header("Location", "/redirected")
                self.end_headers()
                return
            self.respond(
                state.get(
                    "tags_response",
                    {"models": [{"name": "local:latest", "digest": state["digest"]}]},
                )
            )

        def do_POST(self):
            data = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            if self.path == "/api/show":
                self.respond(
                    {"remote_host": "cloud"}
                    if state["remote"]
                    else {"capabilities": ["completion", "embedding"]}
                )
                return
            state["calls"] += 1
            state["payload"] = data
            if state.get("truncated"):
                self.send_response(200)
                self.send_header("Content-Length", "1000")
                self.end_headers()
                self.wfile.write(b"{}")
                return
            if state["delay"]:
                time.sleep(state["delay"])
            if state["status"] != 200:
                self.respond({}, state["status"])
                return
            self.respond(
                state.get(
                    "chat_response",
                    {
                        "done": True,
                        "done_reason": "stop",
                        "message": {"content": state["reply"]},
                        "embeddings": [[1.0, 0.0]],
                    },
                )
            )

        def respond(self, data, status=200):
            self.send_response(status)
            self.end_headers()
            try:
                self.wfile.write(json.dumps(data).encode())
            except BrokenPipeError:
                pass

    srv = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = Thread(target=srv.serve_forever, daemon=True)
    thread.start()
    yield f"http://127.0.0.1:{srv.server_port}", state
    srv.shutdown()
    srv.server_close()
    thread.join()
