# 版本记要（changelog）

> 自 SKILL.md §十下沉（v1.7.4 渐进式披露终审）。新条目一律追加在本文件，禁止写回 SKILL.md 入口。
> 当前版本：**v1.7.4**（发布前专家组终审修复）。

## v1.7.4 发布前专家组终审修复（2026-11-20）

四路终审（渐进式披露架构/文档一致性/CLI 契约/信息安全）后修复：
- **架构**：SKILL.md 瘦身（版本记要/安装教程/回归清单/桥接细节/问题汇总口径下沉
  references/，入口只留路由）；frontmatter description 补 v1.7.x 触发词；playbook 接入 §九路由。
- **文档**：actions 汇总 docstring 时间戳残留改固定名；闭环入口统一首选 issues_report
  （bill-methodology §4.2 / SKILL 纪律3 / playbook 三处对齐）；ops-security-env 补 bridge
  免密钥事实与「bridge dry-run 需 auth」例外；precheck_source 补进子命令表；
  插件时代死引用清理（pipeline_dormant/recon_assist/SQLite规则表/管理页措辞）。
- **CLI**：recon_cli docstring 补 issues_report/verify_batch/unmatched_report/precheck_source/
  --sync/--transport/--state；--shop_name 显式提示忽略（不再静默吞参）；run.py params 补
  transport/batch_id；chuanyun dry-run note 区分 direct 零HTTP / bridge 服务端只读预检。
- **安全**：issues.py 原始账单字段加 PII 列脱敏防线（收货人/手机/地址等列值置[已脱敏]）；
  distcheck 运行时清单与打包排除补 bridge_args/；verify_assets_seed 去硬编码开发机路径。
- **口径统一**：unmatched_report 导出迁 问题汇总/未匹配类型报告.xlsx 固定名覆盖
  （与两张透视汇总表同口径；汇总/ 目录不再累积时间戳报告）。
- 红线未动：±0.01 勾稽容差、交付透视口径（影刀基准）、dry_run 双门。

## v1.7.3 汇总覆盖+问题汇总（2026-11-20 用户需求）

①两张透视汇总表改固定文件名直接覆盖（写前清本工具旧时间戳版本，用户手工文件不动）；
②新增 core/issues.py + CLI issues_report → {账期}/问题汇总/ 两张固定名表：
未匹配映射问题表（店铺+原始账单字段回查 source_file/source_row+平台读取参数，
--source_dirs 提升命中；附平台映射机制提示：天猫/淘宝=编码字典+备注关键字链+后处理细分
的组合规则，新科目须查原始 业务类型/业务描述/备注 找规律；含处理指引四步闭环）
+ 缺成本产品清单（按店铺×款号聚合产品信息，追加标准成本单价(含税,DB)与参考除税单价÷1.13
列——财务认可后可按除税值当实际成本补成本表；DB 无标准成本行明示须财务直接给价）。
2026-10 实测：未匹配 0 组（映射全覆盖）、缺成本 812 产品（507 个有含税标准成本，
除税逐行校验全对）；回归 verify_issues 26 全绿。

## v1.7.2 十月全链路实测修复（2026-11-20，bill→match→cost→双汇总→VIP导入表 41 批次实证）

①run_match 空 s/e 日期按账期自然月兜底（bill 只传 --period 时 38 店 minus_months('') 秒崩）；
②整月仅提现/费用无货款行 → match 可读 skipped 终态（DY017 实证，不再 DataSourceEmpty failed）；
③bill_pivot_summary 对平门与 checks.B6 口径对齐（京东钱包透视/hyk·xhs 净额vs毛额不变量；
淘系明细簿无透视记 unchecked 不降级）；④VIP 多旬同目录汇总漏前两旬修复：底稿多份旬
manifest 展开为逐旬子批次各自对平（2026-10 曾漏 52,318,470.15 元收款）。
回归 summaries 41/verify_batch 32/feedback 12/chuanyun 62 全绿；
汇总 VIP 三旬合计与 make_vip_import 勾稽一致。

## v1.7.1 唯品会人工导入助手（2026-11-20）

沉淀用户实操经验——唯品会 API 推送氚云一般不成功，须人工导入且只需三旬结果表的
sheet1（氚云导入模板）；新增 scripts/make_vip_import.py 一键把三旬 sheet1 合成一个
按旬命名的多 sheet「唯品会导入氚云_<年份>.xlsx」（表头硬校验+逐 sheet 金额合计，
零网络零凭据），知识点见 references/platform-vip.md §5；2026-10 真实三旬验证逐格一致。

## v1.7.0 氚云桥接 transport 接线（2026-11-20）

新增 core/chuanyun_bridge.py（ensure_auth 硬门禁 ok+live_verified / task submit
--type h3yun_tool_invoke / scope=recon_cy_{账期} / make_idempotency_key / push_via_bridge /
push_status_bridge），pipeline/actions/run.py/recon_cli 全链 --transport direct|bridge
（缺省 direct 原口径不变）。桥接免本地氚云密钥：飞书扫码身份+服务端密钥+幂等台账+
服务端金额勾稽（±0.01 硬校验）；dry-run 也走服务端预检（只读，decision=preview）；
pending/conflict/indeterminate 禁自动重推；轮询超时(300s)=indeterminate；
余额字段暂置 0（服务端余额工具二期）。回归 verify_bridge 26/26 全 mock +
真实桥接 dry-run 冒烟通过（2026-10 SPH005，服务端勾稽对齐）。
细节见 references/chuanyun-transport.md。

## v1.6.1 氚云文档对齐（2026-11-20）

清理插件时代死引用（docs 安全纪律→ops-security-env、MCP/UI 入口描述、
H3_SCHEMA_ERROR_PUSH 死常量、管理页注释）；当时标注桥接模式二期未接线
（历史状态，v1.7.0 已接线）。

## v1.6 workbuddy 分发反馈修复（2026-11-20）

①快手订单流水 xlsx 组件行补空 trace（KS001 int(NaN) 崩溃）；②base source_row 判空加固
（nan/NaT/<NA> 降级 None）；③淘系微信单行全 None map 强制 object dtype（TB002 .where 崩溃）；
④B6 检查器口径：京东双簿只取钱包透视、hyk/xhs 退款验净额abs vs 毛额不变量（交付口径不动）；
⑤start_recon --sync 1 同步直跑（宿主沙箱回收分离 worker → job 恒 interrupted 的环境）。

## v1.5 店铺编码核验

账单订单号反查 OMS 单据：缺失自动补/冲突以库为准自动纠正留痕/查不到·多店·ADB不可用
⚠️ 报警不静默；vip/akc B2B 多店一簿跳过；细则 bill-methodology §1b。

## v1.4 专家组全面审核修复

未匹配收款行处理意见错标结转成本 P0/include_tax 混算报错/preview_bill 全平台可用/
汇总对平门/verify_batch 体检/分侧守恒门/秒退两侧统计/11 平台溯源透传/
SKILL.md 五步主线重构/税口径红线/文档口径统一。

## v1.0–v1.3

v1.0 skill 化（零 SQLite/CLI 化）→ v1.1 assets 店铺/成本样例+规则热修闭环
→ v1.2 unmatched_report → v1.3 设置引导。