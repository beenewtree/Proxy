---
name: qx
description: "Quantumult X Cookie 规则维护助手 — 解析用户提供的 hostname 和 rewrite_local 内容，更新 quantumultx/cookies.snippet。Use when: 用户提供 Quantumult X 的 hostname 或 rewrite_local 规则并要求写入、添加或修改。"
---
# Quantumult X 配置助手

## 概述

将用户提供的 Quantumult X hostname 和 Cookie 捕获重写规则解析后，更新 `quantumultx/cookies.snippet`。此目录目前只维护 Cookie 抓取规则，不维护定时任务配置。

## 文件映射规则

| 内容类型 | 目标文件 | 写入方式 |
| --- | --- | --- |
| `hostname =` 条目 | `quantumultx/cookies.snippet` | 追加到已有 `hostname =` 行末尾 |
| `rewrite_local` / `http-request` / `http-response` 行 | `quantumultx/cookies.snippet` | 追加到文件末尾 |

`task_local` / cron 任务不属于本技能的维护范围；不要把任务行写入 Cookie 片段，也不要假定 `task.json` 存在。若用户要求维护定时任务，先确认目标文件或配置位置。

## 排版规范

### 1. `cookies.snippet` — 更新 hostname

在已有 `hostname = ` 行末尾追加新域名；此处不需要额外添加注释：

```
hostname = existing.domain1.com, existing.domain2.com, new.domain.com
```

规则：

- 从用户提供的 `hostname = ...` 中提取域名
- 与已有 `hostname` 以 `, `（逗号+空格）拼接
- 检查是否已存在，避免重复

### 2. `cookies.snippet` — 新增 rewrite_local

在文件末尾追加 `rewrite_local` 同类配置行，保持原样，并在其前添加对应的注释说明，例如：

```
# 示例名称 Cookie
^https:\/\/example\.com\/path url script-request-header https://example.com/script.js
```

示例：

```
^https:\/\/xunting\.vbegin\.com\.cn\/sns\/app url script-request-header https://raw.githubusercontent.com/MaYIHEI/paperclip/refs/heads/main/app/tingtingfm/tingtingfm.js
```

规则：

- 保持原始行格式
- 与上一个条目之间空一行
- 需要在规则前补充对应注释，例如 `# 示例名称 Cookie`
- 行保持 `url script-request-header` / `url script-response-body` 等格式

## 操作步骤

1. 读取 `quantumultx/cookies.snippet` 和当前 Git 状态；保留已有内容及用户未提交的改动。
2. 解析用户输入中的 `[MITM]` / `hostname =` 域名和 `[rewrite_local]` 规则。若同时包含 `task_local`，只处理 hostname 和 rewrite 规则，不把任务行混入片段。
3. 更新 `cookies.snippet`：
   - hostname：仅追加尚未存在的域名，保留原有顺序和格式。
   - rewrite：保持规则内容原样，避免重复；需要时补充简短的服务名称注释。
4. 复读修改区域，确认域名和规则均已写入且无重复或格式破坏。
5. 不要自动提交或推送。只有用户明确要求时才执行；提交时只暂存本次相关文件，除非用户明确要求推送整个仓库。

## 使用方法

直接调用：

```
/qx
```

然后提供要添加或修改的 `hostname` / `rewrite_local` 规则。定时任务不由此技能写入。
