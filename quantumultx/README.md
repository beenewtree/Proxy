# Quantumult X Cookie 抓取规则

本目录维护一个 Quantumult X 重写片段：[cookies.snippet](./cookies.snippet)。片段根据匹配到的 HTTPS 请求调用对应脚本；Cookie 的读取和存储行为由各脚本负责。

## 导入和使用

可在 Quantumult X 的 `[rewrite_remote]` 中添加：

```ini
https://raw.githubusercontent.com/beenewtree/Proxy/main/quantumultx/cookies.snippet, tag=获取 Cookies, update-interval=172800, opt-parser=false, enabled=true
```

如果使用的是仓库副本，请将链接替换为你自己的 raw 文件地址。启用该重写资源，并按 Quantumult X 的要求配置 HTTPS 解密及受信任证书；否则 HTTPS 请求的请求头或请求体规则无法运行。随后打开对应 App，触发匹配的请求。

## 支持的 Cookie 规则

| 序号 | 支持的 Cookie 服务 | 脚本来源仓库 |
| ---: | --- | --- |
| 1 | 微博超话 | [MaYIHEI/paperclip](https://github.com/MaYIHEI/paperclip) |
| 2 | 腾讯视频 | [MaYIHEI/paperclip](https://github.com/MaYIHEI/paperclip) |
| 3 | 米游社 | [MaYIHEI/paperclip](https://github.com/MaYIHEI/paperclip) |
| 4 | 一点万象 | [MaYIHEI/paperclip](https://github.com/MaYIHEI/paperclip) |
| 5 | 小米商城 | [MaYIHEI/paperclip](https://github.com/MaYIHEI/paperclip) |
| 6 | 小米抽奖 | [MaYIHEI/paperclip](https://github.com/MaYIHEI/paperclip) |
| 7 | 有品 | [MaYIHEI/paperclip](https://github.com/MaYIHEI/paperclip) |
| 8 | 龙湖App | [MaYIHEI/paperclip](https://github.com/MaYIHEI/paperclip) |
| 9 | QQ音乐 | [MaYIHEI/paperclip](https://github.com/MaYIHEI/paperclip) |
| 10 | 万达电影 | [MaYIHEI/paperclip](https://github.com/MaYIHEI/paperclip) |
| 11 | 听听FM | [MaYIHEI/paperclip](https://github.com/MaYIHEI/paperclip) |
| 12 | WPS | [MaYIHEI/paperclip](https://github.com/MaYIHEI/paperclip) |
| 13 | 扫描全能王 | [MaYIHEI/paperclip](https://github.com/MaYIHEI/paperclip) |
| 14 | 追觅 | [MaYIHEI/paperclip](https://github.com/MaYIHEI/paperclip) |
| 15 | 灵狐灵购 | [MaYIHEI/paperclip](https://github.com/MaYIHEI/paperclip) |
| 16 | NodeSeek | [MaYIHEI/paperclip](https://github.com/MaYIHEI/paperclip) |
| 17 | 123社区 | [MaYIHEI/paperclip](https://github.com/MaYIHEI/paperclip) |
| 18 | 百度网盘 | [MaYIHEI/paperclip](https://github.com/MaYIHEI/paperclip) |
| 19 | 徕芬 | [MaYIHEI/paperclip](https://github.com/MaYIHEI/paperclip) |
| 20 | 顺丰速运 | [MaYIHEI/paperclip](https://github.com/MaYIHEI/paperclip) |
| 21 | 网易云 | [MaYIHEI/paperclip](https://github.com/MaYIHEI/paperclip) |
| 22 | 高德地图 | [MaYIHEI/paperclip](https://github.com/MaYIHEI/paperclip) |
| 23 | 哈啰 | [MaYIHEI/paperclip](https://github.com/MaYIHEI/paperclip) |
| 24 | 爱康 | [MaYIHEI/paperclip](https://github.com/MaYIHEI/paperclip) |
| 25 | 什么值得买 | [MaYIHEI/paperclip](https://github.com/MaYIHEI/paperclip) |
| 26 | 中国移动 | [MaYIHEI/paperclip](https://github.com/MaYIHEI/paperclip) |
| 27 | 中国联通 | [MaYIHEI/paperclip](https://github.com/MaYIHEI/paperclip) |
| 28 | 小黑盒 | [MaYIHEI/paperclip](https://github.com/MaYIHEI/paperclip) |
| 29 | 泡泡玛特 | [MaYIHEI/paperclip](https://github.com/MaYIHEI/paperclip) |
| 30 | 途虎养车 | [MaYIHEI/paperclip](https://github.com/MaYIHEI/paperclip) |
| 31 | 海底捞 | [MaYIHEI/paperclip](https://github.com/MaYIHEI/paperclip) |
| 32 | 惠省红包墙 | [MaYIHEI/paperclip](https://github.com/MaYIHEI/paperclip) |
| 33 | 名创优品 | [MaYIHEI/paperclip](https://github.com/MaYIHEI/paperclip) |
| 34 | 北京华联 | [MaYIHEI/paperclip](https://github.com/MaYIHEI/paperclip) |
| 35 | 龙德广场 | [MaYIHEI/paperclip](https://github.com/MaYIHEI/paperclip) |
| 36 | 龙湖天街 | [MaYIHEI/paperclip](https://github.com/MaYIHEI/paperclip) |
| 37 | 味多美 | [MaYIHEI/paperclip](https://github.com/MaYIHEI/paperclip) |
| 38 | 林里 | [MaYIHEI/paperclip](https://github.com/MaYIHEI/paperclip) |
| 39 | 影视飓风 | [MaYIHEI/paperclip](https://github.com/MaYIHEI/paperclip) |

## 安全提示

Cookie 属于敏感凭据。请勿公开分享捕获日志、导出数据或包含真实 Cookie 的配置。

## 文件

| 文件                | 作用                                            |
| ------------------- | ----------------------------------------------- |
| `cookies.snippet` | Quantumult X Cookie 抓取重写规则及所需 hostname |
| `README.md`       | 导入和使用说明                                  |
| `sources.json` | 外部 Cookie 规则来源配置 |
