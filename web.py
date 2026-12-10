# -*- coding: utf-8 -*-
"""传输层：HTTP 路由、JSON 校验与静态文件。

学生端只提交意图，教师端才能切换阶段；
两者都通过同一组接口拿快照，没有单独的长连接。
"""
import json
import mimetypes
import os
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from rules import config as C

STATIC = "static"

# 有些系统不认识 webmanifest，显式登记一下，手机才能把它当成应用清单
mimetypes.add_type("application/manifest+json", ".webmanifest")


class Handler(BaseHTTPRequestHandler):
    room = None
    key = None
    root = None
    lan_url = ""
    lan_list = []
    protocol_version = "HTTP/1.1"

    # ---------- 输出 ----------
    def _send(self, code, body, ctype="application/json; charset=utf-8"):
        if isinstance(body, (dict, list)):
            body = json.dumps(body, ensure_ascii=False).encode("utf-8")
        elif isinstance(body, str):
            body = body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _json(self, obj, code=200):
        self._send(code, obj)

    def _file(self, rel):
        path = os.path.normpath(os.path.join(self.root, rel))
        if not path.startswith(os.path.normpath(self.root)) or not os.path.isfile(path):
            return self._send(404, {"error": "not_found"})
        ctype = mimetypes.guess_type(path)[0] or "application/octet-stream"
        if ctype.startswith("text/") or ctype in ("application/javascript",):
            ctype += "; charset=utf-8"
        with open(path, "rb") as f:
            data = f.read()
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def _body(self):
        try:
            n = int(self.headers.get("Content-Length", 0) or 0)
        except ValueError:
            n = 0
        if n <= 0:
            return {}
        raw = self.rfile.read(n)
        try:
            return json.loads(raw.decode("utf-8"))
        except Exception:
            return {}

    def _is_teacher(self, query):
        if self.client_address[0] in ("127.0.0.1", "::1"):
            return True
        return query.get("key", [""])[0] == self.key

    # ---------- GET ----------
    def do_GET(self):
        u = urllib.parse.urlparse(self.path)
        path, query = u.path, urllib.parse.parse_qs(u.query)

        if path in ("/", "/index.html"):
            return self._file("index.html")
        if path in ("/teacher", "/teacher.html"):
            return self._file("teacher.html")
        if path in ("/screen", "/screen.html"):
            return self._file("screen.html")
        if path.startswith("/static/"):
            return self._file(path[len("/static/"):])
        if path == "/api/info":
            return self._json({
                "chars": C.CHARS,
                "lan": self.lan_url,
                "lans": self.lan_list or ([self.lan_url] if self.lan_url else []),
                "teams": [{"id": str(i), "color": C.TEAM_COLORS[i - 1], "count": self.room.team_count(i)}
                          for i in range(1, C.TEAM_COUNT + 1)],
                "config": {
                    "teamCap": C.TEAM_CAP,
                    "rounds": C.ROUNDS,
                    "matchLen": C.MATCH_LEN,
                    "readyLen": C.READY_LEN,
                    "range": C.RANGE,
                    "dmgBare": C.DMG_BARE,
                    "dmgArmed": C.DMG_ARMED,
                    "pickR": C.PICK_R,
                },
                "key": self.key if self._is_teacher({}) else "",
            })
        if path == "/api/state":
            with self.room.lock:
                return self._json(self.room.snapshot())
        return self._send(404, {"error": "not_found"})

    # ---------- POST ----------
    def do_POST(self):
        u = urllib.parse.urlparse(self.path)
        path, query = u.path, urllib.parse.parse_qs(u.query)
        data = self._body()

        if path == "/api/join":
            p, err = self.room.join(data.get("name"), data.get("team"), data.get("char"))
            if err:
                return self._json({"ok": False, "error": err}, 400)
            with self.room.lock:
                snap = self.room.snapshot(p)
            return self._json({"ok": True, "token": p.token, "id": p.id,
                               "team": p.team, "name": p.name, "state": snap})

        if path == "/api/leave":
            self.room.leave(data.get("token"))
            return self._json({"ok": True})

        if path == "/api/input":
            snap, err = self.room.apply_input(data.get("token"), data)
            if err == "session":
                return self._json({"ok": False, "error": "session"}, 401)
            return self._json({"ok": True, "state": snap})

        if path == "/api/mode":
            if not self._is_teacher(query) and data.get("key") != self.key:
                return self._json({"ok": False, "error": "forbidden"}, 403)
            mode = data.get("mode")
            if mode not in ("lobby", "practice", "match"):
                return self._json({"ok": False, "error": "bad_mode"}, 400)
            self.room.set_mode(mode)
            with self.room.lock:
                return self._json({"ok": True, "state": self.room.snapshot()})

        return self._send(404, {"error": "not_found"})

    def log_message(self, fmt, *args):
        pass


def make_server(room, key, root, port, lan_url="", lan_list=None):
    handler = type("BoundHandler", (Handler,), {
        "room": room, "key": key, "root": root,
        "lan_url": lan_url, "lan_list": list(lan_list or [])})
    return ThreadingHTTPServer(("0.0.0.0", port), handler)
