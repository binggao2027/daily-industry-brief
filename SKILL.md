---
name: daily-industry-brief-langche
display_name: 每日行业简报 · LANGCHE
display_name_en: Daily Industry Brief - LANGCHE
description: 每日行业简报（开源白标，MIT）：自动检索当天行业资讯，生成带「阅读原文」按钮的品牌化 H5 简报页，发布为固定链接，并每天定时推送到企业微信群、飞书群、个人微信群。当用户提到每日简报、行业简报、行业早报、每日资讯、新闻简报、行业动态汇总、资讯推送、给群里发简报、每日播报、白标简报页，或想搭建 / 换品牌 / 换行业 / 改推送时间 / 接入企业微信、飞书、个人微信群时使用本技能。
description_zh: 自动检索行业资讯，生成带「阅读原文」按钮的品牌化 H5 简报页并定时推送到企业微信、飞书或个人微信群；适用于每日简报、行业资讯汇总、白标简报页等需求。
description_en: Collects daily industry news, renders a branded H5 brief with clickable source links, publishes a fixed URL, and schedules delivery to WeCom, Feishu, or personal WeChat groups.
version: 0.1.0
author: LANGCHE
agent_created: true
---

# 每日行业简报 · daily-industry-brief

一句话：**每天定时把行业资讯整理成一张好看的手机简报页（每条都有可点击的「阅读原文」）→ 固定链接 → 到点推到企业微信 / 飞书 / 个人微信群。**

- 开源协议 MIT（版权署名 LANGCHE），**白标**：换 `brand.json` 即换成任意公司的名称、logo、配色。
- 模型只负责「检索资讯 + 写 items.json + 调发布连接器」；推送由本机计划任务直接跑脚本，**不经过模型**，不受配额限流影响。

## 目录约定（先看懂再动手）

- `<skill>`：本文件所在目录（只读，不放运行数据）。
- `<HOME>`：工作区 = 用户当前项目目录（放 `config.json`、`brand.json`、`digest/`）。所有脚本默认把当前目录当工作区；**执行命令前先进入工作区**，或给脚本传 `--home <绝对路径>` / 设环境变量 `BRIEF_HOME`。

| 路径（`<HOME>` 下） | 说明 |
|---|---|
| `config.json` | 行业、栏目、关键词、时间、渠道、Webhook（含密钥，**不提交、不外传**） |
| `brand.json` | 品牌名称 / 英文名 / 标语 / 配色 / logo / 页脚（可选，缺省用内置默认品牌） |
| `digest/items/<date>.json` | 当天采集结果（由你生成） |
| `digest/pages/<date>.html` | 当天 H5 页面（`build_digest.py` 生成） |
| `digest/archive/<date>.md` | 当天 Markdown 归档 |
| `digest/latest.json` | 交接文件：**发送端只认它**，`date` 必须是当天 |
| `digest/_send_log.jsonl` / `_daily_send.log` | 发送判重日志 / 发送运行日志 |

## 场景 A · 首次接入（用户刚安装，或说“帮我配一个每日简报”）

目标：最少的追问，把可运行的一套配好并试跑一期。过程中用简短中文同步进度。

1. **补齐配置文件**：`<HOME>` 下没有 `config.json` → 复制 `<skill>/config.example.json`；没有 `brand.json` → 复制 `<skill>/assets/default-brand.json`（如果用户要换自己的 logo，把图片放到 `<HOME>/assets/`，在 `brand.json` 的 `logo` 写相对路径）。
2. **问清需求**（能从上下文推断的直接填，不必逐条等回答；一次可以问 2~3 个关键问题）：
   - 行业与主题（改 `industry`、`industry_label`、`search_keywords`）；
   - 栏目板块（改 `categories`，默认政策与监管 / 科研与临床 / 产业与资本 / 企业动态 / 产品与市场，可增删或换成本行业栏目）；
   - 品牌：中文名、英文名、标语、主色（写 `brand.json`）；
   - 渠道：填哪些就开哪些 —— 企业微信 Webhook（`delivery.wecom`）、飞书 Webhook（`delivery.feishu`）、个人微信群名（`delivery.wechat.target_group`，仅 Windows 可选）；填好后把对应 `enabled` 设为 `true`，没填的保持 `false`；
   - 时间：`schedule.generate`（默认 `07:30` 只生成发布）与 `schedule.send`（默认 `08:30` 发送）。用户坚持两个时间不同或相同都照填。
