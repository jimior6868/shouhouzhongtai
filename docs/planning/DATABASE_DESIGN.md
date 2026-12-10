# DATABASE_DESIGN.md — 数据模型草案（v0.1）

- 任务：P0-A-02 数据模型草案。
- 依据：指令 §05（核心实体与同步要求）、§07、§08、§09、§11；ARCHITECTURE.md §5（连接器与字段来源）；拼多多申诉巡检试点设计（实体 inspection_run 等）。
- 状态：**草稿，待审批**。表名、字段为逻辑设计，建库时再定类型和索引细节。字段含义和各来源映射见 FIELD_DICTIONARY.md。
- 数据库：PostgreSQL（ADR-003、ADR-004）。

## 1. 设计原则

1. **事实不覆盖**：原始记录和字段观测只追加；当前值是“视图/派生列”，可以重算（C-12）。
2. **一对多都要能装下**：一订单多售后、多 ERP 单、多包裹、多供应商（§05）。
3. **确定性关联优先**：平台 + 店铺 + 订单号/子单号、ERP 来源单号、SKU、运单号；模糊关联放 `link_suggestion`，人工确认后才生效。
4. **平台状态与 ERP 状态分开存**（C-02）：案件上有 `platform_status`，ERP 单据上有自己的 `erp_status` 和“ERP 记录的平台状态” `erp_platform_status_raw`，不互相覆盖。
5. **个人信息隔离**（ADR-007）：业务表不存完整姓名、电话、地址。
6. **通用字段**：每张业务表都有 `id`（内部主键）、`created_at`、`updated_at`、`is_demo`（演示数据标记，C-04）；需要租户/主体隔离的表带 `subject_id`。
7. **自定义字段**：业务表带 `ext jsonb` 放自定义字段；核心字段受保护，不能被删除（F-27）。

## 2. 实体总览

```
platform ─< shop >─ subject
   shop ─< browser_profile >─ worker
   shop ─< order ─< order_item >─ sku
            order ─< aftersale_case ─< case_item >─ order_item
            order ─< erp_document ─< erp_line
            order ─< package ─< package_item ; package ─ waybill
   aftersale_case ─< receivable >─ supplier
   source_record ─< field_observation      （任何实体的任何字段）
   task ─< task_attempt ; skill ─< skill_version ─< skill_run ─< step_run
   operation_intent ; audit_log ; evidence ; notification ─< escalation
   inspection_run ─< appeal_item ─< appeal_observation / appeal_assessment
```

## 3. 表清单

### 3.1 主数据

| 表 | 用途 | 关键字段 | 唯一约束 |
|---|---|---|---|
| `platform` | 平台字典 | code（pdd/tmall/taobao/doudian/xhs/wxshop/tmcs）、name | code |
| `subject` | 经营主体 | name、类型（企业/个体）、备注 | name |
| `shop` | 店铺 | platform_id、subject_id、platform_shop_id（待补）、shop_name、internal_code（内部代号）、status、scope（首期/试点批次）、owner_team | (platform_id, platform_shop_id)；店铺 ID 未补前用 (platform_id, shop_name) |
| `shop_account_ref` | 店铺登录账号的**引用** | shop_id、role（主账号/子账号）、secret_ref（密钥管理里的名字）、verify_phone_label（如“售后手机”，不存号码） | — |
| `worker` | 执行终端 | name、机器标识、负责人、能力、CPU/内存、并发上限、版本、状态、last_heartbeat_at | name |
| `browser_profile` | Edge 档案 | shop_id、worker_id、profile_dir_label（不存完整路径中的用户名【猜测】）、session_state（待验证/有效/失效/需人工）、last_verified_at、lock_holder_task_id | (shop_id, worker_id) |
| `sku` | 商品 | outer_sku（商家编码）、名称、平台 SKU 映射（`sku_mapping` 子表） | outer_sku |
| `supplier` | 供应商 | 名称、聚水潭供销关系标识、联系人引用 | — |
| `user` / `role` / `permission` / `user_role` / `data_scope` | 身份与权限 | 手机号只存加密值或哈希 | — |

### 3.2 订单与售后

