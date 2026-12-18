#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""企业微信群「消息推送」机器人（Webhook）发送脚本，零第三方依赖。

读取 <工作区>/config.json：
  delivery.wecom.webhook_url   企业微信群 - 右上角 ··· -> 消息推送 -> 新建 -> 复制 Webhook
  delivery.wecom.name          群名称（仅用于日志/展示，可空）
  delivery.wecom.max_content_bytes  单条上限，默认 4096

用法：
  python scripts/send_wecom.py --text "一段文案"
  python scripts/send_wecom.py --text-file digest/_msg_wecom.txt
  python scripts/send_wecom.py --text "..." --dry-run
  python scripts/send_wecom.py --text "..." --webhook https://...   # 临时覆盖
"""
import argparse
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


def chunk_text(text, max_bytes):
    """把文本切成每段 UTF-8 字节数不超过 max_bytes 的多条消息（按行优先）。"""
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


def post_markdown(webhook, content, timeout=15):
    payload = json.dumps({"msgtype": "markdown", "markdown": {"content": content}}, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(webhook, data=payload, headers={"Content-Type": "application/json"}, method="POST")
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
    if result.get("errcode") != 0:
        raise RuntimeError(f"企业微信返回错误: {result}")
    return result


def main(argv=None):
    for s in (sys.stdout, sys.stderr):
        try:
            s.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass
    ap = argparse.ArgumentParser(description="发送消息到企业微信群机器人")
    ap.add_argument("--text", help="直接发送一段 Markdown 文本（支持 [文字](url)）")
    ap.add_argument("--text-file", help="从 UTF-8 文件读取文本")
    ap.add_argument("--config", help="config.json 路径（默认 <工作区>/config.json）")
    ap.add_argument("--webhook", help="临时覆盖 Webhook 地址")
    ap.add_argument("--dry-run", action="store_true", help="只打印不发送")
    args = ap.parse_args(argv)

    home = home_dir()
    cfg_path = Path(args.config) if args.config else home / "config.json"
    try:
        config = load_json(cfg_path, "配置文件")
    except ValueError as e:
        print(f"[错误] {e}", file=sys.stderr)
        return 2
    wcfg = ((config.get("delivery") or {}).get("wecom") or {})
    webhook = (args.webhook or wcfg.get("webhook_url") or "").strip()
    target_name = str(wcfg.get("name") or "企业微信群")
    max_bytes = int(wcfg.get("max_content_bytes") or 4096)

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

    messages = chunk_text(content.strip(), max_bytes)
    print(f"[信息] 内容 {len(content.encode('utf-8'))} 字节，共 {len(messages)} 条")

    if args.dry_run:
        print("===== DRY RUN（不会真正发送） =====")
        for i, msg in enumerate(messages, 1):
            print(f"--- 第 {i}/{len(messages)} 条 ---\n{msg}")
        return 0

    if not webhook:
        print("[错误] 未配置企业微信 Webhook：请把 config.json 的 delivery.wecom.webhook_url 填上"
              "（企业微信目标群 → 右上角 ··· → 消息推送 → 新建 → 复制 Webhook 地址）。", file=sys.stderr)
        return 2

    for i, msg in enumerate(messages, 1):
        try:
            post_markdown(webhook, msg)
            print(f"[成功] 第 {i}/{len(messages)} 条已发送")
            if i == len(messages):
                log_send("wecom", target_name, True, "webhook")
        except RuntimeError as e:
            print(f"[失败] 第 {i}/{len(messages)} 条: {e}", file=sys.stderr)
            return 1
        if i < len(messages):
            time.sleep(0.4)
    return 0


if __name__ == "__main__":
    sys.exit(main())
