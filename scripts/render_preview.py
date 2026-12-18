#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把生成的 HTML 用本机 Edge / Chrome 无头模式截成长图，供自检排版与 README 预览。

用法: python scripts/render_preview.py <html> <png> [--width 430] [--height 3600]
需要本机安装 Edge 或 Chrome；找不到时返回码 1（不影响构建/发送）。
"""
import argparse
import glob
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

CANDIDATES = [
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
    "/usr/bin/google-chrome",
    "/usr/bin/chromium",
    "/usr/bin/chromium-browser",
]


def find_browser():
    for p in CANDIDATES:
        if os.path.exists(p):
            return p
    for pat in (r"C:\Program Files*\Microsoft\Edge\Application\msedge.exe",
                r"C:\Program Files*\Google\Chrome\Application\chrome.exe"):
        hits = glob.glob(pat)
        if hits:
            return hits[0]
    for name in ("msedge", "google-chrome", "chromium", "chromium-browser"):
        hit = shutil.which(name)
        if hit:
            return hit
    return None


def main(argv=None):
    for s in (sys.stdout, sys.stderr):
        try:
            s.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass
    ap = argparse.ArgumentParser(description="无头浏览器渲染 HTML 为长图")
    ap.add_argument("html")
    ap.add_argument("png")
    ap.add_argument("--width", type=int, default=430)
    ap.add_argument("--height", type=int, default=3600)
    ap.add_argument("--scale", type=int, default=1, help="设备像素比，2 表示高清")
    args = ap.parse_args(argv)

    html_path = os.path.abspath(args.html)
    png_path = os.path.abspath(args.png)
    if not os.path.isfile(html_path):
        print(f"[错误] HTML 不存在: {html_path}", file=sys.stderr)
        return 1
    browser = find_browser()
    if not browser:
        print("[错误] 未找到 Edge / Chrome，跳过截图", file=sys.stderr)
        return 1
    Path(png_path).parent.mkdir(parents=True, exist_ok=True)
    profile = tempfile.mkdtemp(prefix="brief-render-")
    cmd = [
        browser,
        "--headless=new", "--no-sandbox", "--disable-gpu", "--hide-scrollbars",
        f"--force-device-scale-factor={args.scale}",
        f"--window-size={args.width},{args.height}",
        f"--user-data-dir={profile}",
        f"--screenshot={png_path}",
        "file:///" + html_path.replace("\\", "/"),
    ]
    try:
        proc = subprocess.run(cmd, timeout=90, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    except subprocess.TimeoutExpired:
        print("[错误] 渲染超时", file=sys.stderr)
        return 1
    if not os.path.exists(png_path) or os.path.getsize(png_path) == 0:
        tail = (proc.stdout or b"").decode("utf-8", "replace")[-400:]
        print(f"[错误] PNG 未生成: {tail}", file=sys.stderr)
        return 1
    print(f"[OK] 已渲染 {png_path} ({os.path.getsize(png_path)} 字节, {args.width}x{args.height})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
