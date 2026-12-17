# Repository Agent Rules

## 推送前隐私与密钥安全检查（强制）

本仓库为公开仓库（`PUBLIC`），用于托管代理客户端规则模板、Cookie 抓取规则定义与公开联动脚本。**每次执行 `git commit` 或 `git push` 到远程仓库之前，必须先对所有待提交/待推送的变更（含新增文件与 `git diff`）执行隐私与密钥泄漏检查**；发现任何疑似泄漏时**立即中止提交与推送**，向用户报告具体文件与行号，待脱敏或移除后再继续。

### 必检清单

1. **代理订阅与真实节点**：含个人 Token 的机场订阅链接、真实节点 IP/域名、VMess/VLESS/Trojan/SS/Hysteria 的 UUID 或密码、包含真实节点的 `proxies:` / `proxy-providers:` 段落。
2. **证书与私钥**：Quantumult X / Loon 的 MITM 根证书（`p12 =`、`passphrase =`）、PEM 私钥（`-----BEGIN ... PRIVATE KEY-----`）及 `.p12` / `.pem` / `.key` 文件。
3. **API 密钥与令牌**：青龙面板 `client_id` / `client_secret`、GitHub Token（`ghp_` / `github_pat_`）、JWT（`eyJ...`）、`Authorization: Bearer/Basic`、各类推送 Webhook/Token（Telegram / Bark / PushPlus / 钉钉 / 飞书 / 企业微信等）。
4. **真实 Cookie 与会话数据**：真实抓包 Cookie/Token 值、含用户实际值的 BoxJS 备份或 `boxjs.json` 默认值。
5. **个人隐私与本机私有信息**：真实手机号、个人邮箱、家庭公网 IP / DDNS / 局域网服务真实凭据、Wi-Fi SSID、本机用户路径（`/home/<user>`、`/Users/<user>`、`C:\Users\<user>`）。
6. **禁止入库的导出文件**：客户端导出的完整配置（如 `quantumult_*.conf`）、机场原始 YAML、硬编码凭据的本地同步脚本。
