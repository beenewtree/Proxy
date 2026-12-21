# Proxy 配置仓库

[![License: MITNC-1.0](https://img.shields.io/badge/License-MITNC--1.0-red.svg)](./LICENSE)

本仓库用于集中维护个人代理客户端与自动化签到相关配置，涵盖 **Quantumult X**、**Loon** 与 **OpenClash** 规则及联动脚本。

## 目录结构

| 目录 | 说明 | 详细文档 |
| --- | --- | --- |
| [`quantumultx/`](./quantumultx/) | Quantumult X Cookie 抓取规则、BoxJS 聚合订阅与青龙面板联动清单（以 `sources.json` 为单一事实来源自动生成） | [quantumultx/README.md](./quantumultx/README.md) |
| [`loon/`](./loon/) | Loon 基础配置、Cookie 抓取插件与定时签到脚本 | [loon/README.md](./loon/README.md) |
| [`openclash/`](./openclash/) | OpenClash / Mihomo 统一配置、策略组覆写与 Subconverter 模板 | [openclash/README.md](./openclash/README.md) |
| [`scripts/`](./scripts/) | Quantumult X 重写片段、BoxJS 订阅与青龙清单自动同步脚本及单元测试 | 见 [quantumultx/README.md](./quantumultx/README.md#2-本地同步与校验) |
| [`.agents/skills/`](./.agents/skills/) | 仓库内置 AI 代理技能（`qx-script-sync`、`loon-helper`） | 见对应子目录 README |

## 免责声明

1. **仅供学习交流** — 本仓库所有配置文件和脚本仅用于个人学习和研究，严禁用于商业用途或非法活动。
2. **脚本来源** — 本仓库引用的签到脚本均来自开源社区，版权归原作者所有。使用者需自行承担使用风险。
3. **无保证** — 本仓库内容按"现状"提供，不提供任何明示或暗示的保证，包括但不限于适销性、特定用途适用性等。
4. **合规使用** — 请确保使用方式符合相关平台的服务条款。因使用本仓库内容产生的任何纠纷、损失，仓库作者不承担任何责任。
5. **删除义务** — 如相关权利方认为本仓库内容侵犯了您的权益，请联系移除。

## 脚本来源

本仓库使用的规则与脚本来自以下开源项目，感谢各位作者的贡献：

- [MaYIHEI/paperclip](https://github.com/MaYIHEI/paperclip) — 主要脚本源
- [MaYIHEI/pin](https://github.com/MaYIHEI/pin) — 图标资源
- [blackmatrix7/ios_rule_script](https://github.com/blackmatrix7/ios_rule_script) — Loon 远程规则
- [wf021325/qx](https://github.com/wf021325/qx) — 高德打车脚本

## 许可证

本仓库原创内容采用 [MIT + NO CLAUDE License (`MITNC-1.0`)](./LICENSE)（`LicenseRef-MITNC-1.0`）发布；引用的第三方开源脚本与规则版权及许可仍归原作者所有。
