# SKILL_SPECIFICATION.md — Skill 标准草案（v0.1）

- 任务：P0-S-01 Skill 标准草案（manifest、Schema、权限、幂等、核验）。
- 依据：指令 §10（四层 Skill、声明项、标准包结构、SDK、外部资产导入）、§11、§15、§16。
- 状态：**草稿，待审批**。已有的 Codex/Qoder Skill 尚未拿到（Q-04），拿到后按 §8 盘点，再修订本标准。

## 1. 什么是 Skill

Skill 是中台里“一件可复用、可审计的事”：读一个页面、查一次 ERP、判断一个售后、跑一整套巡检。它不是一段随便跑的脚本：每个 Skill 都声明自己要什么输入、产出什么、需要什么权限、风险多高、怎么证明做成了。

### 1.1 四层（指令 §10）

| 层 | 说明 | 例子 | 能否直接产生外部动作 |
|---|---|---|---|
| L1 原子操作 | 一个最小动作 | 打开售后列表、读一页、截图、查旺店通售后单 | 读可以；写类原子操作必须挂在 A3 授权下 |
| L2 系统操作 | 在一个系统里完成一件事 | 读取拼多多某店全部待处理售后、拉取聚水潭某订单的全部售后单 | 同上 |
| L3 业务判断 | 用数据和规则给结论，**不执行** | 已发货仅退款是否可同意、是否混合发货、申诉资格评估 | 否（只输出建议） |
| L4 组合流程 | 编排多个 Skill | 拼多多每日维权申诉巡检、已发货仅退款全流程 | 由其中的写类步骤决定 |

## 2. Skill ID 与版本

- ID 格式：`{域}.{平台或系统}.{对象}.{动作}`，小写英文点分。例：`aftersale.pdd.list.read`、`erp.wdt.refund.query`、`judge.aftersale.shipped_refund_only`、`flow.pdd.appeal.daily_inspect`。
- 版本：语义化版本 `主.次.修订`。主版本变化 = 输入输出不兼容。
- 多版本共存：任务创建时锁定版本，运行中不换（指令 §16、AC-21）。

## 3. 标准包结构（指令 §10）

```
<skill_id>/
├─ manifest.yaml          必填：身份、层级、版本、风险、运行环境、触发、超时、重试、幂等、核验
├─ SKILL.md               必填：给人看的说明、前置条件、步骤、分支、已知限制
├─ workflow.yaml          L4 必填，L1–L3 可选：步骤编排
├─ config.schema.json     参数（可配置项）
├─ input.schema.json      输入
├─ output.schema.json     输出
├─ permissions.yaml       必填：需要的数据范围、动作等级、店铺范围
├─ dependencies.lock      依赖锁定
├─ src/                   代码
├─ adapters/              平台/页面适配（选择器、字段映射）
├─ tests/                 必填：单元测试 + 模拟数据测试
├─ examples/              示例输入输出（标记为演示数据）
├─ migrations/            需要建表时
└─ CHANGELOG.md
```

## 4. manifest.yaml 字段

```yaml
id: flow.pdd.appeal.daily_inspect
name: 拼多多每日维权申诉巡检
version: 0.1.0
layer: L4                      # L1 | L2 | L3 | L4
owner: 待定                    # 负责人（角色，不写手机号）
description: 每店每日检查维权申诉页面，记录机会与截止时间，生成人工任务
platforms: [pdd]
risk:
  action_level: A2             # A0 只读 | A1 分析 | A2 内部任务 | A3 外部动作 | A4 强制人工
  money_impact: none           # none | indirect | direct
  reversible: true
runtime:
  executor: worker_browser     # central | worker_browser | worker_api | cloud_worker | human
  needs_session: true          # 需要店铺浏览器会话
  session_scope: same_profile  # 依赖同一浏览器会话的步骤保持一致
  timeout_seconds: 600
  concurrency_per_shop: 1
trigger:
  - type: schedule             # schedule | event | condition | follow_up | manual | continuous
    default: "每日 09:00、15:00"  # 由配置覆盖
retry:
  max_attempts: 2
  backoff_seconds: 300
  retry_on: [network_error, page_timeout]   # 登录/验证码/页面变化不重试，转人工
idempotency:
  key_template: "{skill_id}:{shop_id}:{biz_date}:{slot}"
verification:
  required: true
  method: 页面重新读取 + 证据截图
evidence:
  - type: screenshot
    redact_pii: true
dependencies:
  skills: [aftersale.pdd.session.verify, aftersale.pdd.appeal_page.read]
compatibility:
  platform_page_version: 待调研
  min_worker_version: 0.1.0
demo_data: false
```

