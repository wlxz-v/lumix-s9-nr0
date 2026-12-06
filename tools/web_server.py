#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""web_server.py — 0% NR 本地 Web 激活器后端（严格绑定 127.0.0.1）。

纯 Python 3 标准库。浏览器只做 UI，真正的串口 dq/eq 补丁在本机 Python 进程内执行，
因此无需 WebUSB/WebSerial、无驱动替换、无第三方依赖。提供：
  GET  /api/ping                 健康检查（跨域/托管页面用来探测本机后端）
  GET  /api/selftest             离线 12 处补丁校验（需固件文件）
  GET  /api/ports                列出串口
  GET  /api/detect               扫描并识别 DC-S9 FW0210 串口
  GET  /api/status?port=COMx     12 处补丁状态
  POST /api/install              {port, profile}
  POST /api/uninstall            {port, profile}
  POST /api/reapply              {port, profile}  守护：补回被相机重置的站点
  POST /api/enable_serial        冷机服务模式(04DA:2370) RAM 9340=1 开启串口
"""
import argparse
import functools
import http.server
import json
import os
import sys

TOOLS_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.dirname(TOOLS_DIR)
WEB_DIR = os.path.join(REPO_ROOT, "web")
if TOOLS_DIR not in sys.path:
    sys.path.insert(0, TOOLS_DIR)

import nr0_api as A  # noqa: E402


class Handler(http.server.SimpleHTTPRequestHandler):
    def _json(self, obj, status=200):
        body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self._cors_headers()
        self.end_headers()
        self.wfile.write(body)

    def _cors_headers(self):
        # 允许 GitHub Pages(https) 等其它源跨域调用本机 127.0.0.1 后端
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.send_header("Access-Control-Max-Age", "600")
        # Chrome Private Network Access：公网页面访问本机回环需显式允许
        self.send_header("Access-Control-Allow-Private-Network", "true")

    def do_OPTIONS(self):
        self.send_response(204)
        self._cors_headers()
        self.send_header("Content-Length", "0")
        self.end_headers()

    def do_GET(self):
        from urllib.parse import urlparse, parse_qs
        u = urlparse(self.path)
        q = parse_qs(u.query)
        if u.path == "/api/ping":
            self._json({"ok": True, "app": "nr0-web", "version": "1.0.3", "bind": "127.0.0.1"}); return
        if u.path == "/api/selftest":
            self._json(A.selftest()); return
        if u.path == "/api/ports":
            self._json({"ok": True, "ports": [{"port": p, "desc": d} for p, d in A.list_ports()]}); return
        if u.path == "/api/detect":
            port, info = A.find_port()
            self._json({"ok": bool(port), "port": port, "info": info}); return
        if u.path == "/api/status":
            port = (q.get("port") or [None])[0]
            if not port:
                self._json({"ok": False, "error": "missing port"}, 400); return
            try:
                self._json(A.status(port))
            except Exception as e:
                self._json({"ok": False, "error": str(e)}, 500)
            return
        super().do_GET()

    def do_POST(self):
        if self.path not in ("/api/install", "/api/uninstall", "/api/reapply", "/api/enable_serial"):
            self._json({"ok": False, "error": "unknown endpoint"}, 404); return
        n = int(self.headers.get("Content-Length", "0") or 0)
        raw = self.rfile.read(n) if n else b"{}"
        try:
            body = json.loads(raw.decode("utf-8") or "{}")
        except Exception:
            body = {}
        try:
            if self.path == "/api/enable_serial":
                self._json(A.enable_serial()); return
            port = body.get("port"); profile = body.get("profile", "allmax")
            if not port:
                self._json({"ok": False, "error": "missing port"}, 400); return
            if self.path == "/api/install":
                self._json(A.install(port, profile))
            elif self.path == "/api/reapply":
                self._json(A.reapply(port, profile))
            else:
                self._json(A.uninstall(port, profile))
        except Exception as e:
            self._json({"ok": False, "error": str(e)}, 500)

    def log_message(self, fmt, *args):
        sys.stdout.write("[web] " + (fmt % args) + "\n"); sys.stdout.flush()


def main():
    ap = argparse.ArgumentParser(description="LUMIX DC-S9 0% NR 本地 Web 激活器")
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--self-check", action="store_true")
    args = ap.parse_args()
    if args.self_check:
        st = A.selftest()
        print("WEB_SERVER SELF-CHECK: selftest=%s ports=%d profiles=%d" % (st.get("ok"), len(A.list_ports()), len(A.PUBLIC_PROFILES)))
        return 0 if st.get("ok") else 2
    handler = functools.partial(Handler, directory=WEB_DIR)
    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", args.port), handler)
    print("NR0 Web Activator -> http://127.0.0.1:%d/  (Ctrl+C 停止)" % args.port)
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")
    finally:
        httpd.server_close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
