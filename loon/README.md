# Loon 配置与签到规则

本目录存放 Loon 客户端的个人基础配置、Cookie 抓取插件与定时签到脚本。

## 文件说明

| 文件 | 作用 |
| --- | --- |
| [`loon.conf`](./loon.conf) | Loon 主配置文件（含基础网络、DNS、分流与策略等个性化设置） |
| [`plugin/cookies.plugin`](./plugin/cookies.plugin) | 签到类 Cookie 抓取插件（包含 `[Script]` 抓包规则与 `[MITM]` `hostname`） |
| [`script/tasks.scripts`](./script/tasks.scripts) | 定时签到任务列表（`cron` 调度配置） |

## 维护方式与 AI 代理技能（`/loon-helper`）

本仓库内置了 Loon 配置维护助手 Skill，可自动将提供的 `[MITM]`、`[Script]` 和 `cron` 片段按既有排版规范分发写入对应文件：

- **Skill 路径**：[../.agents/skills/loon-helper/SKILL.md](../.agents/skills/loon-helper/SKILL.md)

### 文件映射规则

| 内容类型 | 目标文件 | 写入方式 |
| --- | --- | --- |
| `http-request` / `http-response` 抓包规则 | `loon/plugin/cookies.plugin` | 插入到 `[MITM]` 段之前 |
| `hostname` 条目 | `loon/plugin/cookies.plugin` | 去重后追加到 `[MITM]` 段末尾 |
| `cron "..."` 定时任务 | `loon/script/tasks.scripts` | 追加到文件末尾 |

### 使用示例

```text
/loon-helper

[MITM]
hostname = api.example.com

[Script]
http-request ^https:\/\/api\.example\.com\/path tag=示例 Cookie, script-path=...
cron "0 8 * * *" script-path=..., tag=示例签到, ...
```

## 安全提示

Cookie 与账号凭据属于敏感信息，提交变更前请确认未包含真实 Cookie、令牌或个人隐私数据。
