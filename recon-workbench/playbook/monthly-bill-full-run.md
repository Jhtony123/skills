---
title: 月度全平台账单整理批量跑+收尾校验 SOP
tags: [bill, batch, verify, monthly, shop-code, feedback-fixes, full-chain, vip-multi-xun, issues-report]
updated: 2026-11-25T04:10:41Z
---

# 月度全平台账单整理（2026-10 实证，41 批次全成功）

## 流程
1. `env_status`/`get_settings`（needs_setup 时问用户输出目录）→ `shops` 确认编码。
2. Glob 原始账单根目录；按 `{平台}-OK/{账期-店名-编码}` 解析 shop_code（正则 `-([A-Z]+\d+…)$`）；
   淘系有「微信」子目录必须 extra_files.wechat 一起给；京东给店根目录（自动推上月末~月末）；
   唯品会给父目录自动三旬；爱库存不传 shop_code。
3. 每店先 `preview_bill` 预检（列头/行数/未匹配占比），再正式 `bill`。
   批量驱动：Write scripts/run_oct_bills.py（subprocess 直调 recon_cli.py，`--sync 1` 同步直跑）。
   ⚠️ 终态字符串是 **success**（不是 completed）；写结果 JSON 的路径必须静态字面量（run_py 安全门）。
   ⚠️ 长任务（VIP 三旬约 27~33 分钟）会触发 tool_runtime_budget，extend 等待即可（--sync 1 同进程，不会 interrupted）。
   ⚠️ 驱动断点续跑：启动查 bill_batches 已成功 (platform, shop_code) 跳过；重跑前把失败条目从结果 JSON 剔除。
   ⚠️ PowerShell 多命令用 `;` 分隔时 save_settings 的路径参数别把 `;` 吞进引号内（2026-11-25 实证：results_dir 带分号尾巴建出脏目录）；save_settings 与后续命令分两次 Bash 调用最稳。

## 汇总口径（2026-11-25 用户确认，v1.7.4+ 本地修改）
- **京东结算单整理簿（_京东账单整理.xlsx）= 参考簿，不纳入账单透视汇总**：
  summaries.bill_pivot_summary 对 jd 只取「京东钱包透视」进 parts+对平门（此前结算单透视进交付 parts 会双计）；
  参考簿记 informational unchecked（"仅作参考，不纳入汇总"），不降级终态。
- 京东 SKU 对账匹配层口径**维持现状**：结算单货款+钱包货款退款改判+E卡货款（platform-jd §6）。
- 回归：verify_summaries.py 41 项全过；JD001 2026-10 真实重跑汇总 20 行与钱包层分位一致。

## 与影刀基准比对：先核对「跑批时点的库状态」（2026-11-25 JD001 十月实证）
- **现象**：本地重跑十月 SKU 对账，店铺透视第二行（冲成本/冲发出商品）全 0，影刀基准有值。
- **根因不是代码**：影刀基准跑在十月回传**之前**（其「已匹配的巨益单号」sheet 即当次待回传清单，
  跑完后已写库）；本地重跑读到 历史=已对账 → 状态闸门拦截新分录 → 退款侧全部「成本不做处理」、
  补录也被排除 → 透视退款行归零。**这正是防重复记账的正确行为**。
- **核验方法（可复用）**：
  1. 本地 match_detail.csv 读 id 用 dtype=str（Excel 里 id 是 float64 丢精度，直接比交集恒 0 是假象）；
  2. 本地「已对账」id 集合 ∩ 影刀基准回传 sheet id 集合 → 全覆盖即证明是回传时序差异；
  3. 反事实重判：内存里把「已对账 & 对账周期=本账期」还原为未对账+清空处理意见（秒退/补录行保留），
     调 finalize_advice 重判 → JD001 实证 442 行/119929.16/65585.28/443 与影刀分位对平。
- **结论口径**：同账期在回传后重跑，透视退款行归零+回传 0 行=正常；不要改判定代码，
  严禁真实重置生产库 bill_state。

