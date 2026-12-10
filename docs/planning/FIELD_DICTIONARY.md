# FIELD_DICTIONARY.md — 字段字典（骨架 v0.1）

- 任务：P0-A-02（骨架）。实体和表见 DATABASE_DESIGN.md。
- 状态：**骨架**。接口字段来自 research/API_CAPABILITY_MATRIX.md §4（公开文档，未实测）；浏览器和导出字段要等逐页调研（PLATFORM_RESEARCH.md）后填。
- 敏感级别：S0 公开/内部；S1 业务敏感（金额、备注）；S2 个人信息（只进 pii_vault，默认不采）。
- 权威来源顺序：写在“来源优先级”列，从左到右优先；`>` 前面的来源有值时用它。

## 1. 售后案件 aftersale_case

| 标准字段 | 中文名 | 类型 | 敏感 | 来源优先级 | 拼多多 API | 淘宝/天猫 API | 旺店通 | 聚水潭 | 浏览器/导出 | 备注 |
|---|---|---|---|---|---|---|---|---|---|---|
| platform_case_no | 平台售后单号 | 文本 | S0 | 平台 API > 浏览器 > 导出 > ERP | `id` | `refund_id` | `raw_refund_nos` | 线上售后单号【推】 | 待调研 | 业务键 |
| platform_order_no | 平台订单号 | 文本 | S0 | 同上 | `order_sn` | `tid` | `src_tids` | 线上订单号【推】 | 待调研 | 关联键 |
| platform_sub_no | 子订单号 | 文本 | S0 | 同上 | — | `oid` | 明细 `oid` | — | 待调研 | 拼多多无子单号【推】 |
| case_type | 售后类型 | 枚举 | S0 | 平台 > 浏览器 > ERP | `after_sales_type` | 由 `has_good_return` 等推 | `type` | 类型 | 待调研 | 标准枚举见 §5 |
| platform_status_raw | 平台状态原值 | 文本 | S0 | 平台 API > 浏览器 > 导出 | `after_sales_status` | `status` | — | — | 待调研 | 不用 ERP 值填（C-02） |
| erp_platform_status_raw | ERP 记录的平台状态 | 文本 | S0 | ERP | — | — | `rr_status` | `shop_status`【推】 | — | 只作参考 |
| refund_amount | 申请退款金额 | 金额 | S1 | 平台 > 浏览器 > ERP | `refund_amount` | `refund_fee` | `refund_amount`（明细） | 退款金额 | 待调研 | |
| apply_reason | 申请原因 | 文本 | S1 | 平台 > 浏览器 | `after_sale_reason` | `reason` / `desc` | — | — | 待调研 | |
| return_waybill_no | 退货运单号 | 文本 | S0 | 平台 > ERP | `tracking_number` | `sid` | `return_logistics_no` | 退货快递单号 | 待调研 | |
| dispute_status | 介入/纠纷状态 | 枚举 | S0 | 平台 > 浏览器 | `dispute_refund_status` | `cs_status` | — | — | 待调研 | |
| deadline_at | 处理截止时间 | 时间 | S0 | 平台 > 浏览器 > 推算 | 无直接字段【推】 | `refund_remind_timeout` | — | — | 页面倒计时 | 推算须标记 |
| created_at_platform | 申请时间 | 时间 | S0 | 平台 > 浏览器 | `created_time` | `created` | — | — | 待调研 | |
| updated_at_platform | 平台更新时间 | 时间 | S0 | 平台 | `updated_time` | `modified` | `modified` | — | 多数页面无 | 增量游标 |
| web_only | 只能网页处理 | 布尔 | S0 | 平台 | — | `operation_contraint=refund_onweb` | — | — | — | 进人工队列 |

## 2. ERP 单据 erp_document / erp_line

| 标准字段 | 中文名 | 旺店通 | 聚水潭 | 备注 |
|---|---|---|---|---|
| erp_doc_no | ERP 单号 | `refund_no` | 售后单号 | |
| erp_status | ERP 状态 | `status`、`process_status` | 状态 | |
| stockin_status | 入库状态 | `stockin_status` | 实际收货【推】 | |
| platform_refund_amount | 平台退款金额 | `guarantee_refund_amount` | — | |
| offline_refund_amount | 线下退款金额 | `direct_refund_amount` | — | |
| actual_refund_amount | 实际退款金额 | `actual_refund_amount` | 退款单查询 | |
| intercept_reason | 拦截原因 | `bad_reason` | — | |
| fenxiao_ref | 分销单号/分销商 | `fenxiao_tid`、`fenxiao_nick_no` | 分销商来源 | 聚水潭区分 erp_role |
| line.spec_no | 商家编码 | `spec_no` | SKU | |
| line.refund_qty / stockin_qty | 退货数量 / 入库数量 | `refund_num` / `stockin_num` | 申请数量 / 实收数量 | |

## 3. 订单、包裹、运单

待调研后补：订单状态、插旗、卖家备注、包裹与明细对应、发货仓（自仓/代发）、运单状态、拦截状态、签收时间。

## 4. 申诉巡检

待拼多多维权申诉页面调研后补（见试点设计）：申诉机会类型、截止时间、批量申诉入口状态、单条资格项。

## 5. 标准枚举（草案）

| 枚举 | 值 |
|---|---|
| case_type | REFUND_UNSHIPPED（未发货仅退款）、REFUND_SHIPPED（已发货仅退款）、REFUND_SIGNED（签收后仅退款）、RETURN_REFUND（退货退款）、PARTIAL_REFUND（部分退款）、EXCHANGE（换货）、RESEND（补发）、OTHER |
| platform_status | PENDING_SELLER（待商家处理）、PENDING_BUYER_RETURN（待买家退货）、PENDING_SELLER_RECEIVE（待商家收货）、PLATFORM_INTERVENING（平台介入）、REFUNDED（已退款）、CLOSED（关闭）、REJECTED（已拒绝）、UNKNOWN（未映射，进异常队列） |
| source_type | PLATFORM_API、ERP_API、BROWSER_READ、EXPORT_FILE、MANUAL、MESSAGE_IMPORT |

每个平台原始状态到标准状态的映射表，调研后放在本文件 §6。未映射的状态一律 UNKNOWN 并转人工，不猜测。
