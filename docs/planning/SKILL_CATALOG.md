# SKILL_CATALOG.md — Skill 目录（骨架 v0.1）

- 依据：指令 §10“首批候选 Skill 目录”；SKILL_SPECIFICATION.md；API 矩阵 §5（只能半自动的环节）。
- 状态：**候选清单**。按指令要求“按真实调研确定细节，不一次开发全部”。阶段列为【猜测】，对应 ROADMAP。
- 来源列：新建 / Codex 原有 / Qoder 原有（Q-04 盘点后填）。

| Skill ID | 名称 | 层 | 等级 | 执行方 | 阶段 | 来源 | 状态 |
|---|---|---|---|---|---|---|---|
| `session.edge.verify_shop` | 核验档案当前登录店铺 | L1 | A0 | 浏览器 Worker | P1 | 新建 | 候选 |
| `session.edge.detect_login_required` | 识别登录失效/验证码/扫码 | L1 | A0 | 浏览器 Worker | P1 | 新建 | 候选 |
| `aftersale.pdd.list.read` | 读取拼多多售后列表 | L2 | A0 | 浏览器 Worker | P1 | 待盘点 | 候选 |
| `aftersale.pdd.detail.read` | 读取拼多多售后详情 | L2 | A0 | 浏览器 Worker | P1 | 待盘点 | 候选 |
| `aftersale.{平台}.export.import` | 导入平台原生导出文件 | L2 | A0 | 中央 | P1 | 新建 | 候选 |
| `erp.wdt.refund.query` | 旺店通售后单只读同步 | L2 | A0 | 中央/API Worker | P1 | 新建 | 候选 |
| `erp.jst.refund.query` | 聚水潭售后单只读同步（分销方、供应商方） | L2 | A0 | 中央/API Worker | P1 | 新建 | 候选 |
| `link.order.erp` | 订单与双 ERP 单据关联 | L3 | A1 | 中央 | P1 | 新建 | 候选 |
| `judge.case.completeness` | 案件数据完整性检查 | L3 | A1 | 中央 | P1 | 新建 | 候选 |
| `notify.dingtalk.escalate` | 钉钉群通知与 30 分钟升级 | L2 | A2 | 中央 | P1 | 新建 | 候选 |
| `appeal.pdd.page.read` | 读取拼多多维权申诉页面 | L2 | A0 | 浏览器 Worker | P1–P2 | 新建 | 候选 |
| `flow.pdd.appeal.daily_inspect` | 拼多多每日维权申诉巡检（出任务，不提交） | L4 | A2 | 组合 | P2 | 新建 | 设计已出 |
| `judge.aftersale.shipped_refund_only` | 已发货仅退款判断（只判断） | L3 | A1 | 中央 | P2 | 待盘点 | 候选 |
| `judge.aftersale.{其余七类}` | 未发货仅退款、签收仅退款、退货退款、部分退款、换货、补发、重复售后 | L3 | A1 | 中央 | P2 | 待盘点 | 候选 |
| `judge.shipment.mixed` | 混合发货/多包裹/部分售后识别 | L3 | A1 | 中央 | P2 | 新建 | 候选 |
| `judge.logistics.exception` | 物流异常识别 | L3 | A1 | 中央 | P2 | 新建 | 候选 |
| `judge.erp.voided_doc` | 作废单据异常 | L3 | A1 | 中央 | P2 | 新建 | 候选 |
| `aftersale.{平台}.remark_flag.read` | 备注与插旗读取 | L2 | A0 | 浏览器 Worker | P2 | 新建 | 候选 |
| `aftersale.{平台}.chat.read` | 聊天记录读取 | L2 | A0 | 浏览器 Worker | P2 | 新建 | 候选（需调研 R4） |
| `aftersale.case.deadline_watch` | 售后超时/截止提醒 | L3 | A2 | 中央 | P2 | 新建 | 候选 |
| `supplier.refund.overdue` | 供应商签收未退款与逾期升级 | L3 | A2 | 中央 | P4 | 新建 | 候选 |
| `message.import.task_extract` | 群消息导入与任务/承诺提取 | L3 | A2 | 中央 | P1 原型 | 新建 | 候选 |
| `finance.case.close_check` | 资金结案核验 | L3 | A1 | 中央 | P4 | 新建 | 候选 |
| `report.daily.risk` | 每日风险报告 | L3 | A1 | 中央 | P2 | 新建 | 候选 |
| 各平台写操作（同意/拒绝/申诉/拦截） | — | L1/L2 | A3 | — | P3 以后 | — | **未授权，不开发** |
