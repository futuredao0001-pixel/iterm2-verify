#!/usr/bin/env python3
"""
logserver.py —— 日志注入载体的验证服务器

同时用四种常见的日志格式记录请求，用来判断：
  APC 序列（ESC _ G ...）到底能不能活着进到日志文件里。

四种模式：
  raw     原始字节直接写（自定义应用最常见）
  nginx   nginx 默认 escape=default 的行为（控制字符变成 \\xHH）
  json    escape=json 的行为
  apache  Apache 常见的转义行为

用法：
  python3 logserver.py --port 8080 --out /tmp/logs
  curl "http://127.0.0.1:8080/%1B_G..."     # 然后看 /tmp/logs/*.log
"""
import argparse
import datetime
import json
import os
import sys
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

OUT = "/tmp/logs"


def nginx_escape(s):
    """模拟 nginx escape=default：<32 或 >126 的字符变成 \\xHH"""
    out = []
    for ch in s:
        o = ord(ch)
        if ch in ('"', "\\"):
            out.append("\\" + ch)
        elif o < 32 or o > 126:
            out.append("\\x%02X" % o)
        else:
            out.append(ch)
    return "".join(out)


def json_escape(s):
    """模拟 nginx escape=json"""
    return json.dumps(s, ensure_ascii=False)[1:-1]


def apache_escape(s):
    """模拟 Apache 常见行为：控制字符变成 \\xHH，但保留部分可打印"""
    out = []
    for ch in s:
        o = ord(ch)
        if o < 32 or o == 127:
            out.append("\\x%02X" % o)
        else:
            out.append(ch)
    return "".join(out)


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    server_version = "test/1.0"

    def log_message(self, *a):
        pass  # 关掉默认 stderr 日志

    def do_GET(self):
        srv = self.server
        now = datetime.datetime.now().strftime("%d/%b/%Y:%H:%M:%S +0800")
        ip = self.client_address[0]

        # 原始请求行（未解码，含百分号编码）
        raw_line = self.requestline
        # 解码后的路径 —— 这里才有真正的 0x1B
        try:
            decoded = urllib.parse.unquote(self.path)
        except Exception:
            decoded = self.path
        ua = self.headers.get("User-Agent", "-")
        ua_decoded = urllib.parse.unquote(ua)

        rec_raw = "%s - - [%s] \"GET %s HTTP/1.1\" 200\n" % (ip, now, decoded)
        rec_nginx = "%s - - [%s] \"GET %s HTTP/1.1\" 200\n" % (
            ip, now, nginx_escape(decoded))
        rec_json = "%s - - [%s] \"GET %s HTTP/1.1\" 200\n" % (
            ip, now, json_escape(decoded))
        rec_apache = "%s - - [%s] \"GET %s HTTP/1.1\" 200\n" % (
            ip, now, apache_escape(decoded))
        rec_ua = "%s - - [%s] \"%s\" 200\n" % (ip, now, ua_decoded)

        for name, rec in (("raw", rec_raw), ("nginx", rec_nginx),
                          ("json", rec_json), ("apache", rec_apache),
                          ("ua", rec_ua)):
            p = os.path.join(srv.out, name + ".log")
            # 用二进制写，避免 Python 的编码层再处理一次
            with open(p, "ab") as f:
                f.write(rec.encode("utf-8", "surrogateescape"))

        body = b"ok\n"
        self.send_response(200)
        self.send_header("Content-Type", "text/plain")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8080)
    ap.add_argument("--bind", default="0.0.0.0")
    ap.add_argument("--out", default=OUT)
    args = ap.parse_args()

    os.makedirs(args.out, exist_ok=True)
    for n in ("raw", "nginx", "json", "apache", "ua"):
        open(os.path.join(args.out, n + ".log"), "wb").close()

    srv = ThreadingHTTPServer((args.bind, args.port), Handler)
    srv.out = args.out
    sys.stderr.write("日志服务器启动 %s:%d，输出到 %s\n"
                     % (args.bind, args.port, args.out))
    sys.stderr.write("模式: raw / nginx / json / apache / ua\n")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