## 与影刀比对：同额并列行的分摊落位差异（2026-11-25 DY009 十月实证，57 元毛利差）
- **现象**：仅「账单结算口径毛利」差 57 元（影刀 490614.83 vs 本地 490671.83），其余全同。
- **根因**：订单 6929839761935858934 有两条出库行结算额**同为 999**、单笔货款 999 按「单行结算恰等于货款」
  规则只能落一行：影刀无 ORDER BY 取 ADB 自然返回首行（该次落 id…129，标准成本 426.9）；
  本地 ORDER BY id ASC 落 id…123（369.9）→ 标准成本差 57 → 毛利差 57。
  全表 12 个 id 分摊落位翻转，但其余 5 对并列行成本相同，无金额影响；总标准成本两边相等（544407.44）。
- **关键实验**：同一 SQL 无 ORDER BY 连查 3 次，ADB 返回顺序**各不相同**——影刀该落位本身不可复现，
  重跑一次可能又变。本地确定性排序（matching._stable_sort_oms + db.fetch_oms_rows ORDER BY id ASC）
  是既有可审计性改进（2026-08 DY023 同源案例），**保留，不对齐影刀**。
- **排查 SOP**：毛利差 → 按 id 对齐两份收款匹配 → 找 alloc 落位翻转的行 → 看是否同额并列
  （settle 相同）→ 若是，属排序口径差异而非算错；向用户报「合计不变、仅 SKU 归属不同、影刀自身不可复现」。
- ⚠️ oms_matched.csv 只有 id/账单周期/数量 三列（回传底稿），不能当 OMS 原始行序证据；
  验自然顺序须 adb_cursor 直查（列名用 order_code/settlement_amount，不是 trade_no/settle_amount）。

## B6 口径特例（v1.6 已修检查器，2026-11-20 workbuddy 反馈）
- **京东双簿**：B6 只取「京东钱包透视」对 bill_detail（钱包层），结算单透视不再叠加。basis=wallet_pivot_only。
- **XHS/HYK 退款净额 vs 毛额**：透视=净额 abs，明细=逐行 abs 毛额；
  B6 验「毛额−净额=2×冲正金额（非负偶数分）」不变量。**交付透视口径保持影刀基准不动**。
- 同类口径必须同步到 summaries.py 对平门（v1.7.2 已同步）——检查器与汇总门两处口径漂移会误报。

## v1.6 小样本边界修复（workbuddy 反馈移植，回归 verify_feedback_fixes.py 12 项）
- 快手订单流水 xlsx：组件展开行补空 trace 列（否则 int(NaN) 崩，KS001 实证）；
- base source_row 判空加固（nan/NaT/<NA>/None 字符串降级 None 不崩）；
- 淘系微信单行「提现」：全 None map 强制 object dtype（TB002 实证）。
- 教训：**分发反馈的修复在接收方用户目录，不会自动回流**——收到修复报告必须逐项核对
  本地 SSOT 是否已有同等修复，缺失的移植+补回归，再重新打包分发。

## 店铺编码核验（B5.5）
- bill 终态 shop_verify：query_failed（缺 mysql-connector-python）→ 装驱动后重跑或人工确认；
  找不到/多店混入/ADB 不可用→⚠️ 报警保留原值，**必须先人工核对再跑 match**（否则 SKU 对账全空）。
- vip/akc（B2B 多店一簿）跳过核验——店铺由品牌/店铺ID行级反推，文件夹编码本就不参与。
- 收尾必查 job notes / manifest.notes 里的「店铺编码」条目并向用户汇报（纠正的报旧码→新码）。
- 回归：scripts/verify_shop_code.py（全 mock 14 项零连库）；真实冒烟需 mysql-connector-python。

## 未匹配闭环
新类型 → issues_report 未匹配映射问题表发财务定类 → upsert_rule → 重跑该店 → verify_batch 确认清零。
2026-10 实证：SPH「保证金账户充值」经财务定类归「保证金」（非货款），rules/sph.json 已含种子。

## 重跑已对账账期（2026-11-25 JD001/DY009 实证）
- OMS 状态闸门生效：早前已回传「已对账」的单据，重跑 match 时 writeback_rows 只含新单据；
  退款侧历史=已对账的行第一段判定拦截 → 「成本不做处理」属正常（详见时点核验节）。
- verify_batch --stage match 用 `--period --platform --shop_code` 定位（sku 批次目录名不含 match job id，
  直接 --batch_id match-xxx 会报「找不到批次」）。