3. **开通步骤引导**（把链接/路径说清，细节见 `references/setup-guide.md`）：
   - 企业微信：目标群 → 右上角 `···` → **消息推送**（旧版叫「群机器人」）→ 添加 → 复制 Webhook 地址；
   - 飞书：群设置 → 群机器人 → 添加机器人 → 自定义机器人 → 复制 Webhook；开了签名校验要同时给 `secret`；
   - 个人微信（可选）：需要 Windows + 已登录电脑版微信 + `pip install -r <skill>/requirements-wechat.txt`，群名要与聊天列表里的名称完全一致，并提醒有界面自动化/风控风险；
   - 活页：需要 WorkBuddy 已连接 `24haowan-space` 连接器（用来建固定链接页面）。
4. **试跑首期**：按「场景 B」生成今天一期并发布，拿到固定链接。
5. **装定时**：
   - 生成：用 `automation_update`（mode=create，scheduleType=recurring，`rrule` 用 `FREQ=DAILY;BYHOUR=H;BYMINUTE=M` 对应 `schedule.generate`，状态 ACTIVE）建一个 WorkBuddy 自动化，提示词：
     > 执行技能 daily-industry-brief-langche 的场景 B：按当前工作区的 config.json 生成今天的行业简报并发布到固定链接，完成后**不要发送**。
     把任务 id 记入 `config.json` 的可选字段 `automation.generate_task_id`。
   - 发送（零模型）：Windows 运行
     `powershell -ExecutionPolicy Bypass -File "<skill>\scripts\setup_schedule.ps1" -HomeDir "<HOME 绝对路径>"`
     （脚本自动读取 `schedule.send`，每天该时刻触发并在 45 分钟内每 5 分钟重试）；macOS / Linux 给用户 crontab 行（见 `references/setup-guide.md`）。
6. **验收**：`python <skill>/scripts/daily_send.py --dry-run` 打印各渠道文案且不报错；等用户说可以后（或已到发送时间）正式运行一次 `python <skill>/scripts/daily_send.py` 并回报结果。收尾时告诉用户：今天的固定链接、启用了哪些渠道、生成/发送时间，以及 `config.json`、`brand.json` 含密钥不要公开。

## 场景 B · 每日生成并发布（默认 07:30；只生成，不要发送）

1. **确认日期**：用命令取当天日期与星期；确认 `<HOME>/config.json` 存在可读。若今天 `digest/latest.json` 的 `date` 已是今天 → 说明今天已生成发布过，**不要重复发布**，直接如实告知并结束（除非用户明确要求重做）。
2. **采集**：先完整阅读 `references/collection-rules.md`，按其中的口径（时间窗、栏目、条数、一手来源、摘要写法、禁止编造）执行多次 WebSearch / WebFetch 核验，把结果写成 `<HOME>/digest/items/<YYYY-MM-DD>.json`。结构对照 `examples/items.example.json`，写完用 `python -m json.tool digest/items/<date>.json` 自查。
3. **渲染页面**（在 `<HOME>` 下执行）：
   ```bash
   python <skill>/scripts/build_digest.py --items digest/items/<date>.json --md digest/archive/<date>.md
   ```
   - 输出 `digest/pages/<date>.html`；品牌取自 `<HOME>/brand.json`（没有则用内置默认品牌），推送时间取自 `config.schedule.send`。
   - 可选自检：`python <skill>/scripts/render_preview.py digest/pages/<date>.html digest/_preview_<date>.png --width 500 --height 6200` 后查看图片首屏与页脚是否正常（需要本机有 Edge/Chrome）。
4. **发布到固定链接**（活页连接器 `24haowan-space`）：
   - 先看 `config.delivery.livepage.page_id`：
     - **为空（首次）**：`publish(action="file", filename="index.html", content=<整页 HTML 文本>, title="<品牌名> · 每日行业简报", tag="<date>", quiet=true)`。记下返回的 `page_id`、`url`、`version_id`，把 `page_id`、`url` 写回 `config.delivery.livepage`。
     - **已有页面（次日更新）**：只做**整块替换**，不重发整页：
       1. `get_page(action="read", version_id=<上一版 version_id>)`（或用 `get_page(action="status")` 取最新版本），拿到线上 HTML；
       2. 取出其中 `<!-- BRIEF-ROOT:START -->` 到 `<!-- BRIEF-ROOT:END -->` 的完整片段（含这两行注释）作为 `old_text`；再从新生成的 `digest/pages/<date>.html` 里取出同名标记之间的完整片段作为 `new_text`（**逐字复制，不手改空格/换行**）；
       3. `publish(action="edit", page_id=<page_id>, base_version=<上一版 version_id>, edits=[{"old_text": ..., "new_text": ...}], tag="<date>", quiet=true)`。
       4. 若返回“old_text 不唯一/未找到”或 edit 不可用：改为整页重发 `publish(action="file", page_id=<page_id>, filename="index.html", content=<整页 HTML 文本>, tag="<date>", quiet=true)`。**品牌配置（brand.json）有任何改动时也必须整页重发**，因为配色/logo 在 `BRIEF-ROOT` 之外。
   - 发布后用 `get_page(action="status", version_id=<新 version_id>)` 轮询：`moderating` 就等 2~3 秒再查（最多约 60 秒），**确认 `published`** 才继续；被拒/失败则**不要**更新 `latest.json`，把原因如实报告给用户。