| 表 | 用途 | 关键字段 | 唯一约束 |
|---|---|---|---|
| `order` | 平台订单 | shop_id、platform_order_no、order_status、pay_amount、paid_at、buyer_ref（脱敏标识）、remark_seller、flag（插旗） | (shop_id, platform_order_no) |
| `order_item` | 子订单/明细 | order_id、platform_sub_no、sku_id、qty、price、amount | (order_id, platform_sub_no 或 sku+序号) |
| `aftersale_case` | 售后案件（CASE） | shop_id、order_id、platform_case_no、case_type（未发货仅退款/已发货仅退款/签收仅退款/退货退款/部分退款/换货/补发/…）、platform_status_raw、platform_status（标准）、refund_amount、apply_reason、return_waybill_no、dispute_status、deadline_at、priority、assignee、handling_state（待处理/处理中/人工接管/已关闭）、freshness_state | (shop_id, platform_case_no) |
| `case_item` | 案件涉及的明细 | case_id、order_item_id、qty、amount | — |
| `link_suggestion` | 模糊关联建议 | 左实体、右实体、依据、置信说明、确认人、确认时间 | — |

### 3.3 ERP、仓储、物流

| 表 | 用途 | 关键字段 | 唯一约束 |
|---|---|---|---|
| `erp_document` | ERP 单据（订单/售后/退款/换出） | erp_source（wdt/jst）、erp_role（**jst 下区分：我方作为分销方 / 我方作为供应商方**，Q-19）、doc_type、erp_doc_no、src_order_nos、erp_status、erp_platform_status_raw、stockin_status、amounts、from_type | (erp_source, erp_role, doc_type, erp_doc_no) |
| `erp_line` | ERP 明细 | erp_document_id、spec_no、qty、refund_qty、stockin_qty、amount | — |
| `package` | 包裹 | order_id、erp_document_id、warehouse（自仓/代发）、supplier_id、ship_at | — |
| `package_item` | 包裹内明细 | package_id、order_item_id、qty | — |
| `waybill` | 运单 | waybill_no、carrier、direction（发货/退货）、latest_status、intercept_state、signed_at | (carrier, waybill_no) |
| `waybill_event` | 物流轨迹（只追加） | waybill_id、event_time、event_text、source | — |

### 3.4 资金与供应商协同（后期，先留表）

| 表 | 用途 |
|---|---|
| `receivable` | 应收台账：case_id/order_id、supplier_id、应退金额、责任方、到期日、承诺日期、实收金额、差额、负责人、状态（结案以实际到账或财务核验为准） |
| `receivable_event` | 催促、承诺、到账记录 |
| `message` | 群消息（导入）：渠道、群、发送人标识（脱敏）、时间、内容摘要、保留期限 |
| `message_task_link` | 消息提取出的任务与订单关联 |

### 3.5 采集与来源（连接器层，ADR-005）

| 表 | 用途 | 关键字段 |
|---|---|---|
| `source_record` | 原始记录，只追加 | source_type（PLATFORM_API/ERP_API/BROWSER_READ/EXPORT_FILE/MANUAL/MESSAGE_IMPORT）、connector、connector_version、shop_id、data_type、business_key、payload jsonb（已去除个人信息）、collected_at、biz_updated_at、evidence_id、hash |
| `field_observation` | 字段级观测 | entity_type、entity_id、field、raw_value、std_value、source_record_id、observed_at |
| `field_conflict` | 冲突 | entity、field、各来源值、发现时间、处理人、结论 |
| `sync_cursor` | 增量游标 | shop_id、data_type、connector、cursor_value、window_start/end、updated_at |
| `sync_status` | 新鲜度 | shop_id、data_type、last_success_at、last_attempt_at、lag_seconds、coverage、last_error、stale_threshold |
| `import_batch` | 导出/人工导入批次 | 文件证据、模板版本、行数、成功/失败行、导入人 |

### 3.6 任务、Skill、执行（指令 §10、§11）

