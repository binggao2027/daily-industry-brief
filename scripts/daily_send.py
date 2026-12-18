#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""每日发送入口（由系统计划任务 / cron 在 config.schedule.send 时刻触发，零模型调用）。

流程：
  1. 读 config.json / brand.json / digest/latest.json；latest.date 不是今天则拒绝发送。
  2. 按渠道启用情况组装文案：企业微信（markdown 链接）、飞书（文本链接）、个人微信（纯文本 + 链接）。
  3. 某渠道今天已成功发送过（digest/_send_log.jsonl）则跳过，避免重复。
  4. 每次运行写 digest/_daily_send.log；个人微信发送成功后截图存 digest/_auto_verify_wechat_latest.png。

用法：
  python scripts/daily_send.py           # 正式发送（已发过的渠道自动跳过）
  python scripts/daily_send.py --dry-run # 只检查与打印，不发送
  python scripts/daily_send.py --home D:\\my-brief   # 指定工作区（默认 BRIEF_HOME 或当前目录）
"""
import argparse
import json
import os
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent
SKILL_DIR = SCRIPTS.parent
DEFAULT_BRAND_FILE = SKILL_DIR / "assets" / "default-brand.json"

DEFAULT_MESSAGES = {
    "wechat": "【{brand}】{date}（{weekday}）\n\n{summary}\n\n点此查看简报 👉 {url}",
    "wecom": "【{brand}】{date}（{weekday}）\n\n{summary}\n\n点此查看简报 👉 [{url}]({url})",
    "feishu": "【{brand}】{date}（{weekday}）\n\n{summary}\n\n点此查看简报 👉 {url}",
}

if sys.stdout is not None:
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
if sys.stderr is not None:
    try:
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass


def p(*args):
    """pythonw 无 stdout 时静默。"""
    if sys.stdout is not None:
        try:
            print(*args, flush=True)
        except Exception:
            pass


def home_dir(arg_home=None):
    return Path(arg_home or os.environ.get("BRIEF_HOME") or os.getcwd()).resolve()


def load_json(path, what):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise ValueError(f"{what}不存在: {path}")
    except json.JSONDecodeError as e:
        raise ValueError(f"{what}不是合法 JSON ({path}): {e}")


def load_latest(digest_dir):
    latest = digest_dir / "latest.json"
    if not latest.is_file():
        return None, f"digest/latest.json 不存在（生成任务尚未运行过？）: {latest}"
    try:
        data = json.loads(latest.read_text(encoding="utf-8"))
    except Exception as e:
        return None, f"latest.json 解析失败: {e}"
    for k in ("date", "weekday", "count", "url"):
        if k not in data:
            return None, f"latest.json 缺少字段 {k}"
    if not str(data.get("url", "")).lower().startswith(("http://", "https://")):
        return None, "latest.json 的 url 不是 http/https 链接"
    return data, None


def build_summary(data, config):
    names = data.get("categories")
    if not isinstance(names, list) or not names:
        names = [c.get("name") for c in (config.get("categories") or []) if isinstance(c, dict) and c.get("name")]
    label = str(config.get("industry_label") or "行业").strip()
    base = f"今日 {data['count']} 条{label}动态"
    if names:
        return base + "，涵盖" + "、".join(str(x) for x in names) + "，每条均可点击「阅读原文」查看来源。"
    return base + "，每条均可点击「阅读原文」查看来源。"


def build_messages(data, config, brand):
    fields = {
        "brand": str(brand.get("name") or "").strip(),
        "date": str(data["date"]),
        "weekday": str(data["weekday"]),
        "count": data["count"],
        "url": data["url"],
        "summary": build_summary(data, config),
    }
    custom = config.get("messages") or {}
    out = {}
    for ch, default_tpl in DEFAULT_MESSAGES.items():
        tpl = str(custom.get(ch) or default_tpl)
        try:
            out[ch] = tpl.format(**fields)
        except Exception as e:
            raise ValueError(f"config.messages.{ch} 模板占位符错误: {e}（可用: brand date weekday count url summary）")
    return out


def log_run(run_log, date, mode, status, detail):
    line = f"{datetime.now().strftime('%Y-%m-%d %H:%M:%S')} | {mode} | date={date} | {status} | {detail}"
    try:
        run_log.parent.mkdir(parents=True, exist_ok=True)
        with run_log.open("a", encoding="utf-8") as f:
            f.write(line + "\n")
    except Exception:
        pass
    p(line)


def find_real_wechat_hwnd():
    """返回真正的微信桌面客户端窗口句柄（优先类名含 Qt/WeChat）；找不到返回 None。"""
    if sys.platform != "win32":
        return None
    try:
        import ctypes
        from ctypes import wintypes

        u = ctypes.windll.user32
        EnumProc = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
        found = []

        def cb(hwnd, _):
            if u.IsWindowVisible(hwnd):
                n = u.GetWindowTextLengthW(hwnd)
                if n:
                    buf = ctypes.create_unicode_buffer(n + 1)
                    u.GetWindowTextW(hwnd, buf, n + 1)
                    if buf.value == "微信":
                        cbuf = ctypes.create_unicode_buffer(256)
                        u.GetClassNameW(hwnd, cbuf, 256)
                        cls = cbuf.value
                        if "Qt" in cls or "WeChat" in cls:
                            found.append((hwnd, cls))
            return True

        u.EnumWindows(EnumProc(cb), 0)
        if found:
            return found[0][0]
    except Exception:
        pass
    return None


def child_env(home):
    env = os.environ.copy()
    env["PYTHONIOENCODING"] = "utf-8"
    env["PYTHONUTF8"] = "1"
    env["BRIEF_HOME"] = str(home)
    return env


def run_child(home, script, args, timeout=150):
    try:
        proc = subprocess.run(
            [sys.executable, str(SCRIPTS / script)] + args,
            cwd=str(home), env=child_env(home), capture_output=True, timeout=timeout,
        )
        out = (proc.stdout or b"").decode("utf-8", "replace")
        err = (proc.stderr or b"").decode("utf-8", "replace")
        return proc.returncode, out.strip(), err.strip()
    except subprocess.TimeoutExpired:
        return 124, "", "发送脚本超时"
    except Exception as e:
        return 125, "", f"启动发送脚本失败: {e}"


def ensure_wechat_deps():
    """Windows 下个人微信模块依赖 pywin32 / Pillow；当前解释器缺失时尝试切换 WorkBuddy 默认环境。"""
    if sys.platform != "win32":
        return
    try:
        import win32clipboard  # noqa: F401
        import win32con  # noqa: F401
        import PIL  # noqa: F401
        return
    except ImportError as e:
        missing = str(e)
    exe_name = "pythonw.exe" if "pythonw" in Path(sys.executable).name.lower() else "python.exe"
    candidates = []
    wb = Path.home() / ".workbuddy" / "binaries" / "python" / "envs" / "default" / "Scripts" / exe_name
    candidates.append(wb)
    if not wb.is_file():
        candidates.append(wb.with_name("python.exe"))
    for alt in candidates:
        if alt.is_file() and Path(sys.executable).resolve() != alt.resolve():
            try:
                os.execv(str(alt), [str(alt), str(Path(__file__).resolve())] + sys.argv[1:])
            except Exception:
                pass
    p(f"[提示] 缺少个人微信模块依赖({missing})，可执行: pip install -r requirements-wechat.txt")


def channel_enabled(cfg, name):
    cfg = cfg or {}
    if "enabled" in cfg:
        return bool(cfg.get("enabled"))
    if name == "wecom":
        return bool(str(cfg.get("webhook_url") or "").strip())
    if name == "feishu":
        return bool(str(cfg.get("webhook_url") or "").strip())
    if name == "wechat":
        return bool(str(cfg.get("target_group") or "").strip())
    return False


def main(argv=None):
    ap = argparse.ArgumentParser(description="每日行业简报 - 定时发送入口")
    ap.add_argument("--dry-run", action="store_true", help="只检查与打印，不发送")
    ap.add_argument("--home", help="工作区目录（默认 BRIEF_HOME 或当前目录）")
    args = ap.parse_args(argv)

    home = home_dir(args.home)
    digest = home / "digest"
    run_log = digest / "_daily_send.log"
    mode = "DRY-RUN" if args.dry_run else "LIVE"
    now = datetime.now()
    today = now.strftime("%Y-%m-%d")
    os.environ["BRIEF_HOME"] = str(home)

    try:
        config = load_json(home / "config.json", "配置文件（请先复制 config.example.json 为 config.json 并填写）")
    except ValueError as e:
        log_run(run_log, "-", mode, "ERROR", str(e))
        return 2

    try:
        brand_path = home / "brand.json" if (home / "brand.json").is_file() else DEFAULT_BRAND_FILE
        brand = load_json(brand_path, "品牌配置")
    except ValueError as e:
        log_run(run_log, "-", mode, "ERROR", str(e))
        return 2

    data, err = load_latest(digest)
    if err:
        log_run(run_log, "-", mode, "ERROR", err)
        return 2
    date = str(data["date"])
    if date != today:
        log_run(run_log, date, mode, "SKIP_STALE",
                f"latest.json 日期为 {date}，不是今天 {today}，拒绝发送旧简报（生成任务可能尚未完成）")
        return 3

    try:
        messages = build_messages(data, config, brand)
    except ValueError as e:
        log_run(run_log, date, mode, "ERROR", str(e))
        return 2

    delivery = config.get("delivery") or {}
    wcfg = delivery.get("wecom") or {}
    fcfg = delivery.get("feishu") or {}
    xcfg = delivery.get("wechat") or {}
    enabled = {k: channel_enabled(delivery.get(k), k) for k in ("wecom", "feishu", "wechat")}

    from send_log import sent_today  # 同目录模块

    done = {k: sent_today(today, k) for k in ("wecom", "feishu", "wechat")}
    p(f"[{mode}] {today} {data.get('weekday', '')} | {data['count']} 条 | {data['url']}")
    p("[状态] 启用: " + ", ".join(k for k, v in enabled.items() if v)
      + " | 今日已发: " + ", ".join(k for k, v in done.items() if v))

    if args.dry_run:
        for ch in ("wecom", "feishu", "wechat"):
            if enabled[ch]:
                p(f"----- {ch} 文案 -----")
                p(messages[ch])
        hwnd = find_real_wechat_hwnd() if enabled["wechat"] else None
        if enabled["wechat"]:
            p(f"[检查] 微信桌面窗口 hwnd={hwnd}（None 表示当前未找到可见的 Qt 微信窗口）")
        log_run(run_log, date, mode, "OK", f"预览完成；已发状态 " + " ".join(f"{k}={done[k]}" for k in enabled if enabled[k]))
        return 0

    details = []
    ok_all = True

    # 1) 企业微信群（官方 Webhook，不依赖微信窗口）
    if not enabled["wecom"]:
        details.append("wecom=off")
    elif done["wecom"]:
        p("[跳过] 企业微信群今天已发送")
        details.append("wecom=already")
    else:
        msg_file = digest / "_msg_wecom.txt"
        msg_file.write_text(messages["wecom"], encoding="utf-8")
        rc, out, err = run_child(home, "send_wecom.py", ["--text-file", str(msg_file), "--config", str(home / "config.json")])
        p("[企业微信]", out or err)
        if rc == 0:
            details.append("wecom=ok")
        else:
            ok_all = False
            details.append(f"wecom=fail(rc={rc}:{(err or out)[-160:]})")

    # 2) 飞书群（官方 Webhook）
    if not enabled["feishu"]:
        details.append("feishu=off")
    elif done["feishu"]:
        p("[跳过] 飞书群今天已发送")
        details.append("feishu=already")
    else:
        msg_file = digest / "_msg_feishu.txt"
        msg_file.write_text(messages["feishu"], encoding="utf-8")
        rc, out, err = run_child(home, "send_feishu.py", ["--text-file", str(msg_file), "--config", str(home / "config.json")])
        p("[飞书]", out or err)
        if rc == 0:
            details.append("feishu=ok")
        else:
            ok_all = False
            details.append(f"feishu=fail(rc={rc}:{(err or out)[-160:]})")

    # 3) 个人微信群（可选：Windows 桌面微信 UI 自动化）
    if not enabled["wechat"]:
        details.append("wechat=off")
    elif sys.platform != "win32":
        details.append("wechat=skip(仅Windows支持)")
    elif done["wechat"]:
        p("[跳过] 个人微信群今天已发送")
        details.append("wechat=already")
    else:
        ensure_wechat_deps()
        hwnd = find_real_wechat_hwnd()
        if not hwnd:
            ok_all = False
            details.append("wechat=fail(未找到已登录的可见微信窗口，稍后重试)")
        else:
            msg_file = digest / "_msg_wechat.txt"
            msg_file.write_text(messages["wechat"], encoding="utf-8")
            target = str(xcfg.get("target_group") or "").strip()
            rc, out, err = run_child(home, "send_wechat.py",
                                     ["--target", target, "--hwnd", str(hwnd), "--text-file", str(msg_file)])
            p("[个人微信]", out or err)
            if rc == 0:
                details.append(f"wechat=ok(hwnd={hwnd})")
                try:
                    time.sleep(1.0)
                    from PIL import ImageGrab
                    ImageGrab.grab(all_screens=True).save(digest / "_auto_verify_wechat_latest.png")
                except Exception as e:
                    p("[提示] 截图留档失败:", e)
            else:
                ok_all = False
                details.append(f"wechat=fail(rc={rc}:{(err or out)[-160:]})")

    log_run(run_log, date, mode, "OK" if ok_all else "PARTIAL_FAIL", "；".join(details))
    return 0 if ok_all else 1


if __name__ == "__main__":
    sys.exit(main())
