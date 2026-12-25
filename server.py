"""Loopback only, for the workshop."""
import argparse
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from desk import Desk, Conflict


class Handler(BaseHTTPRequestHandler):
    def setup(self):
        super().setup()
        self.connection.settimeout(5)

    def reply(self, status, obj):
        html = isinstance(obj, bytes)
        content = obj if html else json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", ("text/html" if html else "application/json") + "; charset=utf-8")
        self.send_header("Content-Length", str(len(content)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy", "default-src 'self'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; img-src 'self' data:; frame-ancestors 'none'; base-uri 'none'")
        self.end_headers()
        self.wfile.write(content)

    def local(self):
        host = f"127.0.0.1:{self.server.server_port}"
        origin = "http://" + host
        if self.headers.get("Host") != host or self.headers.get("Origin", origin) != origin:
            self.reply(403, {"error": "请从本机终端显示的网址访问"})
            return False
        return True

    def do_GET(self):
        if not self.local():
            return
        if self.path == "/":
            self.reply(200, self.server.page)
        elif self.path == "/api/state":
            self.reply(200, self.server.desk.state())
        else:
            self.reply(404, {"error": "没有此资源"})

    def do_POST(self):
        if not self.local():
            return
        if self.path != "/api/action":
            return self.reply(404, {"error": "没有此资源"})
        if self.headers.get_content_type() != "application/json":
            return self.reply(415, {"error": "只接收 JSON"})
        try:
            size = int(self.headers.get("Content-Length", -1))
            if not 0 < size <= 4096:
                return self.reply(413, {"error": "请求体限 1 至 4096 字节"})
            data = json.loads(self.rfile.read(size).decode("utf-8"))
        except (ValueError, RecursionError):
            return self.reply(400, {"error": "请求体格式不正确"})
        try:
            state = self.server.desk.apply(data)
        except Conflict as exc:
            return self.reply(409, {"error": str(exc)})
        except ValueError as exc:
            return self.reply(400, {"error": str(exc)})
        self.reply(200, state)


def make_server(port=0):
    page = (Path(__file__).parent / "web/index.html").read_bytes()
    service = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    service.desk, service.page = Desk(), page
    return service


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()
    try:
        with make_server(args.port) as http:
            print(f"派单台  http://127.0.0.1:{http.server_port}/    Ctrl+C 退出", flush=True)
            http.serve_forever()
    except KeyboardInterrupt:
        pass
    except (OverflowError, OSError) as error:
        raise SystemExit(f"启动失败 {error}。检查 web/index.html 是否齐全，或尝试 --port 0。")
