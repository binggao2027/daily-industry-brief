#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
个人微信群发送脚本（可选模块，仅 Windows + 已登录的电脑版微信）

原理：强制把微信窗口切到前台 -> Ctrl+F 搜索目标会话 -> 回车进入 -> 剪贴板粘贴 -> 回车发送。
不注入、不改微信客户端；要求 Windows、电脑开机且已登录微信。
注意：此方式依赖微信桌面端界面自动化，可能受微信版本更新影响，也存在账号风控风险，
请自行评估是否启用；官方接口优先（企业微信 / 飞书 Webhook）。

读取 <工作区>/config.json 的 delivery.wechat.target_group 作为默认群名，可用 --target 覆盖。

用法：
  python scripts/send_wechat.py --text "测试消息"                      # 默认发到 config 配置的群
  python scripts/send_wechat.py --target "文件传输助手" --text "测试"
  python scripts/send_wechat.py --target "我的群名" --text-file msg.txt
  python scripts/send_wechat.py --find-window                          # 列出微信窗口句柄
"""

import argparse
import ctypes
import io
import json
import os
import struct
import sys
import time
from pathlib import Path

import win32clipboard as clip
import win32con
from PIL import Image
from send_log import log_send

u = ctypes.windll.user32
kernel32 = ctypes.windll.kernel32


def find_wechat_window():
    """枚举可见的微信主窗口，返回 hwnd 列表（真正的 Qt 客户端排在前面）。

    注意：本机存在两个标题为"微信"的窗口——
      - 真正的微信客户端：类名 Qt51514QWindowIcon
      - 一个 Chrome_WidgetWin_0 内核窗口（网页/内嵌），不能发消息
    以前默认取第一个会发错窗口，因此按"类名含 Qt"优先排序。
    """
    from ctypes import wintypes
    EnumProc = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    found = []  # [(hwnd, cls, is_real_client)]

    def cb(hwnd, _):
        if u.IsWindowVisible(hwnd):
            n = u.GetWindowTextLengthW(hwnd)
            if n:
                buf = ctypes.create_unicode_buffer(n + 1)
                u.GetWindowTextW(hwnd, buf, n + 1)
                t = buf.value
                if t == "微信":
                    cbuf = ctypes.create_unicode_buffer(256)
                    u.GetClassNameW(hwnd, cbuf, 256)
                    cls = cbuf.value
                    is_real = "Qt" in cls or "WeChat" in cls
                    found.append((hwnd, cls, is_real))
        return True

    u.EnumWindows(EnumProc(cb), 0)
    # 真正客户端优先；同级保持原顺序
    found.sort(key=lambda x: not x[2])
    print("[诊断] 发现的微信窗口:", [(h, c, real) for h, c, real in found])
    return [h for h, _, _ in found]


def force_foreground(hwnd):
    """用 AttachThreadInput 强制把目标窗口切到前台，防止被其它窗口抢焦点。"""
    fg = u.GetForegroundWindow()
    t_fg = u.GetWindowThreadProcessId(fg, None)
    t_me = kernel32.GetCurrentThreadId()
    t_tgt = u.GetWindowThreadProcessId(hwnd, None)
    u.AttachThreadInput(t_me, t_fg, True)
    u.AttachThreadInput(t_me, t_tgt, True)
    u.ShowWindow(hwnd, 9)  # SW_RESTORE
    u.BringWindowToTop(hwnd)
    u.SetForegroundWindow(hwnd)
    u.SetFocus(hwnd)
    u.AttachThreadInput(t_me, t_fg, False)
    u.AttachThreadInput(t_me, t_tgt, False)
    time.sleep(0.4)
    return u.GetForegroundWindow() == hwnd


def key(vk):
    u.keybd_event(vk, 0, 0, 0)
    u.keybd_event(vk, 0, 2, 0)
    time.sleep(0.1)


def ctrl(vk):
    u.keybd_event(0x11, 0, 0, 0)
    u.keybd_event(vk, 0, 0, 0)
    u.keybd_event(vk, 0, 2, 0)
    u.keybd_event(0x11, 0, 2, 0)
    time.sleep(0.2)


def set_clipboard_text(text):
    clip.OpenClipboard()
    clip.EmptyClipboard()
    clip.SetClipboardData(win32con.CF_UNICODETEXT, text)
    clip.CloseClipboard()


def set_clipboard_image(path, width=640):
    img = Image.open(path).convert("RGB")
    if width and img.width != width:
        h = int(img.height * width / img.width)
        img = img.resize((width, h), Image.LANCZOS)
    w, h = img.size
    row_bytes = ((w * 3 + 3) // 4) * 4
    data = bytearray()
    px = img.load()
    for y in range(h - 1, -1, -1):  # DIB 自下而上
        for x in range(w):
            r, g, b = px[x, y]
            data += bytes((b, g, r))
        data += bytes(row_bytes - w * 3)
    hdr = struct.pack("<IiiHHIIiiII", 40, w, h, 1, 24, 0, len(data), 0, 0, 0, 0)
    clip.OpenClipboard()
    clip.EmptyClipboard()
    clip.SetClipboardData(win32con.CF_DIB, hdr + bytes(data))
    clip.CloseClipboard()


def open_target(hwnd, target):
    """Ctrl+F 搜索目标会话名并回车进入。"""
    force_foreground(hwnd)
    ctrl(0x46)  # Ctrl+F
    time.sleep(0.6)
    set_clipboard_text(target)
    ctrl(0x56)  # Ctrl+V
    time.sleep(0.9)
    key(0x0D)   # Enter
    time.sleep(1.2)
    force_foreground(hwnd)


def send_one(hwnd, text, delay=0.8):
    """向当前会话发送一条文本。"""
    force_foreground(hwnd)
    set_clipboard_text(text)
    ctrl(0x56)
    time.sleep(0.4)
    key(0x0D)
    time.sleep(delay)


def split_text(text, sep="━━"):
    """按分隔线把简报切成多条：焦点单独一条，每个分类一条，口径并入最后一条。"""
    lines = text.splitlines()
    blocks, cur = [], []
    for ln in lines:
        if sep in ln and ln.strip().startswith(sep):
            if cur and any(s.strip() for s in cur):
                blocks.append("\n".join(cur).strip())
            cur = []
        else:
            cur.append(ln)
    if cur and any(s.strip() for s in cur):
        blocks.append("\n".join(cur).strip())
    return [b for b in blocks if b]


def main(argv=None):
    p = argparse.ArgumentParser(description="发送文本/图片到个人微信会话")
    p.add_argument("--target", help="目标会话名（默认读 config.json 的 delivery.wechat.target_group）")
    p.add_argument("--text", help="要发送的文本")
    p.add_argument("--text-file", help="从文件读取要发送的文本")
    p.add_argument("--split", action="store_true", help="按分隔线把文本切成多条依次发送")
    p.add_argument("--image", help="要发送的图片路径")
    p.add_argument("--hwnd", type=int, default=None, help="指定微信窗口句柄")
    p.add_argument("--find-window", action="store_true", help="列出微信窗口句柄")
    args = p.parse_args(argv)

    wins = find_wechat_window()
    if args.find_window:
        print("发现的微信窗口:", wins)
        return 0
    if not wins:
        print("[错误] 未找到微信窗口，请确认微信已登录且未完全关闭", file=sys.stderr)
        return 1
    target = args.target
    if not target:
        try:
            cfg = json.loads((Path(os.environ.get("BRIEF_HOME") or os.getcwd()) / "config.json").read_text(encoding="utf-8"))
            target = (((cfg.get("delivery") or {}).get("wechat") or {}).get("target_group") or "").strip()
        except Exception:
            target = ""
    if not target:
        print("[错误] 请用 --target 指定会话名，或在 config.json 的 delivery.wechat.target_group 中配置", file=sys.stderr)
        return 1
    args.target = target

    hwnd = args.hwnd if args.hwnd in wins else wins[0]
    print(f"[信息] 使用微信窗口 hwnd={hwnd}，目标会话={args.target}")

    open_target(hwnd, args.target)

    # 读取文本来源：--text 优先，其次 --text-file
    text = args.text
    if not text and args.text_file:
        with open(args.text_file, "r", encoding="utf-8") as f:
            text = f.read()

    if text:
        if args.split:
            parts = split_text(text)
            print(f"[信息] 文本切分为 {len(parts)} 条发送")
            for i, part in enumerate(parts, 1):
                send_one(hwnd, part)
                print(f"[成功] 第 {i}/{len(parts)} 条已发送 ({len(part)} 字)")
                time.sleep(0.6)
        else:
            send_one(hwnd, text)
            print(f"[成功] 文本已发送 ({len(text)} 字)")
            log_send("wechat", args.target, True, f"text:{len(text)}")

    if args.image:
        force_foreground(hwnd)
        set_clipboard_image(args.image)
        ctrl(0x56)
        time.sleep(1.0)
        key(0x0D)
        time.sleep(0.8)
        print(f"[成功] 图片已发送: {args.image}")

    if not text and not args.image:
        print("[警告] 未指定 --text/--text-file/--image，仅打开了会话")
    return 0


if __name__ == "__main__":
    sys.exit(main())
