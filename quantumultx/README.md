# Quantumult X Cookie 抓取规则

本目录维护一个 Quantumult X 重写片段：[cookies.snippet](./cookies.snippet)。片段根据匹配到的 HTTPS 请求调用对应脚本；Cookie 的读取和存储行为由各脚本负责。

## 导入和使用

可在 Quantumult X 的 `[rewrite_remote]` 中添加：

```ini
https://raw.githubusercontent.com/beenewtree/Proxy/main/quantumultx/cookies.snippet, tag=获取 Cookies, update-interval=172800, opt-parser=false, enabled=true
```

如果使用的是仓库副本，请将链接替换为你自己的 raw 文件地址。启用该重写资源，并按 Quantumult X 的要求配置 HTTPS 解密及受信任证书；否则 HTTPS 请求的请求头或请求体规则无法运行。随后打开对应 App，触发匹配的请求。

## 支持的 Cookie 规则

| 支持的 Cookie 服务 |
| --- |
| WPS |
| QQ 音乐 |
| 高德打车 |
| 小米商城 |
| 万达电影 |
| 追觅 |
| 灵狐灵购 |
| 一点万象 |
| 名创优品 |
| 小米有品 |
| 小米抽奖 |
| 听听 FM |
| 泡泡玛特 |
| 海底捞 |
| 林里 |
| 百度网盘 |
| 小黑盒 |

## 安全提示

Cookie 属于敏感凭据。请勿公开分享捕获日志、导出数据或包含真实 Cookie 的配置。

## 文件

| 文件                | 作用                                            |
| ------------------- | ----------------------------------------------- |
| `cookies.snippet` | Quantumult X Cookie 抓取重写规则及所需 hostname |
| `README.md`       | 导入和使用说明                                  |
