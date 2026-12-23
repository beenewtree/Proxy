# Quantumult X Cookie 抓取规则与青龙联动

本目录以 **[sources.json](./sources.json)** 作为单一事实来源，通过 `scripts/sync_qx_cookies.py` 一次生成并同步以下联动产物：

- **[cookies.snippet](./cookies.snippet)**：供手机端 Quantumult X 订阅，根据匹配到的 HTTPS 请求抓取 Cookie 并写入 BoxJS。
- **[boxjs.json](./boxjs.json)**：供手机端 BoxJS 一次性聚合订阅，自动合并上游 BoxJS 订阅（如 `MaYIHEI/paperclip`）与全部新增扩展脚本的 Cookie 键，确保同步到 Gist 时不会漏导任何键。
- **[qinglong-manifest.json](./qinglong-manifest.json)**：供青龙面板消费，自动拉取上游执行脚本、映射 Cookie 环境变量、判断兼容模式并按需创建/启停定时任务。
- **[README.md](./README.md)**：自动维护当前已启用的 Cookie 规则清单。

## 导入和使用

可在 Quantumult X 的 `[rewrite_remote]` 中添加：

```ini
https://raw.githubusercontent.com/beenewtree/Proxy/main/quantumultx/cookies.snippet, tag=获取 Cookies, update-interval=172800, opt-parser=false, enabled=true
```

如果使用的是仓库副本，请将链接替换为你自己的 raw 文件地址。启用该重写资源，并按 Quantumult X 的要求配置 HTTPS 解密及受信任证书；否则 HTTPS 请求的请求头或请求体规则无法运行。随后打开对应 App，触发匹配的请求。

在手机 **BoxJS → 应用订阅** 中只需添加这一条聚合订阅（已内置合并 `MaYIHEI/paperclip` 与本仓库新增的所有扩展脚本，原 `paperclip.boxjs.json` 订阅可停用以免重复）：

```text
https://raw.githubusercontent.com/beenewtree/Proxy/main/quantumultx/boxjs.json
```

## Quantumult X + 青龙联动规则

### 1. `sources.json` 配置规范

所有来源统一在 [sources.json](./sources.json) 维护，**禁止直接手工编辑生成物**（`cookies.snippet`、`boxjs.json`、`qinglong-manifest.json`）。

| 字段 | 必填 | 说明 |
| --- | --- | --- |
| `name` | 是 | 来源名称（如 `owner/repo` 或作者标识） |
| `enabled` | 是 | 是否启用（`true` / `false`） |
| `type` | 是 | 规则解析类型：`loon_lpx`（Loon `.lpx` 插件）、`qx_snippet`（QX 重写片段）、`script_comment`（单脚本头部注释） |
| `url` | 是 | 远程 `http(s)://` 地址，或仓库内相对路径（用于无上游的散装/自改脚本，如 `quantumultx/local/demo.js`） |
| `boxjs_url` | 否 | 上游 BoxJS 订阅地址（如 `MaYIHEI/paperclip` 的 `paperclip.boxjs.json`），配置后自动并入 `boxjs.json` |
| `platform` | 否 | 默认平台标签：`App`、`小程序`、`未注明`（脚本路径含 `/app/` 或 `/miniprogram/` 时自动识别） |
| `include_tags` / `exclude_tags` | 否 | 按规则 tag 白名单/黑名单过滤 |
| `qinglong` | 否 | 是否输出到 `qinglong-manifest.json`（默认 `true`；已在青龙原生订阅的大库如 `MaYIHEI/paperclip` 设为 `false`） |
| `run_url` | 否 | 实际执行签到的脚本地址（单文件合一脚本可省略；遇到 `*.cookie.js` 分离式抓包脚本时填主签到脚本 URL） |
| `cookie_keys` / `aux_keys` | 否 | 主 Cookie 键 / 辅助开关环境变量键（省略时由同步脚本自动从源码提取，自动跳过 `function Env` 模板与调试/缓存键） |
| `cron` | 否 | 定时表达式（字符串、数组或 `{schedule, name}` 对象；省略时优先读脚本注释头，缺失则按 `app_id` 哈希分配固定错峰早间定时） |
| `app_id` / `task_name` | 否 | 自定义稳定 ID 或青龙任务显示名（省略时自动从 `@Description` / tag / `new Env()` 提取） |
| `source_mode` | 否 | `boxjs_authoritative`（默认，以 BoxJS 为准，清空即禁用）或 `boxjs_if_present_else_ql_env` |

