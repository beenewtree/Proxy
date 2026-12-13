---
name: qx
description: "Quantumult X & 青龙统一清单维护助手 — 将外部规则或单脚本来源添加到 quantumultx/sources.json，重新生成 cookies.snippet、qinglong-manifest.json 和 quantumultx/README.md，跑完单测后提交推送。"
---
# Quantumult X & 青龙清单配置助手

完整工作流见 `.agents/skills/qx-script-sync/SKILL.md`。核心要点如下：

## 文件映射规则

| 内容类型 | 目标文件 | 维护方式 |
| --- | --- | --- |
| 来源配置（唯一事实来源） | `quantumultx/sources.json` | 新增/更新来源对象（支持远程 URL 与仓库相对路径） |
| 聚合后的 QX 重写规则 | `quantumultx/cookies.snippet` | 由 `scripts/sync_qx_cookies.py` 自动生成，禁止手改 |
| 青龙自动联动清单 | `quantumultx/qinglong-manifest.json` | 由 `scripts/sync_qx_cookies.py` 自动生成，禁止手改 |
| 支持规则说明 | `quantumultx/README.md` | 由 `scripts/sync_qx_cookies.py` 自动更新表格 |

## `sources.json` 常用字段

```json
{
  "name": "来源名称或 owner/repo",
  "enabled": true,
  "type": "script_comment",
  "platform": "小程序",
  "url": "https://raw.githubusercontent.com/...",
  "include_tags": [],
  "exclude_tags": []
}
```

可选青龙覆写字段（仅在自动识别不足或需自定义时填写）：`qinglong`（`false` 跳过青龙清单）、`run_url`（分离式 `.cookie.js` 对应主签到脚本）、`app_id`、`task_name`、`cookie_keys`、`aux_keys`、`cron`、`source_mode`。

## 操作步骤

1. 拉齐 `main` 分支并分析脚本源码（判断 `type`、`platform`、是否分离式脚本及 Cookie 键）。
2. 更新 `quantumultx/sources.json`，运行 `python3 scripts/sync_qx_cookies.py && python3 -m unittest discover -s scripts -v`。
3. 核对 `cookies.snippet` 与 `qinglong-manifest.json`（目标条目 `status == "ready"` 且无敏感信息）。
4. 清理 `scripts/__pycache__`，直接 commit 并 push 到 `main`（禁止 `force push`）。