## 5. 输入输出 Schema 约定

- JSON Schema 2020-12。
- 输入必须带明确的 `platform`、`shop_id`、业务 ID（订单号/售后单号），不得只凭“当前页面”行动（指令 §12）。
- 输出统一外壳：

```json
{
  "status": "success | no_change | needs_human | failed | unknown",
  "summary": "一句话结论",
  "data": {},
  "evidence_ids": [],
  "missing": [],          // L3 判断缺哪些信息
  "reasons": [],          // L3 判断依据，必须引用数据或证据，不得编造（C-13）
  "next_actions": []      // 建议的后续任务
}
```

- `unknown` 专指“外部动作提交了但结果不明”，必须进入核验队列，不得重试（C-06）。

## 6. 权限（permissions.yaml）

```yaml
data_read: [aftersale_case, order, erp_document]   # 可读实体
data_write: [task, appeal_observation]             # 可写实体（只能写自己负责的）
pii: none                                          # none | masked | decrypt（decrypt 需单独审批）
shops: by_assignment                               # 只能处理分配给它的店铺
external_actions: []                               # 前期一律为空；A3 需列出动作、金额上限、频率
network: [platform_domain_of_shop]                 # 外部 Skill 隔离运行时的网络白名单
```

运行时由中央服务校验：用户权限 ∩ Skill 权限 ∩ 店铺分配 ∩ 终端授权 ∩ 动作等级开关，任一不满足即拒绝（指令 §14）。

## 7. 运行规则

1. **幂等**：同一幂等键在有效期内只产生一次执行；重复触发返回第一次的结果（AC-13）。
2. **身份核验**：需要会话的 Skill，第一步必须核验实际店铺与输入一致（C-07），否则 `failed` 并告警。
3. **外部动作**（A3，前期不开放）：执行前写 `operation_intent`；提交前再核验订单、售后、金额、动作；提交后重新读取确认；结果不明标 `unknown`。
4. **转人工条件**：数据缺失/冲突/过期、身份不明、登录或验证码、页面变化、超限（C-08）→ `needs_human`，并按 F-15.1 通知。
5. **单店隔离**：多店 Skill 拆成每店子任务，某店失败不影响其他店（F-21.1）。
6. **证据**：每次运行至少一条证据；截图默认打码个人信息。
7. **等待外部结果**：保存状态并释放 Worker，按计划时间唤醒（指令 §10）。

## 8. 外部 Skill 导入（Codex / Qoder 已有 Skill，指令 §10、F-29、F-30）

1. 收原件：整个文件夹打包，**导出前删掉密码、Cookie、密钥**；原件只读保存，记录来源（Codex/Qoder）、日期、许可证。
2. 静态检查：语言、依赖、是否硬编码凭证、是否访问外部网络、是否有自动提交/破解验证码等违规逻辑。
3. 选择处理方式：直接注册 / 适配封装（外面包一层 manifest 和输入输出）/ 外部调用（独立进程）/ 拆分组合 / 重构。
4. 在测试环境用演示数据跑通，再影子运行。
5. 未经审核不进生产（AC-22）。
盘点结果记入 SKILL_CATALOG.md “来源”列。

## 9. 生命周期与发布

`草稿 → 测试（演示数据） → 影子运行（真实数据，只判断不提交） → 人工确认 → 灰度（指定店铺/终端） → 正式 → 停用`

- 每次升级必须有 CHANGELOG、测试结果和审批人。
- 异常时暂停新版本，旧任务按原版本完成；回滚不撤销已发生的外部动作（AC-23）。

## 10. SDK 接口清单（F-31，代码阶段实现）

数据查询、ERP 查询、会话（获取/核验/释放档案锁）、配置读取、权限检查、任务（创建子任务/等待）、AI（后置）、消息通知、日志、证据保存、锁、异常上报、子 Skill 调用、进度上报。Skill 代码只能通过 SDK 访问这些能力，不直接连数据库或读密钥。