**去重与冲突规则**：保持 `sources.json` 顺序，相同 URL 正则仅保留最先出现的一条；`hostname` 自动合并去重并收敛已被通配符覆盖的子域名。

### 2. 本地同步与校验

修改 `quantumultx/sources.json` 后，在仓库根目录运行：

```bash
python3 scripts/sync_qx_cookies.py && python3 -m unittest discover -s scripts -v
```

### 3. 提交与协作规范

- **直接推送主分支**：同步脚本与全部单元测试通过、且核查 `qinglong-manifest.json` 中新增项 `status == "ready"` 后，可直接 commit 并 push 到 `main`（无需走分支与 PR）。
- **安全红线**：严格禁止 `force push` 与删库；提交前须确认变更中不含真实 Cookie、密钥、令牌、个人隐私信息或本机私有路径。

### 4. AI 代理技能（`qx-script-sync`）

- **Skill 路径**：[../.agents/skills/qx-script-sync/SKILL.md](../.agents/skills/qx-script-sync/SKILL.md)

在仓库内直接向 AI 发送脚本链接或规则文本即可，例如：

```text
加个脚本：https://gist.githubusercontent.com/.../demo.js
```

AI 会自动分析源码类型、平台、分离式脚本与 Cookie 键，更新 `quantumultx/sources.json`，重新生成 `cookies.snippet`、`boxjs.json`、`qinglong-manifest.json` 与 `quantumultx/README.md`，跑完单测后直接提交推送到 `main`。

## 支持的 Cookie 规则

