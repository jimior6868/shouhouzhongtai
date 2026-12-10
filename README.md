# 售后中台

自部署的多平台售后与风控中台（拼多多、天猫/淘宝、抖店、小红书、视频号、猫超，以及旺店通、聚水潭、物流、钉钉群提醒）。

当前阶段：**P1 只读数据底座**（P0 已于 2026-12-10 验收通过）。安装见 `docs/install/WINDOWS_INSTALL.md`。

## 目录

- `backend/`：中央服务代码（FastAPI + PostgreSQL），说明见 `backend/README.md`
- `docker-compose.yml`、`.env.example`：单机部署
- `scripts/secret_scan.py`：提交前密钥扫描
- `docs/install/`：安装步骤

- `docs/中台总开发指令_V2.0.md`：需求基线（总开发指令）
- `docs/planning/`：需求、架构、数据库设计、路线图、部署、安全、测试计划等设计文档（v0.1 草稿，待确认）
- `docs/research/`：平台接口能力调研

## 安全约定

本仓库**不存放**任何账号、密码、手机号、Cookie、appkey/secret、access_token 或钉钉 Webhook。店铺清单等含个人信息的资料只留在项目文件夹，不提交到这里。
