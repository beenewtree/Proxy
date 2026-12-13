# OpenClash / Mihomo 配置

本目录存放个人使用的 OpenClash / Mihomo 配置文件、策略组覆写模块与 Subconverter 策略组模板。

## 文件说明

| 文件 | 作用 |
| --- | --- |
| [`openclash-merged.yaml`](./openclash-merged.yaml) | OpenClash / Mihomo 统一基础配置（端口、运行模式、日志与外部控制等，策略组与规则由覆写模块提供） |
| [`overwrite.ini`](./overwrite.ini) | OpenClash YAML 覆写配置（包含自定义 `proxy-groups` 及规则集覆写） |
| [`proxy-groups!`](./proxy-groups!) | 纯 `proxy-groups!` 覆写段落，配合订阅替换策略组配置 |
| [`diy.ini`](./diy.ini) | Subconverter 自定义策略组 INI 模板（`custom_proxy_group` 定义） |

## 安全提示

提交配置变更前请确认未包含订阅链接、节点密码、Secret 或个人内网敏感信息。
