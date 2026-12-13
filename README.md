# Proxy 配置仓库

本仓库集中维护 Quantumult X / Loon / OpenClash 规则配置，并以 **`quantumultx/sources.json`** 作为单一事实来源，通过 `scripts/sync_qx_cookies.py` 一次生成两份联动产物：

- **[quantumultx/cookies.snippet](./quantumultx/cookies.snippet)**：供手机端 Quantumult X 订阅，用于抓取 Cookie 并写入 BoxJS。
- **[quantumultx/qinglong-manifest.json](./quantumultx/qinglong-manifest.json)**：供青龙面板消费，自动拉取上游执行脚本、映射 Cookie 环境变量、判断兼容模式并按需创建/启停定时任务。
- **[quantumultx/README.md](./quantumultx/README.md)**：自动维护当前已启用的 Cookie 规则清单。

---

## Quantumult X + 青龙联动规则

### 1. `quantumultx/sources.json` 配置规范

所有来源统一在 [quantumultx/sources.json](./quantumultx/sources.json) 维护，**禁止直接手工编辑生成物**（`cookies.snippet`、`qinglong-manifest.json`）。

| 字段 | 必填 | 说明 |
| --- | --- | --- |
| `name` | 是 | 来源名称（如 `owner/repo` 或作者标识） |
| `enabled` | 是 | 是否启用（`true` / `false`） |
| `type` | 是 | 规则解析类型：`loon_lpx`（Loon `.lpx` 插件）、`qx_snippet`（QX 重写片段）、`script_comment`（单脚本头部注释） |
| `url` | 是 | 远程 `http(s)://` 地址，或仓库内相对路径（用于无上游的散装/自改脚本，如 `quantumultx/local/demo.js`） |
| `platform` | 否 | 默认平台标签：`App`、`小程序`、`未注明`（脚本路径含 `/app/` 或 `/miniprogram/` 时自动识别） |
| `include_tags` / `exclude_tags` | 否 | 按规则 tag 白名单/黑名单过滤 |
| `qinglong` | 否 | 是否输出到 `qinglong-manifest.json`（默认 `true`；已在青龙原生订阅的大库如 `MaYIHEI/paperclip` 设为 `false`） |
| `run_url` | 否 | 实际执行签到的脚本地址（单文件合一脚本可省略；遇到 `*.cookie.js` 分离式抓包脚本时填主签到脚本 URL） |
| `cookie_keys` / `aux_keys` | 否 | 主 Cookie 键 / 辅助开关环境变量键（省略时由同步脚本自动从源码提取，自动跳过 `function Env` 模板与调试/缓存键） |
| `cron` | 否 | 定时表达式（字符串、数组或 `{schedule, name}` 对象；省略时优先读脚本注释头，缺失则按 `app_id` 哈希分配固定错峰早间定时） |
| `app_id` / `task_name` | 否 | 自定义稳定 ID 或青龙任务显示名（省略时自动从 `@Description` / tag / `new Env()` 提取） |
| `source_mode` | 否 | `boxjs_authoritative`（默认，以 BoxJS 为准，清空即禁用）或 `boxjs_if_present_else_ql_env` |

**去重与冲突规则**：保持 `sources.json` 顺序，相同 URL 正则仅保留最先出现的一条；`hostname` 自动合并去重并收敛已被通配符覆盖的子域名。

### 2. 本地同步与校验命令

修改 `quantumultx/sources.json` 后运行：

```bash
python3 scripts/sync_qx_cookies.py && python3 -m unittest discover -s scripts -v
```

### 3. 仓库提交与协作规范

- **直接推送主分支**：同步脚本与全部单元测试通过、且核查 `qinglong-manifest.json` 中新增项 `status == "ready"` 后，可直接 commit 并 push 到 `main`（无需走分支与 PR）。
- **安全红线**：严格禁止 `force push` 与删库；提交前须确认变更中不含真实 Cookie、密钥、令牌、个人隐私信息或本机私有路径。

---

## AI 代理技能（Skills）

本仓库内置了面向 Antigravity 与 VS Code Copilot 的标准 Skill，可直接用自然语言驱动脚本接入：

### 1. Quantumult X & 青龙统一接入（推荐）
- **Antigravity 工作区 Skill**：[.agents/skills/qx-script-sync/SKILL.md](./.agents/skills/qx-script-sync/SKILL.md)
- **VS Code Copilot 兼容 Skill**：[skills/qx/SKILL.md](./skills/qx/SKILL.md)（`/qx`）

直接向 AI 发出链接或规则文本即可，例如：
```text
加个脚本：https://gist.githubusercontent.com/.../demo.js
```
AI 会自动分析源码类型、平台、分离式脚本与 Cookie 键，更新 `quantumultx/sources.json`，重新生成 `cookies.snippet`、`qinglong-manifest.json` 与 `quantumultx/README.md`，跑完单测后直接提交推送到 `main`。

### 2. Loon 签到配置助手
- **Skill 路径**：[skills/loon-helper/SKILL.md](./skills/loon-helper/SKILL.md)（`/loon-helper`）

```text
/loon-helper

[MITM]
hostname = api.example.com

[Script]
http-request ^https:\/\/api\.example\.com\/path tag=示例 Cookie, script-path=...
cron "0 8 * * *" script-path=..., tag=示例签到, ...
```

---

## 免责声明

1. **仅供学习交流** — 本仓库所有配置文件和脚本仅用于个人学习和研究，严禁用于商业用途或非法活动。
2. **脚本来源** — 本仓库引用的签到脚本均来自开源社区，版权归原作者所有。使用者需自行承担使用风险。
3. **无保证** — 本仓库内容按"现状"提供，不提供任何明示或暗示的保证，包括但不限于适销性、特定用途适用性等。
4. **合规使用** — 请确保使用方式符合相关平台的服务条款。因使用本仓库内容产生的任何纠纷、损失，仓库作者不承担任何责任。
5. **删除义务** — 如相关权利方认为本仓库内容侵犯了您的权益，请联系移除。

## 脚本来源

本仓库使用的签到脚本来自以下开源项目，感谢各位作者的贡献：

- [MaYIHEI/paperclip](https://github.com/MaYIHEI/paperclip) — 主要脚本源
- [MaYIHEI/pin](https://github.com/MaYIHEI/pin) — 图标资源
- [blackmatrix7/ios_rule_script](https://github.com/blackmatrix7/ios_rule_script) — Loon 远程规则
- [wf021325/qx](https://github.com/wf021325/qx) — 高德打车脚本
