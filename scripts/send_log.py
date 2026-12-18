#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""发送结果日志：记录在 <工作区>/digest/_send_log.jsonl，用于当天判重，避免重复刷屏。

查询：
  python scripts/send_log.py                # 看今天各渠道是否已发送
  python scripts/send_log.py 2026-12-18     # 看指定日期
补记（例如你手动在群里发过了，想让自动任务别再发）：
  python scripts/send_log.py --record wecom 企业微信群 "手动发送"
  python scripts/send_log.py --record feishu 飞书群 "手动发送"
  python scripts/send_log.py --record wechat 个人微信群 "手动发送"
"""
import argparse
import json
import os
import sys
from datetime import datetime
from pathlib import Path

CHANNELS = ("wecom", "feishu", "wechat")


def home_dir():
    return Path(os.environ.get("BRIEF_HOME") or os.getcwd()).resolve()


def log_path():
    return home_dir() / "digest" / "_send_log.jsonl"


def log_send(channel, target="", ok=True, note=""):
    p = log_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    now = datetime.now()
    rec = {
        "ts": now.strftime("%Y-%m-%d %H:%M:%S"),
        "date": now.strftime("%Y-%m-%d"),
        "channel": channel,
        "target": target,
        "ok": bool(ok),
        "note": note,
    }
    with p.open("a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")


def sent_today(date, channel, target=None):
    """某天某渠道是否已有成功发送记录（target 为 None 时忽略目标名）。"""
    p = log_path()
    if not p.exists():
        return False
    for line in p.read_text(encoding="utf-8").splitlines():
        try:
            r = json.loads(line)
        except Exception:
            continue
        if r.get("date") == date and r.get("channel") == channel and r.get("ok"):
            if target is None or r.get("target") == target:
                return True
    return False


def main(argv=None):
    for s in (sys.stdout, sys.stderr):
        try:
            s.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass
    ap = argparse.ArgumentParser(description="查询/补记发送状态")
    ap.add_argument("date", nargs="?", help="查询日期 YYYY-MM-DD，默认今天")
    ap.add_argument("--record", nargs=3, metavar=("CHANNEL", "TARGET", "NOTE"),
                    help="补记一条成功发送：渠道 目标 备注")
    args = ap.parse_args(argv)

    if args.record:
        ch, target, note = args.record
        if ch not in CHANNELS:
            print(f"[错误] 未知渠道 {ch}，可选: {', '.join(CHANNELS)}", file=sys.stderr)
            return 2
        log_send(ch, target, True, note)
        print(f"[OK] 已补记 {ch} / {target} / {note}（今天 {datetime.now():%Y-%m-%d}）")
        return 0

    date = args.date or datetime.now().strftime("%Y-%m-%d")
    print(f"[状态] {date}")
    for ch in CHANNELS:
        print(f"  {ch:<7} {'已发送' if sent_today(date, ch) else '未发送'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
