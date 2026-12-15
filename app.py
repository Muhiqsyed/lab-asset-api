"""Loopback-only JSON inventory for fictional college laboratory devices."""
import argparse
from contextlib import closing
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
import re
import sqlite3
from urllib.parse import parse_qs, urlsplit

FIELDS = ("tag", "name", "location", "status")
STATUSES = {"available", "in-use", "repair"}


def validate(data):
    if not isinstance(data, dict) or set(data) != set(FIELDS):
        raise ValueError("Provide exactly tag, name, location and status.")
    if any(not isinstance(data[k], str) for k in FIELDS):
        raise ValueError("All fields must be strings.")
    tag, name, location, status = (data[k].strip() for k in FIELDS)
    if not re.fullmatch(r"[A-Z0-9-]{2,24}", tag):
        raise ValueError("Tag must be 2–24 uppercase letters, digits or hyphens.")
    if not 1 <= len(name) <= 80 or not 1 <= len(location) <= 80:
        raise ValueError("Name and location must be 1–80 characters.")
    if status not in STATUSES:
        raise ValueError("Status must be available, in-use or repair.")
    return tag, name, location, status


class Handler(BaseHTTPRequestHandler):
    def reply(self, status, payload=None):
        body = b"" if payload is None else json.dumps(payload).encode()
        self.send_response(status)
        if payload is not None:
            self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        if body:
            self.wfile.write(body)

    def body(self):
        if self.headers.get_content_type() != "application/json":
            raise ValueError("Use Content-Type: application/json.")
        size = int(self.headers.get("Content-Length", "0"))
        if not 1 <= size <= 4096:
            raise ValueError("JSON request must be 1–4096 bytes.")
        return validate(json.loads(self.rfile.read(size)))

    def handle_request(self):
        url = urlsplit(self.path)
        match = re.fullmatch(r"/assets(?:/([A-Z0-9-]{2,24}))?", url.path)
        if not match:
            return self.reply(404, {"error": "Route not found."})
        tag = match[1]
        method = self.command
        if method not in ({"GET", "POST"} if tag is None else {"GET", "PUT", "DELETE"}):
            return self.reply(405, {"error": "Method not supported on this route."})
        try:
            with closing(sqlite3.connect(self.server.db_path)) as db, db:
                db.row_factory = sqlite3.Row
                if method == "GET" and tag is None:
                    params = parse_qs(url.query, keep_blank_values=True)
                    status = params.get("status", [None])[0]
                    if params and (set(params) != {"status"} or
                                   len(params["status"]) != 1 or status not in STATUSES):
                        raise ValueError("Use one valid status filter.")
                    if status is None:
                        rows = db.execute("SELECT * FROM assets ORDER BY tag")
                    else:
                        rows = db.execute("SELECT * FROM assets WHERE status=? ORDER BY tag", (status,))
                    return self.reply(200, [dict(row) for row in rows])
                if method == "POST":
                    values = self.body()
                    db.execute("INSERT INTO assets VALUES (?, ?, ?, ?)", values)
                    db.commit()
                    return self.reply(201, dict(zip(FIELDS, values)))
                row = db.execute("SELECT * FROM assets WHERE tag=?", (tag,)).fetchone()
                if row is None:
                    return self.reply(404, {"error": "Asset not found."})
                if method == "GET":
                    return self.reply(200, dict(row))
                if method == "DELETE":
                    db.execute("DELETE FROM assets WHERE tag=?", (tag,))
                    db.commit()
                    return self.reply(204)
                values = self.body()
                if values[0] != tag:
                    raise ValueError("The tag in the body must match the URL.")
                db.execute("UPDATE assets SET name=?, location=?, status=? WHERE tag=?",
                           (*values[1:], tag))
                db.commit()
                self.reply(200, dict(zip(FIELDS, values)))
        except ValueError as error:
            self.reply(400, {"error": str(error)})
        except sqlite3.IntegrityError:
            self.reply(409, {"error": "Asset tag already exists."})

    do_GET = do_POST = do_PUT = do_DELETE = handle_request


def make_server(db_path, port=8000):
    with closing(sqlite3.connect(db_path)) as db, db:
        db.execute("CREATE TABLE IF NOT EXISTS assets "
                   "(tag TEXT PRIMARY KEY NOT NULL, name TEXT NOT NULL, "
                   "location TEXT NOT NULL, status TEXT NOT NULL)")
    server = HTTPServer(("127.0.0.1", port), Handler)
    server.db_path = db_path
    return server


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", default="lab_assets.sqlite3")
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()
    with make_server(args.db, args.port) as server:
        print(f"Lab Asset API: http://127.0.0.1:{server.server_port}/assets", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
