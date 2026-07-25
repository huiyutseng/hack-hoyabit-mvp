"""Minimal standard-library Web Demo for Day 4."""

from __future__ import annotations

import html
import json
import os
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from .orchestrator import run
from .errors import AgentInputError


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        body = """<html><head><meta charset='utf-8'><title>Crypto Research Agent</title></head><body>
        <h1>Crypto Research Agent MVP</h1><form method='post'>
        <label>Coin <input name='coin' value='ETH'></label><br>
        <label>Question <input name='question' size='60' value='What moved this coin recently?'></label><br>
        <button>Run analysis</button></form></body></html>"""
        self._send(body)

    def do_POST(self):
        length = int(self.headers.get("Content-Length", 0))
        values = parse_qs(self.rfile.read(length).decode("utf-8"))
        coin = values.get("coin", ["ETH"])[0].upper()
        question = values.get("question", ["Market analysis"])[0]
        try:
            result = run(coin, question, Path("outputs-day5"), live=True, use_llm=bool(os.getenv("OPENAI_API_KEY")))
        except AgentInputError as error:
            self._send(f"<html><meta charset='utf-8'><h1>Input error</h1><p>{html.escape(str(error))}</p><a href='/'>Try again</a></html>")
            return
        body = f"<html><meta charset='utf-8'><h1>{html.escape(result['coin'])} result</h1><p>{html.escape(result['summary'])}</p><pre>{html.escape(json.dumps(result['indicators'], indent=2))}</pre><p>Evidence: {', '.join(result['evidence_ids'])}</p><a href='/'>New analysis</a></html>"
        self._send(body)

    def _send(self, body: str):
        payload = body.encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def log_message(self, *_):
        return


def serve(port: int = 8000):
    HTTPServer(("127.0.0.1", port), Handler).serve_forever()


if __name__ == "__main__":
    serve()
