# 每日行业简报 · Daily Industry Brief

[![License: MIT](https://img.shields.io/badge/license-MIT-3D5AFE.svg)](LICENSE)
[![Python](https://img.shields.io/badge/python-3.8%2B-141C4F.svg)](#快速开始)
[![White-label](https://img.shields.io/badge/white--label-ready-FFB020.svg)](#白标换牌)

<img src="assets/banner.svg" alt="每日行业简报 · Daily Industry Brief" width="100%">

> **自动采集行业资讯 → 生成好看的 H5 简报（每条都能点「阅读原文」）→ 固定链接 → 每天准点推送到企业微信 / 飞书 / 个人微信群。**
> 开源 · MIT · 白标：换掉名称、logo、配色，就是你自己公司的品牌简报。

> **在线预览**：<https://binggao2027.github.io/daily-industry-brief/> （完整的一期 H5 简报示例，手机电脑都能直接打开；也可以本地打开 [`docs/demo.html`](docs/demo.html)）。

## 它解决什么问题

每天给群里发资讯，最麻烦的不是“找新闻”，而是三件事：**排版要体面、链接要能点、发送要准点**。

- 图片长图：好看但链接点不了，领导想看原文得自己搜。
- 群里甩一堆链接：像广告，没人看。
- 靠某个 AI 定时任务去发：模型一限流（429）当天就断更，或者被调度延迟十几分钟。

这个项目把链路拆成两段：

1. **生成**（默认每天 07:30）：AI 检索、筛选、写摘要 → 脚本渲染成品牌化 H5 → 发布为固定链接。
2. **发送**（默认每天 08:30）：**纯本地 Python 脚本**（标准库，不调模型、不耗积分）由系统计划任务触发，把固定链接推到各个群；已发自动跳过，失败 5 分钟后重试。

## 特性

- **固定链接 H5**：每天更新同一链接，历史可回看；手机打开即读，每条卡片都有品牌色「阅读原文」按钮直达来源。
- **真白标**：`brand.json` 一处改完 —— 公司名、英文名、标语、主色 / 深色 / 点缀色、logo、页脚声明。
- **五板块结构可自定义**：默认「政策与监管 / 科研与临床 / 产业与资本 / 企业动态 / 产品与市场」，栏目名、顺序、目标条数都能改。
- **三个发送渠道**：
  - 企业微信群「消息推送」机器人（官方 Webhook）
  - 飞书群自定义机器人（官方 Webhook，支持签名校验）
  - 个人微信群（可选，Windows 桌面端；默认关闭）
- **不重复、不误发**：`latest.json` 日期过期拒发；`_send_log.jsonl` 按天判重；失败自动重试并记录日志。
- **零第三方依赖运行**：构建页面、企业微信 / 飞书发送只用 Python 标准库。

## 快速开始

需要 Python 3.8+。先克隆并准备配置：

```bash
git clone https://github.com/binggao2027/daily-industry-brief.git
cd daily-industry-brief
cp config.example.json config.json      # 填行业、栏目、渠道、时间（含密钥，勿提交）
cp assets/default-brand.json brand.json # 填你自己公司的品牌（白标）
```

本地预览效果（用示例数据，`examples/items.example.json` 是一期真实样例）：

```bash
python scripts/build_digest.py --items examples/items.example.json --out docs/my-preview.html
python scripts/render_preview.py docs/my-preview.html docs/my-preview.png --width 500 --height 6200
```

也可以直接打开 [`docs/demo.html`](docs/demo.html) 看静态成品。

在 **WorkBuddy** 里使用：把仓库放到个人技能目录 `~/.workbuddy/skills/daily-industry-brief/`，新开对话说「用 daily-industry-brief 帮我配置每日行业简报」，按 `SKILL.md` 的首次接入向导完成品牌、渠道、定时即可。

## 白标换牌

只改 `brand.json`（参考 [`brand.example.json`](brand.example.json)）：

```json
{
  "name": "星河产业观察",
  "en": "XINGHE INSIGHT",
  "tagline": "每天 3 分钟，看懂产业新变量",
  "logo": "assets/logo.png",
  "colors": {
    "primary": "#0E9F6E",
    "deep": "#063B2A",
    "accent": "#FFB020",
    "ink": "#0F172A",
    "muted": "#5B6478",
    "bg": "#F2F4FA",
    "line": "#E6E9F2"
  },
  "footer_note": "本简报内容摘编自公开报道，版权归原作者及原媒体所有。",
  "copyright": ""
}
```

- `logo` 留空就用内置的简报标识；填相对路径（PNG / SVG，建议透明底）或 https 链接即可替换成自家 logo。
- `deep` 用作页头渐变起点，选 `primary` 的深色版本效果最好。
- 换完品牌后，已经发布过的页面需要**整页重新发布**一次（配色 / logo 在页面外壳里）。

## 每天自动跑

| 环节 | 默认时间 | 由谁触发 | 说明 |
|---|---|---|---|
| 生成并发布 | 07:30 | WorkBuddy 自动化任务 | 检索资讯、生成页面、更新活页固定链接、写 `digest/latest.json` |
| 发送到群 | 08:30 | 系统计划任务（Windows） / cron | 只运行 `scripts/daily_send.py`，不经过模型 |

**Windows 注册发送任务**（在工作区执行一次，时间自动读 `config.json → schedule.send`）：

```powershell
powershell -ExecutionPolicy Bypass -File scripts\setup_schedule.ps1 -HomeDir <工作区绝对路径>
```

它会在每天 08:30 触发并在 45 分钟内每 5 分钟重试一次（已发渠道自动跳过）。
**macOS / Linux** 用 cron：

```cron
30 8 * * * cd <工作区> && /usr/bin/python3 <技能目录>/scripts/daily_send.py >> digest/_cron.log 2>&1
```

改时间只需改 `config.json → schedule.generate / schedule.send`，再同步生成自动化的时间并重跑 `setup_schedule.ps1`（或更新 crontab）。详见 [`references/setup-guide.md`](references/setup-guide.md)。

## 渠道接入

| 渠道 | 需要什么 | 说明 |
|---|---|---|
| 企业微信群 | 群 → 右上角 `···` → **消息推送**（旧称群机器人）→ 添加 → 复制 Webhook | 官方 Webhook，跨平台、最稳；填 `delivery.wecom` |
| 飞书群 | 群设置 → 群机器人 → 自定义机器人 → 复制 Webhook（可选签名密钥） | 官方 Webhook；填 `delivery.feishu`，`secret` 按需 |
| 个人微信群 | Windows 10/11 + 已登录电脑版微信 + `pip install -r requirements-wechat.txt` | 可选模块，默认关闭；依赖桌面端界面自动化，有版本与风控风险，请自行评估 |
| 固定链接页面 | WorkBuddy 连接器「活页」`24haowan-space` | 也可自行托管 `digest/pages/<date>.html`，把外链写进 `latest.json` |

各渠道的详细开通步骤、测试命令与报错对照见 [`references/setup-guide.md`](references/setup-guide.md)。

## 目录结构

```
daily-industry-brief/
├── SKILL.md                    # WorkBuddy 技能说明：首次接入 / 每日生成 / 发送 全流程
├── README.md
├── LICENSE                     # MIT
├── config.example.json         # 复制为 config.json 后填写（密钥不入库）
├── brand.example.json          # 白标品牌示例
├── requirements-wechat.txt     # 仅个人微信模块需要（Pillow + pywin32）
├── assets/
│   ├── template.html           # H5 模板（{{占位符}}，颜色/文案由构建脚本注入）
│   ├── default-brand.json      # 默认品牌
│   ├── brand-mark.svg          # 默认标识
│   └── banner.svg              # 宣传横幅源文件
├── scripts/
│   ├── build_digest.py         # items.json → H5 页面 + Markdown 归档（零依赖）
│   ├── render_preview.py       # 无头 Edge/Chrome 截图自检（可选）
│   ├── daily_send.py           # 发送入口：日期校验 → 渠道判重 → 分发（零依赖）
│   ├── send_wecom.py           # 企业微信 Webhook
│   ├── send_feishu.py          # 飞书 Webhook（支持签名）
│   ├── send_wechat.py          # 个人微信（可选，Windows）
│   ├── send_log.py             # 发送日志查询 / 手动补记
│   └── setup_schedule.ps1      # 注册 Windows 发送计划任务
├── references/
│   ├── collection-rules.md     # 采集口径：时间窗、检索、选稿、摘要写法、JSON schema
│   └── setup-guide.md          # 渠道开通、定时、迁移、常见问题
├── examples/
│   ├── items.example.json      # 一期完整示例数据
│   └── items.example.md        # 对应的 Markdown 归档示例
└── docs/                       # index.html（跳转页）+ demo.html 演示页（完整一期 H5 示例）
```

工作区（运行后生成，已在 `.gitignore` 中）：`config.json`、`brand.json`、`digest/`（items / pages / archive / latest.json / 发送日志）。

## `items.json` 速览

```json
{
  "date": "2026-12-18",
  "weekday": "周五",
  "title": "",
  "sections": [
    {
      "name": "政策与监管",
      "en": "POLICY",
      "items": [
        {
          "date": "12-18",
          "source": "兰州日报",
          "title": "不超过 34 字的标题，把核心信息 / 数字放前面",
          "summary": "80~160 字，2~4 句：谁、何时、做了什么、关键数字与限定条件。",
          "url": "https://原文链接"
        }
      ]
    }
  ]
}
```

构建脚本会校验每条必须包含 `title / summary / source / url` 且链接为 http(s)，不合格直接报错不生成。
完整的采集口径、选稿红线与写作规范见 [`references/collection-rules.md`](references/collection-rules.md)。

## 为什么发送环节更稳

- **不调用模型**：`daily_send.py` 只发固定链接文案，不会遇到 429 配额限流。
- **系统级触发**：Windows 计划任务 / cron 直接触发 Python，不经过 AI 调度器，没有随机延迟。
- **日期保护**：`latest.json` 不是今天的就 `SKIP_STALE` 拒绝发送，避免把昨天的简报发出去。
- **按天按渠道判重**：发送成功记一笔 `_send_log.jsonl`，同一天同一渠道不重复发；手动发过也可以用 `send_log.py --record` 补记。
- **失败可重试**：计划任务在 45 分钟窗口内每 5 分钟重试，发送脚本本身可反复执行（已成功渠道直接跳过）。
- **全程留痕**：`_daily_send.log` 记每一次运行结果，个人微信发送成功会自动截图存证。

## 定制部署（可选服务）

不想自己动手配置？提供**远程部署 / 白标换牌 / 渠道接入**服务，**¥99 / 次**。

- **联系邮箱**：[313033814@qq.com](mailto:313033814@qq.com)
- **邮件标题**：`【定制】每日简报 + 需求关键词`，例如 `【定制】白标换牌 + 企业微信推送`
- **建议在邮件里写明**：
  1. 行业方向 / 资讯内容范围；
  2. 品牌名称、英文名、Logo 与主色（白标换牌需要）；
  3. 希望推送的渠道（企业微信机器人 / 飞书群 / 个人微信群等）；
  4. 期望的每日生成与发送时间；
  5. 是否需要代部署到你的电脑或服务器；
  6. 你的联系方式（邮箱 / 微信 / 手机），方便确认细节。
- 收到邮件后会回复确认需求与工作量，双方确认后再开工；具体服务范围与排期以邮件沟通为准。

> 也可以在 [Issues](https://github.com/binggao2027/daily-industry-brief/issues) 公开留言讨论通用问题（**请勿在公开 Issue 里留手机号等隐私信息**，定制咨询请直接发邮件）。

## 免责声明

- 本项目只提供信息聚合与排版推送工具，不生产内容。示例及运行中采集的资讯均摘编自公开报道，版权归原作者及原媒体所有；请保留来源标注并仅做摘要引用与原文跳转。
- 简报内容不构成投资建议或医疗建议；涉及临床、注册、审批等信息请以官方原文为准。
- 个人微信群发送模块通过桌面端界面自动化实现，与微信官方无关，使用前请自行评估平台规则与账号风险。

## License

[MIT](LICENSE) © 2026 LANGCHE
