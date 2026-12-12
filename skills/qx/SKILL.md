---
name: qx
description: "Quantumult X Cookie 规则维护助手 — 将外部仓库规则来源添加到 quantumultx/sources.json，并重新生成 QX Cookie 片段和说明。Use when: 用户希望接入或修改外部 Quantumult X/Loon Cookie 规则来源。"
---
# Quantumult X 配置助手

## 概述

帮助用户将外部仓库中的 Cookie 规则 URL 配置到 `quantumultx/sources.json`，再运行聚合脚本生成 `quantumultx/cookies.snippet` 和 `quantumultx/README.md`。最终订阅路径固定为 `quantumultx/cookies.snippet`。不维护本地散装规则文件，也不配置定时自动运行。

## 文件映射规则

| 内容类型 | 目标文件 | 写入方式 |
| --- | --- | --- |
| 外部 `.lpx` 插件 | `quantumultx/sources.json` | 新增 `loon_lpx` 来源 |
| 外部 `.snippet` / `.conf` | `quantumultx/sources.json` | 新增 `qx_snippet` 来源 |
| 单脚本 Raw URL | `quantumultx/sources.json` | 新增 `script_comment` 来源 |
| 聚合后的 QX 重写规则 | `quantumultx/cookies.snippet` | 由同步脚本生成，不直接编辑 |
| 支持规则说明 | `quantumultx/README.md` | 由同步脚本生成规则表格 |

`task_local` / cron 任务不属于本技能的维护范围；不要把任务行写入 Cookie 片段，也不要创建定时自动运行工作流。

## 排版规范

### 来源配置格式

`quantumultx/sources.json` 中每个来源包含以下字段：

```json
{
  "name": "owner/repository",
  "enabled": true,
  "type": "loon_lpx",
  "url": "https://raw.githubusercontent.com/owner/repository/refs/heads/main/path/rules.lpx",
  "include_tags": [],
  "exclude_tags": []
}
```

`type` 支持 `loon_lpx`、`qx_snippet` 和 `script_comment`。`include_tags` 为空时包含来源内所有规则；`exclude_tags` 可排除指定 tag。保持来源在 JSON 中的排列顺序，因为相同 URL 正则的规则会保留先出现的一条，其余以注释形式保留供手动切换。

## 操作步骤

1. 确认用户提供的是外部仓库 Raw URL，并选择格式：`.lpx` 用 `loon_lpx`，`.snippet` / `.conf` 用 `qx_snippet`，单个脚本用 `script_comment`。
2. 在 `quantumultx/sources.json` 中添加来源对象，包含名称、启用状态、格式、URL 和 tag 过滤数组；不要将规则散装写入本地文件。
3. 运行 `python3 scripts/sync_qx_cookies.py`，由脚本拉取并解析所有启用来源，重新生成 `quantumultx/cookies.snippet` 和 `quantumultx/README.md`。
4. 检查生成结果中的 hostname、规则格式和冲突注释，并确认远程订阅仍使用原路径及 `opt-parser=false`。
5. 不要配置定时自动运行。不要自动提交或推送；只有用户明确要求时才执行。

## 使用方法

直接调用：

```
/qx
```

然后提供要接入的外部仓库 Raw URL（`.lpx`、`.snippet` / `.conf` 或单脚本 URL），并说明来源名称及需要的 tag 筛选。定时任务不由此技能写入。
