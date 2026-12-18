# 接入与运维指南

## 0. 环境要求

- Python 3.8+（推荐 3.10+）。构建页面、企业微信 / 飞书发送**零第三方依赖**。
- 个人微信群（可选）：仅 Windows 10/11 + 已登录的电脑版微信，另需 `pip install -r requirements-wechat.txt`。
- 页面预览截图（可选）：本机装有 Edge 或 Chrome。

## 1. 工作区与配置

技能目录只读，运行数据放在**工作区**（用户的项目目录）：

```
<工作区>/
├── config.json              # 从 <skill>/config.example.json 复制后修改（含密钥，勿提交）
├── brand.json               # 从 <skill>/assets/default-brand.json 复制后修改（白标品牌）
├── assets/logo.png          # 可选：自定义 logo（建议透明底 PNG ≥ 240px 或 SVG）
└── digest/                  # 脚本自动创建：items/ pages/ archive/ latest.json _send_log.jsonl ...
```

所有脚本默认把**当前目录**当工作区（也可用环境变量 `BRIEF_HOME` 或 `--home` 指定）。

### config.json 关键字段

| 字段 | 说明 |
|---|---|
| `industry` / `industry_label` | 行业范围描述 / 用于文案的短名称（如"微生态大健康"） |
| `categories` | 板块顺序、中英文名、目标条数。可增删改，但 `name` 要与品牌口吻一致 |
| `digest_size` / `time_window_days` | 总条数目标 / 收录时间窗（天） |
| `search_keywords` | 采集用中文词组、英文词组、优先来源 |
| `schedule.generate` / `schedule.send` | 生成时间（默认 `07:30`）/ 发送时间（默认 `08:30`），24 小时制 `HH:MM` |
| `delivery.livepage` | `enabled`、`page_id`、`url`（首次发布后回填） |
| `delivery.wecom` | `enabled`、`name`、`webhook_url`、`max_content_bytes` |
| `delivery.feishu` | `enabled`、`name`、`webhook_url`、`secret`（开了签名校验才需要） |
| `delivery.wechat` | `enabled`、`target_group`（群名，需与微信里完全一致） |
| `messages`（可选） | 覆盖各渠道推送文案模板，占位符：`{brand} {date} {weekday} {count} {url} {summary}` |

### brand.json 关键字段（白标）

| 字段 | 说明 |
|---|---|
| `name` / `en` | 品牌中文名 / 英文名（显示在页头、标题、推送文案里） |
| `tagline` | 页头标语（一句，≤ 20 字） |
| `logo` | 留空用内置标识；或填工作区相对路径（如 `assets/logo.png`）/ https 链接。建议透明底 PNG，高度 ≥ 120px |
| `colors.primary / deep / accent` | 主色 / 深色（页头渐变起点，用主色的深色版）/ 点缀色 |
| `colors.ink / muted / bg / line` | 正文色 / 次要文字色 / 页面底色 / 分割线色（均为 `#RRGGBB`） |
| `footer_note` / `copyright` | 页脚免责声明 / 版权行（留空自动生成 `© <年> <品牌名>`） |

> 改 `brand.json` 的配色、logo、名称后，要**整页重新发布**（`publish(action=file)`），局部 edit 不会更新页面外壳。

## 2. 渠道开通

### 2.1 企业微信群（官方 Webhook，推荐）

1. 企业微信电脑端打开目标内部群 → 右上角 `···` → **消息推送**（v4.1.41 起「群机器人」更名为「消息推送」）→ 添加 → 新建 → 复制 Webhook 地址。
2. 填到 `config.json` → `delivery.wecom.webhook_url`，并把 `delivery.wecom.enabled` 改为 `true`。
3. 测试（不会发正式内容）：
   ```bash
   python <skill>/scripts/send_wecom.py --text "【测试】简报推送连通性测试"
   ```
   看到 `[成功] 第 1/1 条已发送` 即可。成功后当天该渠道会被记为已发送，如只是测试请删掉 `digest/_send_log.jsonl` 里对应记录或换一天正式启用。

### 2.2 飞书群（官方 Webhook）

1. 飞书群 → 设置 → 群机器人 → 添加机器人 → **自定义机器人** → 复制 Webhook 地址。
2. 安全设置建议选「签名校验」，把密钥填到 `delivery.feishu.secret`；若用「自定义关键词」，请保证推送文案包含你设的关键词（默认模板含品牌名）。
3. 填 `delivery.feishu.webhook_url`，`enabled` 改 `true`，测试：
   ```bash
   python <skill>/scripts/send_feishu.py --text "【测试】简报推送连通性测试"
   ```
4. 返回 `[成功] 第 1/1 条已发送` 即可；常见错误 `19021` = 签名不对，`19024` = 触发关键词/IP 白名单。

### 2.3 个人微信群（可选，仅 Windows）

> 这是对微信桌面端的界面自动化（搜索群名 → 粘贴 → 回车），不注入、不读数据，但依赖客户端界面，可能受微信版本更新影响，也有账号风控风险。请自行评估是否启用；能用企业微信 / 飞书官方机器人时优先用官方通道。

1. Windows 上登录电脑版微信，并保持一个可见的微信窗口（登录后别最小化到托盘）。
2. `pip install -r <skill>/requirements-wechat.txt`（Pillow + pywin32）。
3. 确认能识别窗口：`python <skill>/scripts/send_wechat.py --find-window`（应看到类名含 `Qt` 的窗口）。
4. 手动测试一次：`python <skill>/scripts/send_wechat.py --target "你的群名" --text "【测试】简报推送测试"`；截图确认目标群收到。
5. `config.json` → `delivery.wechat.target_group` 填群名，`enabled` 改 `true`。

### 2.4 固定链接页面（活页连接器 24haowan-space）

