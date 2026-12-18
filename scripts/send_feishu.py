#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""飞书群「自定义机器人」Webhook 发送脚本，零第三方依赖。

读取 <工作区>/config.json：
  delivery.feishu.webhook_url   飞书群 -> 设置 -> 群机器人 -> 添加机器人 -> 自定义机器人 -> 复制 Webhook
  delivery.feishu.secret        可选：机器人「签名校验」密钥，开启后必填
  delivery.feishu.name          群名称（仅用于日志，可空）

用法：
  python scripts/send_feishu.py --text "一段文案"
  python scripts/send_feishu.py --text-file digest/_msg_feishu.txt
  python scripts/send_feishu.py --text "..." --dry-run
"""
import argparse
import base64
import hashlib
import hmac
import json
import os
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

from send_log import log_send


def home_dir():
    return Path(os.environ.get("BRIEF_HOME") or os.getcwd()).resolve()


def load_json(path, what):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise ValueError(f"{what}不存在: {path}")
    except json.JSONDecodeError as e:
        raise ValueError(f"{what}不是合法 JSON ({path}): {e}")


def chunk_text(text, max_bytes=28000):
    if len(text.encode("utf-8")) <= max_bytes:
        return [text]
    chunks, buf, size = [], "", 0
    for line in text.splitlines(keepends=True):
        lb = len(line.encode("utf-8"))
        if size + lb <= max_bytes:
            buf += line
            size += lb
            continue
        if buf.strip():
            chunks.append(buf.rstrip("\n"))
        buf, size = "", 0
        while line:
            cut = len(line)
            while cut > 1 and len(line[:cut].encode("utf-8")) > max_bytes:
                cut //= 2
            chunks.append(line[:cut].rstrip("\n"))
            line = line[cut:]
    if buf.strip():
        chunks.append(buf.rstrip("\n"))
    return [c for c in chunks if c.strip()]


def gen_sign(secret, timestamp):
    """飞书自定义机器人签名：以 "{timestamp}\\n{secret}" 为 key 对空串做 HMAC-SHA256。"""
    string_to_sign = f"{timestamp}\n{secret}"
    digest = hmac.new(string_to_sign.encode("utf-8"), b"", hashlib.sha256).digest()
    return base64.b64encode(digest).decode("ascii")


def post_text(webhook, content, secret="", timeout=15):
    payload = {"msg_type": "text", "content": {"text": content}}
    if secret:
        ts = str(int(time.time()))
        payload["timestamp"] = ts
        payload["sign"] = gen_sign(secret, ts)
    data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(webhook, data=data, headers={"Content-Type": "application/json; charset=utf-8"}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            body = resp.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"HTTP {e.code}: {e.read().decode('utf-8', 'replace')[:200]}")
    except urllib.error.URLError as e:
        raise RuntimeError(f"网络错误: {e.reason}")
    try:
        result = json.loads(body)
    except json.JSONDecodeError:
        raise RuntimeError(f"响应不是合法 JSON: {body[:200]}")
    code = result.get("code", result.get("StatusCode"))
    if code not in (0, None):
        raise RuntimeError(f"飞书返回错误: {result}")
    return result


def main(argv=None):
    for s in (sys.stdout, sys.stderr):
        try:
            s.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass
    ap = argparse.ArgumentParser(description="发送消息到飞书群自定义机器人")
    ap.add_argument("--text", help="直接发送一段文本（链接可直接点击）")
    ap.add_argument("--text-file", help="从 UTF-8 文件读取文本")
    ap.add_argument("--config", help="config.json 路径（默认 <工作区>/config.json）")
    ap.add_argument("--webhook", help="临时覆盖 Webhook 地址")
    ap.add_argument("--secret", help="临时覆盖签名密钥")
    ap.add_argument("--dry-run", action="store_true", help="只打印不发送")
    args = ap.parse_args(argv)

    home = home_dir()
    cfg_path = Path(args.config) if args.config else home / "config.json"
    try:
        config = load_json(cfg_path, "配置文件")
    except ValueError as e:
        print(f"[错误] {e}", file=sys.stderr)
        return 2
    fcfg = ((config.get("delivery") or {}).get("feishu") or {})
    webhook = (args.webhook or fcfg.get("webhook_url") or "").strip()
    secret = (args.secret if args.secret is not None else (fcfg.get("secret") or "")).strip()
    target_name = str(fcfg.get("name") or "飞书群")

    if args.text is not None:
        content = args.text
    elif args.text_file:
        p = Path(args.text_file)
        if not p.is_file():
            print(f"[错误] 文本文件不存在: {p}", file=sys.stderr)
            return 1
        content = p.read_text(encoding="utf-8").strip()
    else:
        print("[错误] 请用 --text 或 --text-file 指定内容", file=sys.stderr)
        return 2
    if not content.strip():
        print("[错误] 发送内容为空", file=sys.stderr)
        return 1

    messages = chunk_text(content.strip())
    print(f"[信息] 内容 {len(content.encode('utf-8'))} 字节，共 {len(messages)} 条")

    if args.dry_run:
        print("===== DRY RUN（不会真正发送） =====")
        for i, msg in enumerate(messages, 1):
            print(f"--- 第 {i}/{len(messages)} 条 ---\n{msg}")
        return 0

    if not webhook:
        print("[错误] 未配置飞书 Webhook：请把 config.json 的 delivery.feishu.webhook_url 填上"
              "（飞书群 → 设置 → 群机器人 → 添加机器人 → 自定义机器人 → 复制 Webhook 地址）。", file=sys.stderr)
        return 2

    for i, msg in enumerate(messages, 1):
        try:
            post_text(webhook, msg, secret)
            print(f"[成功] 第 {i}/{len(messages)} 条已发送")
            if i == len(messages):
                log_send("feishu", target_name, True, "webhook")
        except RuntimeError as e:
            print(f"[失败] 第 {i}/{len(messages)} 条: {e}", file=sys.stderr)
            return 1
        if i < len(messages):
            time.sleep(0.4)
    return 0


if __name__ == "__main__":
    sys.exit(main())
