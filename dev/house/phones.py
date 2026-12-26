"""What stands around the house, in a container beside it: the server that the app's messages go to, and a DNS server that knows nothing.
Both write down what they were asked, as lines of JSON in /said: messages.jsonl and names.jsonl. So a test sees what a phone would have got, and
whether something looked for the internet. A file /said/answer-<phone> with a number in it makes the server answer that instead of 201, and
with "never" it does not answer.
"""

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import socket
import threading
import time

SAID = Path("/said")
LIMITS = {"successful": 1, "errors": 0, "total": 1, "maximum": 500, "remaining": 499, "resetsAt": "2100-01-01T00:00:00Z"}


def write(file, what):
    with open(SAID / file, "a") as lines:
        lines.write(json.dumps({"at": round(time.time(), 2), **what}) + "\n")


class Push(BaseHTTPRequestHandler):
    def do_POST(self):
        phone, message = self.path.strip("/"), json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        wanted = SAID / f"answer-{phone}"
        answer = wanted.read_text().strip() if wanted.exists() else "201"
        write("messages.jsonl", {"phone": phone, "answer": answer, **message})
        if answer == "never":
            time.sleep(120)
            return
        body = json.dumps({"rateLimits": LIMITS} if answer == "201" else {"message": "This phone is not known", "rateLimits": LIMITS}).encode()
        self.send_response(int(answer))
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *_):
        pass


def names():
    """Answers every question with "there is no such name"."""
    server = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    server.bind(("0.0.0.0", 53))
    while True:
        question, who = server.recvfrom(4096)
        parts, at = [], 12
        while at < len(question) and question[at]:
            parts.append(question[at + 1:at + 1 + question[at]].decode(errors="replace"))
            at += 1 + question[at]
        write("names.jsonl", {"name": ".".join(parts)})
        server.sendto(question[:2] + b"\x81\x83" + question[4:6] + bytes(6) + question[12:at + 5], who)


threading.Thread(target=names, daemon=True).start()
ThreadingHTTPServer(("0.0.0.0", 80), Push).serve_forever()
