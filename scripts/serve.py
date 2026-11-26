#!/usr/bin/env python3
"""Serve existing docs on loopback; no build or remote publishing."""
from __future__ import annotations

import argparse
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import sys
import webbrowser

ROOT = Path(__file__).resolve().parents[1]


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="仅在 127.0.0.1 浏览已生成的 docs 网站，不重建、不上传。")
    parser.add_argument("--port", type=int, default=8000, help="端口，默认 8000；0 自动选择空闲端口")
    parser.add_argument("--no-browser", action="store_true", help="不自动打开本机浏览器")
    args = parser.parse_args(argv)
    if not 0 <= args.port <= 65535:
        parser.error("--port 必须在 0 至 65535 之间")
    docs = ROOT / "docs"
    if not (docs / "index.html").is_file():
        print("缺少 docs/index.html；请使用完整交付文件，或先运行 python scripts/build.py。", file=sys.stderr)
        return 1
    handler = partial(SimpleHTTPRequestHandler, directory=str(docs))
    try:
        server = ThreadingHTTPServer(("127.0.0.1", args.port), handler)
    except OSError as error:
        print(f"无法绑定 127.0.0.1:{args.port}：{error}。若端口占用，请加 --port 8001 或 --port 0。", file=sys.stderr)
        return 1
    url = f"http://127.0.0.1:{server.server_port}/"
    with server:
        print(f"本地网页：{url}\n仅绑定回环地址，不是外网服务。按 Ctrl+C 退出。", flush=True)
        if not args.no_browser:
            try:
                if not webbrowser.open(url):
                    print("未能自动打开浏览器，请手动打开上面的地址。", file=sys.stderr)
            except webbrowser.Error as error:
                print(f"浏览器未打开：{error}；请手动打开上面的地址。", file=sys.stderr)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            print("\n本地服务已停止。", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
