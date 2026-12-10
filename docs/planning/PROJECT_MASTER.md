# PROJECT_MASTER.md — 项目总纲（骨架 v0.1）

- 项目：企业智能运营与风控中台（首期：多平台售后）
- 需求基线：中台总开发指令 V2.0（2026-12-09）
- 负责人：公司经营负责人。AI 辅助设计、编码、测试与文档，不代替业务授权（指令 §01）。
- 状态：P0 盘点与设计。尚无业务代码。

## 1. 使命与边界
覆盖所有实际经营平台（首期 7 个平台 20 家店）、旺店通旗舰版自仓、聚水潭（分销方与供应商方）、物流、钉钉/企微/微信群。正常业务尽量自动处理，异常交人工；避免漏处理、重复操作、超时和资损。首期不含新媒体工作台。

## 2. 已确认的路线
- 电商平台前期无接口：浏览器读取 + 原生导出 + 人工导入；旺店通、聚水潭前期用接口。
- 软著下证后申请平台接口，多多云/聚石塔到时再上（ROADMAP P3.5）。
- 先部署在负责人现用电脑上（可 24 小时开机），以后迁服务器（ADR-002、DEPLOYMENT.md）。代码远程仓库用 GitHub 私有仓库。
- 拼多多先跑通一个主体 6 家店。
- 售后值守：周毅君、刘阳；30 分钟未处理升级宋楠；钉钉“客服管理群”机器人（F-15.1）。

## 3. 文档地图
| 想知道 | 看 |
|---|---|
| 现在做到哪、下一步 | PROJECT_PROGRESS.md |
| 要做什么、怎么验收 | REQUIREMENTS.md、TEST_PLAN.md |
| 阶段和任务编号 | ROADMAP.md |
| 系统怎么搭 | ARCHITECTURE.md、DECISIONS.md、DATABASE_DESIGN.md、FIELD_DICTIONARY.md |
| 平台能做什么 | PLATFORM_RESEARCH.md、API_CAPABILITY_MATRIX.md |
| Skill 怎么写 | SKILL_SPECIFICATION.md、SKILL_CATALOG.md |
| 安全和自动化边界 | SECURITY_POLICY.md、AUTOMATION_POLICY.md、RULE_SPECIFICATION.md |
| 怎么部署、运维、管理 | DEPLOYMENT.md、OPERATIONS_MANUAL.md、ADMIN_MANUAL.md |
| 变更、问题、发布 | CHANGE_REQUESTS.md、ISSUES.md、CHANGELOG.md、TEST_RESULTS.md |
| AI 开发约束 | AGENTS.md |

## 4. 资产盘点（P0-G-04，待资料）
| 资产 | 状态 |
|---|---|
| 现有中台代码 | 无（Q-02 已确认） |
| Edge 多店铺启动脚本 | 没有（负责人 2026-12-10 确认），由中台新建档案管理（ADR-006） |
| Codex / Qoder Skill | 待提供（Q-04） |
| 配套执行手册 | 缺失（Q-01） |
| 店铺清单 | data/店铺清单_脱敏.xlsx |