| 序号 | 支持的 Cookie 服务 | 类型 | 脚本来源仓库 |
| ---: | --- | --- | --- |
| 1 | 微博超话 | App | [MaYIHEI/paperclip](https://github.com/MaYIHEI/paperclip) |
| 2 | 腾讯视频 | App | [MaYIHEI/paperclip](https://github.com/MaYIHEI/paperclip) |
| 3 | 米游社 | App | [MaYIHEI/paperclip](https://github.com/MaYIHEI/paperclip) |
| 4 | 一点万象 | App | [MaYIHEI/paperclip](https://github.com/MaYIHEI/paperclip) |
| 5 | 小米商城 | App | [MaYIHEI/paperclip](https://github.com/MaYIHEI/paperclip) |
| 6 | 小米抽奖 | App | [MaYIHEI/paperclip](https://github.com/MaYIHEI/paperclip) |
| 7 | 有品 | App | [MaYIHEI/paperclip](https://github.com/MaYIHEI/paperclip) |
| 8 | 龙湖App | App | [MaYIHEI/paperclip](https://github.com/MaYIHEI/paperclip) |
| 9 | QQ音乐 | App | [MaYIHEI/paperclip](https://github.com/MaYIHEI/paperclip) |
| 10 | 万达电影 | App | [MaYIHEI/paperclip](https://github.com/MaYIHEI/paperclip) |
| 11 | 听听FM | App | [MaYIHEI/paperclip](https://github.com/MaYIHEI/paperclip) |
| 12 | WPS | App | [MaYIHEI/paperclip](https://github.com/MaYIHEI/paperclip) |
| 13 | 扫描全能王 | App | [MaYIHEI/paperclip](https://github.com/MaYIHEI/paperclip) |
| 14 | 追觅 | App | [MaYIHEI/paperclip](https://github.com/MaYIHEI/paperclip) |
| 15 | 灵狐灵购 | App | [MaYIHEI/paperclip](https://github.com/MaYIHEI/paperclip) |
| 16 | NodeSeek | App | [MaYIHEI/paperclip](https://github.com/MaYIHEI/paperclip) |
| 17 | 123社区 | App | [MaYIHEI/paperclip](https://github.com/MaYIHEI/paperclip) |
| 18 | 百度网盘 | App | [MaYIHEI/paperclip](https://github.com/MaYIHEI/paperclip) |
| 19 | 徕芬 | App | [MaYIHEI/paperclip](https://github.com/MaYIHEI/paperclip) |
| 20 | 顺丰速运 | App | [MaYIHEI/paperclip](https://github.com/MaYIHEI/paperclip) |
| 21 | 网易云 | App | [MaYIHEI/paperclip](https://github.com/MaYIHEI/paperclip) |
| 22 | 高德地图 | App | [MaYIHEI/paperclip](https://github.com/MaYIHEI/paperclip) |
| 23 | 哈啰 | App | [MaYIHEI/paperclip](https://github.com/MaYIHEI/paperclip) |
| 24 | 爱康 | App | [MaYIHEI/paperclip](https://github.com/MaYIHEI/paperclip) |
| 25 | 什么值得买 | App | [MaYIHEI/paperclip](https://github.com/MaYIHEI/paperclip) |
| 26 | 中国移动 | App | [MaYIHEI/paperclip](https://github.com/MaYIHEI/paperclip) |
| 27 | 中国联通 | App | [MaYIHEI/paperclip](https://github.com/MaYIHEI/paperclip) |
| 28 | 小黑盒 | App | [MaYIHEI/paperclip](https://github.com/MaYIHEI/paperclip) |
| 29 | 泡泡玛特 | 小程序 | [MaYIHEI/paperclip](https://github.com/MaYIHEI/paperclip) |
| 30 | 途虎养车 | 小程序 | [MaYIHEI/paperclip](https://github.com/MaYIHEI/paperclip) |
| 31 | 海底捞 | 小程序 | [MaYIHEI/paperclip](https://github.com/MaYIHEI/paperclip) |
| 32 | 惠省红包墙 | 小程序 | [MaYIHEI/paperclip](https://github.com/MaYIHEI/paperclip) |
| 33 | 名创优品 | 小程序 | [MaYIHEI/paperclip](https://github.com/MaYIHEI/paperclip) |
| 34 | 北京华联 | 小程序 | [MaYIHEI/paperclip](https://github.com/MaYIHEI/paperclip) |
| 35 | 味多美 | 小程序 | [MaYIHEI/paperclip](https://github.com/MaYIHEI/paperclip) |
| 36 | 林里 | 小程序 | [MaYIHEI/paperclip](https://github.com/MaYIHEI/paperclip) |
| 37 | 影视飓风 | 小程序 | [MaYIHEI/paperclip](https://github.com/MaYIHEI/paperclip) |
| 38 | 蜜雪冰城获取token | 小程序 | [Sliverkiss (Gist)](https://gist.githubusercontent.com/Sliverkiss/865c82e42a5730bb696f6700ebb94cee/raw/mxbc.js) |
| 39 | 长安服务中心 获取 Token | 小程序 | [beenewtree (Local)](https://raw.githubusercontent.com/beenewtree/Proxy/main/quantumultx/local/changan_cservice.js) |
| 40 | XXCD | 小程序 | [ZenmoFeiShi/Qx](https://github.com/ZenmoFeiShi/Qx) |
| 41 | pdddk | App | [ZenmoFeiShi/Qx](https://github.com/ZenmoFeiShi/Qx) |
| 42 | teld | 小程序 | [ZenmoFeiShi/Qx](https://github.com/ZenmoFeiShi/Qx) |

## 安全提示

Cookie 属于敏感凭据。请勿公开分享捕获日志、导出数据或包含真实 Cookie 的配置。

## 文件

| 文件                | 作用                                            |
| ------------------- | ----------------------------------------------- |
| `cookies.snippet` | Quantumult X Cookie 抓取重写规则及所需 hostname |
| `README.md`       | 导入和使用说明                                  |
| `sources.json` | 外部 Cookie 规则来源配置 |
| `qinglong-manifest.json` | 青龙自动联动清单（脚本 URL、Cookie 键与定时映射） |
| `boxjs.json` | BoxJS 聚合应用订阅（合并上游订阅与扩展脚本 Cookie 键） |