5. **写交接文件** `<HOME>/digest/latest.json`（发布确认后覆盖写入，UTF-8）：
   ```json
   {"date":"YYYY-MM-DD","weekday":"周五","count":14,"categories":["政策与监管","科研与临床"],
    "title":"","url":"https://...","page_id":"...","version":"...","generated_at":"YYYY-MM-DD HH:MM"}
   ```
   - `url` 用最终对外链接（活页返回的 url；若换了自有托管则用自有链接）；`categories` 按页面板块顺序；`version` 写刚 `published` 的 version_id。
   - 顺手读回线上页面确认包含今天日期与头条标题（`get_page(action="read", version_id=...)` 或在浏览器打开）。
6. **结束**：只汇报「链接、条数、板块分布、2~3 条头条」。**不要调用** `daily_send.py` / `send_wecom.py` / `send_feishu.py` / `send_wechat.py`。除非用户明确说“现在就发”，此时才按场景 C 手动发一次。

## 场景 C · 发送（默认 08:30，由本机计划任务自动执行）

- 自动：计划任务在 `schedule.send` 运行 `python <skill>/scripts/daily_send.py`（08:30 起每 5 分钟重试，最多 45 分钟；已发渠道跳过）。你通常不需要做什么；用户问“为什么没发”时看日志排查。
- 手动：`python <skill>/scripts/daily_send.py`（加 `--dry-run` 只打印不发）。
- **三条铁律**：
  1. 只发 `digest/latest.json` 且 `date == 今天`；否则脚本输出 `SKIP_STALE`（退出码 3），此时补跑生成，不要硬发旧简报。
  2. 同一天同一渠道成功发过就不再发（`digest/_send_log.jsonl` 判重）。
  3. 若用户或助手已手动在群里发过，必须补记，否则到点会重复发：
     `python <skill>/scripts/send_log.py --record <wecom|feishu|wechat> "<群名>" "手动发送"`
- 个人微信群（可选、仅 Windows）：`daily_send.py` 自动找可见的 Qt 微信窗口 → 调 `send_wechat.py`（Ctrl+F 搜群名 → 回车 → 粘贴 → 回车），成功后截图 `<HOME>/digest/_auto_verify_wechat_latest.png`；找不到窗口记 `wechat=fail(...)`，5 分钟后重试。首次启用前先 `python <skill>/scripts/send_wechat.py --find-window` 和 `--target "<群名>" --text "测试"` 实测一次。

## 修改需求怎么改

| 用户说 | 改哪里 | 还要做什么 |
|---|---|---|
| 换公司名 / 标语 / logo / 配色 | `<HOME>/brand.json` | 重新生成，并**整页重新发布**（`publish(action=file)`） |
| 换行业 / 栏目 / 关键词 / 条数 | `config.json` 的 `industry`、`industry_label`、`categories`、`search_keywords`、`digest_size` | 下一期生成自动生效 |
| 改生成时间 | `config.json → schedule.generate` | 用 `automation_update` 把生成任务的 `rrule` 改到同一时间 |
| 改发送时间 | `config.json → schedule.send` | Windows 重跑 `setup_schedule.ps1`；mac/Linux 改 crontab |
| 开关渠道 / 换 Webhook | `config.json → delivery.*` | 改 `enabled`；Webhook 属密钥，**不要**回显到对话、README、日志或提交仓库；疑似泄露提醒用户去群里重置 |
| 改推送文案 | `config.json → messages`（可选） | 占位符 `{brand} {date} {weekday} {count} {url} {summary}` |

更多：渠道开通细节、计划任务命令、迁移电脑、常见报错（活页未过审、edit 失败、企微 93000、飞书 19021/19024、微信窗口找不到、429 限流）→ `references/setup-guide.md`。

## 原则

- 缺 `config.json` 就先走场景 A，不要凭空猜行业或 Webhook。
- 不编造资讯、链接、数据、来源；宁少勿假。
- 不把 `config.json`、`brand.json`、`digest/`、截图提交进技能目录或公开仓库。
- 用户没让发就不发；发之前先确认日期与判重状态。
- 汇报用简洁中文，不向用户暴露内部工具名与冗长日志。