- 在 WorkBuddy 的「连接器」里连接 **活页（24haowan-space）**。
- 首次生成时发布一个公开页面：`publish(action=file, ...)`，把返回的 `page_id`／`url` 写进 `config.json → delivery.livepage`。之后每天只需更新同一页面，链接不变。
- 没有活页的替代方案：自行把 `digest/pages/<date>.html` 传到任意静态托管（对象存储/自己的网站），把外链写进 `digest/latest.json` 的 `url` 即可，发送端只认 `url`。

## 3. 定时设置（生成与发送解耦）

### 3.1 每天生成（默认 07:30）

- 由 WorkBuddy **自动化**触发：创建每天 `schedule.generate` 的定时任务，提示词只需一句：
  > 执行技能 daily-industry-brief 的场景 B（每日生成并发布），按当前工作区的 config.json 生成今天的简报并发布，完成后不发送。
- 修改生成时间：改 `config.json → schedule.generate`，再同步修改该自动化的运行时间（`automation_update` 更新 `rrule` 或界面里改）。
- 生成依赖模型配额；如果遇到 `429` 限流，等配额重置后手动让助手"补跑今天简报"，或换模型。

### 3.2 每天发送（默认 08:30，不经过模型）

**Windows（推荐）** —— 在装有工作区的电脑上执行一次：

```powershell
powershell -ExecutionPolicy Bypass -File <skill>\scripts\setup_schedule.ps1 -HomeDir <工作区绝对路径>
# 可选：-PythonExe C:\Python312\pythonw.exe    -TaskName 自定义任务名
# 卸载：加 -Unregister
```

- 脚本读取 `config.json → schedule.send`，注册每天该时刻运行的 Windows 计划任务，并在其后 **45 分钟内每 5 分钟重试一次**（没发成功的渠道会补，已发的自动跳过）。
- 测试：`Start-ScheduledTask -TaskName "DailyIndustryBrief-Send"`，然后看 `digest/_daily_send.log`。
- 修改发送时间：改 `config.json → schedule.send` 后**重新执行一次**上面的脚本即可。

**macOS / Linux** —— `crontab -e` 加一行（示例 08:30）：

```cron
30 8 * * * cd <工作区> && /usr/bin/python3 <skill>/scripts/daily_send.py >> digest/_cron.log 2>&1
```

- 个人微信群模块仅 Windows 可用；macOS/Linux 上请用企业微信/飞书通道，或把 `delivery.wechat.enabled` 保持 `false`。

## 4. 日常运维速查

| 要做的事 | 命令 / 做法 |
|---|---|
| 看今天各渠道是否已发 | `python <skill>/scripts/send_log.py` |
| 看发送运行日志 | `digest/_daily_send.log` |
| 只看不发的发送预演 | `python <skill>/scripts/daily_send.py --dry-run` |
| 立即正式发送（已发渠道会跳过） | `python <skill>/scripts/daily_send.py` |
| 手动发过后防止自动重发 | `python <skill>/scripts/send_log.py --record wecom 企业微信群 "手动发送"`（渠道可用 `wecom` / `feishu` / `wechat`） |
| 重发某渠道某天 | 删掉 `digest/_send_log.jsonl` 里该日期该渠道那行，再跑 `daily_send.py` |
| 重新生成当天页面 | 重写 `digest/items/<date>.json` → `build_digest.py` → 发布 → 更新 `latest.json` |
| 换电脑 | 复制工作区的 `config.json`、`brand.json`、`assets/`、`digest/latest.json`，重装依赖与计划任务；活页 `page_id` 不变 |
| 升级技能 | 覆盖技能目录即可，工作区数据不受影响 |

## 5. 常见问题

**到点没发 / 群里没消息？** 按顺序看 `digest/_daily_send.log` 最后一行：
- `SKIP_STALE`：`latest.json` 还是昨天（或不存在）→ 当天生成没跑成功。补跑生成，或临时把 `latest.json` 更新后再发。
- `wecom=fail(...)` / `feishu=fail(...)`：看括号里的报错（webhook 失效、网络、签名错误）。企业微信 webhook 重置后旧地址立即失效。
- `wechat=fail(未找到已登录的可见微信窗口)`：电脑微信没开/被最小化/锁屏。
- `already`：今天已发过，正常跳过。

**更新页面后线上没变？** `publish(action=edit)` 返回的版本要等审核 `published` 才生效。用 `get_page(action=status)` 看版本状态，`get_page(action=read)` 读回内容确认日期/标题已更新。edit 报 `old_text` 不唯一或没找到时，改用整页重发：`publish(action=file, page_id=..., filename="index.html", content=<整页 HTML>, tag=<date>, quiet=true)`。

**edit 替换后样式错乱？** 检查 `old_text`/`new_text` 都完整包含 `<!-- BRIEF-ROOT:START -->` 与 `<!-- BRIEF-ROOT:END -->`，且整块逐字一致；不要手工改空格或换行。

**个人微信群发错窗口 / 没反应？** `send_wechat.py --find-window` 看诊断，必须选到类名含 `Qt` 的窗口（脚本默认优先选它）；微信句柄每天会变，脚本每次自动识别，无需配置。首次使用请先用 `--target` + `--text` 手动测试。

**企业微信报 `errcode 93000`？** Webhook 无效，重新复制地址；若密钥曾发到公开场合，立即在群里「消息推送」重置。

**飞书报错？** `19021`：`timestamp/sign` 不匹配（检查 secret 是否填错、电脑时间是否准确）；`19024`：关键词或 IP 白名单不匹配。

**模型报 429 / 生成失败？** 属于模型配额限流，与脚本无关；配额重置后补跑，或给生成自动化换一个模型。发送是本地脚本，不受影响。
