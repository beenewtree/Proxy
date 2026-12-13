---
name: qx-script-sync
description: >-
  Add, update, or remove Quantumult X / Loon cookie-capture and QingLong
  check-in scripts in this repository. Use whenever the user provides a script
  URL (GitHub, Gist, .lpx, .snippet) or pasted rule snippet and wants to update
  quantumultx/sources.json, regenerate cookies.snippet + boxjs.json +
  qinglong-manifest.json + quantumultx/README.md, run unit tests, and push
  directly to main.
---

# Quantumult X & 青龙统一清单维护技能

本技能用于在本仓库中以 `quantumultx/sources.json` 为唯一事实来源，自动化维护：
- `quantumultx/cookies.snippet`（供 Quantumult X 订阅抓取 Cookie）
- `quantumultx/boxjs.json`（供 BoxJS 聚合订阅，自动合并上游订阅与扩展脚本的 Cookie 键）
- `quantumultx/qinglong-manifest.json`（供青龙面板自动拉取脚本、映射环境变量并创建定时任务）
- `quantumultx/README.md`（自动生成支持列表）

## 核心规则

1. **禁止手工编辑产物文件**：不要直接修改 `quantumultx/cookies.snippet`、`quantumultx/boxjs.json` 或 `quantumultx/qinglong-manifest.json`，所有变更必须通过 `quantumultx/sources.json` + `python3 scripts/sync_qx_cookies.py` 生成。
2. **安全与脱敏红线**：本仓库为公开仓库，严禁提交任何真实 Cookie、Token、密钥、个人隐私信息或本机私有路径。
3. **测试先行与直接推主分支**：每次改动必须通过 `scripts/sync_qx_cookies.py` 与 `unittest` 校验后再提交，校验通过后可直接 commit & push 到 `main`（禁止 `force push`）。

## 执行步骤

### 1. 拉齐主分支并分析目标来源
1. 在仓库根目录执行 `git pull --ff-only origin main`，确认工作区干净。
2. 读取用户提供的链接（或粘贴的规则文本），自动识别：
   - **`type`**：
     - Loon 插件（`.lpx`）→ `loon_lpx`
     - Quantumult X 重写片段（`.snippet` / `.conf`）→ `qx_snippet`
     - 头部注释含规则的单脚本（`.js`）→ `script_comment`
     - 若为无上游链接的散装/自改脚本，可落盘到 `quantumultx/local/<slug>.js` 并在 `url` 中填仓库相对路径（严禁越出仓库根目录）。
   - **`platform`**：`App`、`小程序` 或 `未注明`（优先按脚本路径 `/app/`、`/miniprogram/` 与源码/域名判断）。
   - **是否分离式脚本**：若抓 Cookie 的脚本名以 `.cookie.js` / `.inject.js` / `.data.js` 结尾，主动查找对应的主签到脚本 URL 填入 `run_url`。
   - **青龙清单字段**：普通单文件脚本无需手填 `cookie_keys` / `aux_keys` / `cron`（`sync_qx_cookies.py` 会自动跳过 `function Env` 模板与调试/缓存键，区分主 Cookie 键与布尔开关，并在缺少定时头时自动生成稳定错峰 cron）；仅当源码混淆、分离式脚本或用户指定特殊定时时，才显式补充可选字段。
   - **避免重复托管与 BoxJS 聚合**：若来源仓库本身已通过原生 BoxJS 订阅在青龙托管（如 `MaYIHEI/paperclip`），标记 `"qinglong": false`，并可配置 `"boxjs_url"` 将其上游 BoxJS 订阅一并合并进 `quantumultx/boxjs.json`。

### 2. 更新 `quantumultx/sources.json` 并生成产物
1. 将新来源追加（或更新）至 `quantumultx/sources.json`（保留既有顺序，相同 URL 正则按先到先得去重）。
2. 运行生成脚本与全部单元测试：
   ```bash
   python3 scripts/sync_qx_cookies.py && python3 -m unittest discover -s scripts -v
   ```
3. 核查产物质量：
   - 检查 `quantumultx/cookies.snippet` 中的 `hostname` 与规则格式正确；
   - 检查 `quantumultx/boxjs.json` 已包含目标应用及其 `keys`（保障 BoxJS 备份到 Gist 时能导出对应 Cookie 键）；
   - 检查 `quantumultx/qinglong-manifest.json` 中目标条目的 `status` 为 `"ready"`，且 `cookie_keys`、`aux_keys`、`tasks`、`runtime_mode` 准确无误；
   - 检查 `git diff` 确认不含任何敏感信息或意外改动。

### 3. 提交并推送至 `main`
清理 `scripts/__pycache__` 后提交推送：
```bash
rm -rf scripts/__pycache__ && git add quantumultx/sources.json quantumultx/cookies.snippet quantumultx/boxjs.json quantumultx/README.md quantumultx/qinglong-manifest.json && git commit -m "Add <script-name> to QX cookies and QingLong manifest" && git push origin main
```

### 4. 汇报结果
简洁列出：
- 新增/更新的圈 X 规则名称与类型（`App` / `小程序`），并提醒刷新圈 X 重写与 BoxJS 聚合订阅后再同步 Gist；
- `qinglong-manifest.json` 识别出的 `cookie_keys`、`aux_keys`、定时 `cron` 与运行模式（`node` / `qx_shim`）；
- 本次推送的 commit hash。