| 表 | 用途 | 关键字段 |
|---|---|---|
| `task` | 持久化任务 | task_key（唯一）、type、shop_id、skill_version_id、priority、scheduled_at、state（待领取/已租出/运行/等待外部/待核验/成功/失败/人工/取消）、lease_owner、lease_expires_at、attempts、max_attempts、parent_task_id、payload |
| `task_attempt` | 每次执行 | task_id、worker_id、started/ended、result、error、evidence |
| `lock` | 会话锁、订单/售后冲突锁 | lock_key、holder_task_id、expires_at |
| `schedule` | 每店每 Skill 计划 | shop_id、skill_id、触发方式、间隔/cron、时段模板、启用 |
| `skill` / `skill_version` | Skill 注册与版本 | skill_id（如 `pdd.appeal.inspect`）、layer、version、manifest、状态（草稿/测试/影子/灰度/正式/停用）、risk_level |
| `skill_run` / `step_run` | 运行记录 | 输入、输出、幂等键、状态、耗时、证据 |
| `operation_intent` | 外部动作意图（A3 用，前期空表） | intent_key、动作、目标、金额、预检结果、提交时间、核验结果、状态（已记录/已提交/已核验成功/结果未知/失败） |

### 3.7 治理

| 表 | 用途 |
|---|---|
| `evidence` | 证据：类型（截图/文件/快照/接口响应）、存储路径、哈希、大小、含个人信息标记、保留期限 |
| `audit_log` | 审计（只追加）：操作者（人/Worker/Skill）、时间、动作、对象、前值、后值、规则版本、证据、结果 |
| `notification` | 通知：渠道、群、内容摘要、@ 对象、发送结果 |
| `escalation` | 升级计划（F-15.1）：关联对象（案件/会话失效/任务）、首次通知时间、提醒次数、下次提醒时间、是否已处理、处理人 |
| `config_item` / `config_version` | 配置项与版本、作用范围、生效时间、作者 |
| `exception_item` | 异常队列：原因（冲突/过期/身份不明/登录/结果未知/页面变化/超限）、对象、处理状态 |
| `pii_vault` | 个人信息（加密），见 §4 |

### 3.8 拼多多维权申诉巡检（来自试点设计）

| 表 | 用途 |
|---|---|
| `inspection_run` | 每店每次巡检：开始/结束时间、结果（完成有机会/完成无机会/读取失败/会话失效）、证据 |
| `appeal_item` | 页面上的一条申诉机会或维权单：平台单号、类型、截止时间 |
| `appeal_observation` | 每次巡检看到的状态（只追加） |
| `appeal_assessment` | 资格与证据评估结果、缺失项、建议（不生成申诉理由，C-16） |

## 4. 个人信息处理（ADR-007）

- 业务表只存：订单号、售后单号、金额、状态、物流单号、手机号后 4 位等脱敏值。
- `pii_vault`：owner 实体、字段名、密文、加密密钥版本、采集来源、到期删除时间。只有被授权角色通过接口解密，解密记审计。
- 证据截图：入库前尽量打码；含个人信息的证据标记并设保留期限。
- 浏览器采集默认不读取收件人信息区域【猜测：调研时确认页面结构】。

## 5. 同步与新鲜度

- 增量：有更新时间的按时间窗口 + 重叠窗口；拼多多接口阶段窗口 ≤30 分钟（矩阵 §4.1）；旺店通查询跨度 ≤30 天、每接口 60 次/分（矩阵 §2.3）。
- 无更新时间（浏览器列表）：分页快照 + 按业务键去重 + 定期全量对账。
- 每店每数据类型在 `sync_status` 记录最后成功时间；工作台显示；超阈值标过期，禁止驱动高风险动作（C-09）。
- 历史排查走独立低优先级队列，不占紧急任务资源（AC-09）。

## 6. 容量粗估【猜测，实测后修正】

| 数据 | 估算依据 | 单机阶段一年量级 |
|---|---|---|
| 售后案件 | 20 店，按每店每天 10–50 单【猜测】 | 7 万–36 万行 |
| 原始记录 + 字段观测 | 每案件多次采集 × 数十字段 | 数百万行，需按月分区或定期归档 |
| 证据文件 | 每次浏览器读取 1–3 张截图，每张 100–300 KB | 每年数十到上百 GB，是硬盘的主要消耗 |

## 7. 待确认

- 店铺 ID（Q-07 后续）、主体名称（Q-25）。
- 聚水潭两种身份是否同一账号（Q-19），决定 `erp_role` 怎么取值。
- 历史 2.7 万单据的格式（Q-09），决定 `import_batch` 模板。
