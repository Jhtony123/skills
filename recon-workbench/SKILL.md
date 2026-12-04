---
name: recon-workbench
description: "电商财务月度对账工作台（纯 Skill，零本地数据库、零宿主依赖，zip 即分发）：账单整理（11 平台归一+规则热修）→ 货款 SKU 对账（巨益 OMS 逐单匹配+分摊+五类财务判断）→ 成本匹配（不含税回填+毛利）→ 透视汇总（固定名覆盖）→ 问题汇总 issues_report（未匹配映射问题表+缺成本产品清单）→ 数据库/氚云回传（缺省 dry-run，真实写须 --dry_run 0+用户确认；氚云支持 bridge 桥接免本地密钥）。唯品会人工导入表 make_vip_import。统一 CLI：python recon_cli.py <子命令>；长任务 job --id 轮询。含方法论 references、单批次体检 verify_batch、环境/分发自检。"
---

# 对账工作台 · Skill 使用说明书

**技能**：`recon-workbench` · 本地单机 · v1.7.4
**承接**：影刀 RPA「资金账单匹配sku对账」→ recon_workbench 插件 → 本 skill（口径逐位对齐影刀基准）
**形态**：无管理页、无 MCP 工具组、**无本地 SQLite**——全部能力经统一 CLI，AI 用 Bash 调用；
店铺映射/规则/留痕/产物全文件态。人只提供数据源路径与意图。

## 一、五步业务流程（主线，每步=目的+命令+先读哪份）

对账的本质：**钱（平台账单）和货（OMS 出入库单）互相追认**，让财务能按款号核算毛利、
按单据出成本分录，且下月不重复记账。

| 步 | 目的（为什么） | 命令 | 实施前先读 |
|---|---|---|---|
| 1 账单整理 | 11 平台异构账单归一为统一五元+分int；**分类即口径**——货款行喂 SKU 对账，全量行供财务透视/氚云 | `bill --platform … --period … --file_paths …` | bill-methodology §0-§1 + platform-{p}.md |
| 2 SKU对账 | 每笔货款找到对应货物单据（向前取 6 个月防结算滞后），分摊到 SKU，给五类财务判断 | `match --period … --platform …` | **sku-match-methodology 全文（业务 SSOT）** |
| 3 成本匹配 | 标准成本（估）换财务当月实际成本（不含税），毛利才是可入账口径 | `cost --period … [--cost_file …]` | cost-match-methodology §0-§2+§5b/5c |
| 4 透视合并 | bill_pivot=资金视角给财务；sku_pivot=货品毛利视角 | `bill_pivot_summary` / `sku_pivot_summary --period …` | 本文件「跑完必做核对」 |
| 5 回传/氚云 | 已匹配单据写 `bill_state=已对账`——下月防重复记账的状态闸门；氚云=资金账单入账 | `writeback` / `chuanyun --period …`（缺省 dry-run） | sku-match §5.4 + ops-security-env |

**批次三态状态机**：match 产出→`sku匹配/未匹配成本/`；cost 全成功→迁移`已匹配成本/`
（VIP 全旬成功才迁移）；writeback 真实成功→迁移`已回传数据库/`；失败留守。dry-run 不迁移。
回传只依赖 SKU 对账产物（不要求先 cost），但月度流程建议 cost 后统一回传。

## 二、10 分钟全链路示例（Windows pwsh，逐条可复制）

```powershell
$py  = "D:\DesktopAgent\runtime\python\python.exe"   # 独立机器换成你的 python（≥3.10，装齐 requirements.txt）
$cli = "<skill根>\recon_cli.py"                       # skill根 = 本 SKILL.md 所在目录
& $py $cli env_status                                 # ① 依赖/凭据就绪矩阵（缺包按 install_guidance 装）
& $py $cli get_settings                               # ② needs_setup=true → 问用户输出目录后：
& $py $cli save_settings --results_dir "D:\财务对账结果"
& $py $cli preview_bill --platform douyin --file_paths "D:\账单\抖音10月.zip"   # ③ 试跑不落盘（11平台全可用）
& $py $cli bill --platform douyin --period 2026-10 --file_paths "D:\账单\a.csv;D:\账单\b.csv"  # ④ 多文件用分号
& $py $cli job --id <job_id>                          # ⑤ 隔几秒轮询终态，不要同轮死等
& $py $cli verify_batch --period 2026-10 --platform douyin   # ⑥ 一键体检（见「跑完必做核对」）
& $py $cli issues_report --period 2026-10             # ⑦ 问题汇总：未匹配映射+缺成本 → 财务定类/补价闭环
& $py $cli match --period 2026-10 --platform douyin   # ⑧ SKU对账（需 RECON_ADB_* 凭据）
& $py $cli cost --period 2026-10                      # ⑨ 成本匹配（缺省找 结果根/2026-10/物料成本_202610.xlsx）
& $py $cli bill_pivot_summary --period 2026-10        # ⑩ 两类透视合并
& $py $cli sku_pivot_summary --period 2026-10
& $py $cli writeback --period 2026-10                 # ⑪ dry-run 预检（真实写须用户确认后 --dry_run 0）
& $py $cli chuanyun --period 2026-10                  # ⑫ 同上
```

- 输出恒为 JSON（ok/status/summary/data）；长任务立即返回 job_id，`jobs` 列最近作业，`cancel --id …` 取消。
- **`--sync 1` 同步直跑**（2026-11-20 workbuddy 分发反馈）：宿主沙箱会回收分离子进程
  （job 恒 interrupted、拿不到终态）时，bill/match/cost 等加 `--sync 1` 在当前进程
  同步执行并直接返回终态 JSON，不起 worker。批量驱动脚本逐店调用推荐用它。
- **pwsh JSON 参数坑**：`--extra_files '{"wechat":[…]}'` 在 PowerShell 5.1 传原生 exe 会被剥引号——
  复杂 JSON 优先拆成 `--k v`，或外层双引号内层 `\"` 转义；解析失败先怀疑引号不是数据。
- `run --stage full` 占位 deferred（真实写外部系统不能静默全链路）——deferred 不是成功。
- 返回 JSON 的 `downloads[].url` 为插件时代遗留字段（skill 下不可访问）；**交付一律用批次目录原文件绝对路径**。

## 三、术语速览（首次出现即定义）

- **货款**：平台结算给商家的商品销售款（业务类别=货款），SKU 对账的唯一输入类别；是否货款必须由财务定类。
- **分摊**：一笔订单货款按结算金额分到各 SKU 行（四级策略：直分/单行/子集DP/比例+末行补差），分摊前后总额恒等（0 分硬门）。
- **秒退**：收款与退款金额**完全相等**的订单（钱收了又全退，货可能没发）；部分退款不判秒退。收款侧即秒收侧，无独立「秒收」标记。
- **五类财务判断**：结转成本/冲成本/冲发出商品/成本不做处理 四种标签 + 「发出商品」挂账状态（货已发钱未到，不是分录标签）。会计语义见 sku-match §0。
- **账期**：目录/参数用 `YYYY-MM`；回传与明细用中文标签 `2026年10月-2026年10月`（VIP 带日 `2026年0801-2026年0810`）。
- **批次三态**：见第一节状态机。查询必须收敛单批次（重跑覆盖同名目录；跨批次相加会失真——DY014 教训）。

## 四、税口径红线（SKU对账/成本匹配前必读）

- 货款/结算金额=**含税**；DB 标准成本（吊牌体系）=**含税**；财务成本表「单价」=**不含税** SPU 单价。
- SKU 阶段毛利=含税收入−含税标准成本（配对不除税）；cost 阶段毛利=收入/1.13−不含税发货成本
  （**/1.13 只除收入侧**；税率 1.13 固定常量，财务特殊说明才改）。
- ⚠️ **含税收入与不含税成本严禁混算**（毛利虚高≈13%）。`--include_tax 1` 仅当成本表含
  「含税单价」列时用（缺列直接报错不回落）；财务给含税表**优先转换成不含税固定格式**。
  换表 SOP 与汇报义务详见 cost-match-methodology §5c。

## 五、首次使用与数据落位

1. `env_status`（只读自检）→ 缺包：Desktop 环境调宿主 `venv_install`（**禁 Bash pip install**）；
   独立机器按 requirements.txt。依赖 SSOT=core/envcheck.py（核心 pandas/numpy/openpyxl；
   条件 mysql-connector-python/requests 只影响真实取数/推送；可选加速包有回落）。
2. `get_settings` → `needs_setup=true` 时**问用户**输出目录（绝对路径），`save_settings --results_dir "…"`
   落盘（校验可写；用户说用默认则跳过，每会话至多引导一次）。模板 `assets/settings.example.json`；
   恢复默认 `--results_dir ""`。改路径只影响新产物，旧批次不迁移。
3. **凭据只走环境变量**：RECON_ADB_HOST/PORT/USER/PASSWORD/DATABASE（巨益）、
   RECON_H3_ENGINE_CODE/RECON_H3_ENGINE_SECRET（氚云，仅 --transport direct 需要）。
   进程环境→HKCU 注册表兜底，配完即用。账单整理不需要数据库；db_status 未连通是引导态。
   **禁止把口令写进代码/回复/作业结果**。
   首次安装/换凭据的逐条 CMD 教程与坑位见 **references/setup-install.md**；
   最快路径=对 AI 说「帮我检查对账环境」。
4. **氚云桥接**：`chuanyun --transport bridge` 免本地氚云密钥（飞书扫码身份，前提 yxds-cli
   auth live_ok）；dry-run 也走服务端只读预检。细节与失败语义见 **references/chuanyun-transport.md**。

运行时目录：`RECON_DATA_DIR` → `DESKTOP_AGENT_HOME/data/skills/recon-workbench` → `~/.recon-workbench`。
结果根：`save_settings` 自定义，缺省 运行时目录/results。

| 数据 | 位置 |
|---|---|
| 店铺映射 | `{runtime}/shops.json`（首次自动初始化：旧 plugin.db 只读迁移→assets/OMS店铺.xlsx 种子→空表；更新用 `load_shop_file`，不改 assets） |
| 随包静态 | `{skill}/assets/`：店铺种子；物料成本_202610.xlsx **样例**（cost 兜底查找顺序：显式 --cost_file→结果根/{YYYY-MM}/物料成本_YYYYMM.xlsx→样例；**样例兜底强制 partial+⚠️ 不可入账**） |
| 解析规则 | `{skill}/rules/{platform}.json`（10 平台已全量种子，热修 upsert 单条即可；**xhs 规则不生效需改码**） |
| 留痕/作业 | `{runtime}/logs/jobs.jsonl`、`{runtime}/jobs/{id}.json` |
| 账单产物 | `{results}/{YYYY-MM}/账单整理/{批次}/`（交付 Excel + 底稿/manifest+bill_detail/bill_goods） |
| SKU/成本/回传 | `{results}/{YYYY-MM}/sku匹配/{三态}/{批次}/`；氚云成功→批次内 氚云导入成功/ |
| 汇总 | `{results}/{YYYY-MM}/汇总/`（两张透视汇总表**固定文件名直接覆盖**，v1.7.3 起不留历史版本） |
| 问题汇总 | `{results}/{YYYY-MM}/问题汇总/`（issues_report：未匹配映射问题表 + 缺成本产品清单 + 未匹配类型报告，固定名覆盖；口径见 references/issues-report.md） |
| 设置/水位 | `{runtime}/settings.json`、`history_cleared.json` |

表格底稿扩展名由环境定（parquet/csv）：读一律 artifacts.read_detail()/read_goods()，**不要拼后缀**。
bill_detail（账单层）与 bill_goods（货款输入）刻意分开：京东等多源平台两者不等价。
金额全程分 int，导出 Excel 才转元。`core/repo.py` 硬闸门拒绝任何本地 SQL 落库。

## 六、子命令速查

| 类别 | 子命令 | 关键参数 |
|---|---|---|
| 状态 | `capability_status` `env_status` `overview` `data_status` `db_status` `platforms` | — |
| 试跑 | `precheck_source` `preview_bill` | --platform --file_paths [--period]（precheck：秒级只读表头/账期四层预校验，error 不发 bill；bill 内部也自动跑）；preview_bill [--limit] 走完整 parse 口径，硬门生效 |
| 账单整理 | `bill` | --platform --period(或 --s_date --e_date) --file_paths [--shop_code --extra_files] |
| SKU对账 | `match` | --bill_batch_id 或 --period --platform [--shop_code --lookback_months] |
| 成本匹配 | `cost` | --period [--cost_file --bill_batch_id --include_tax 1] |
| 回传/氚云 | `writeback` `chuanyun` | --period [--dry_run 0]（缺省 1=预检）；chuanyun 另支持 --transport direct\|bridge（缺省 direct；bridge 免本地氚云密钥，见 chuanyun-transport.md） |
| 作业 | `job --id …` `jobs` `cancel --id …` `run --stage … --json '{…}'` | 长任务通用 --sync 1 同步直跑 |
| 读数 | `bill_batches` `query_bill_rows` `sku_batches` `query_job_log` | --period --platform --shop_code --batch_id --limit；sku_batches 缺省只列前两态，`--state 已回传数据库` 看已回传 |
| **体检** | `verify_batch` | --batch_id 或 --period [--platform --shop_code --stage bill\|match\|cost\|all]（文件态秒级，不连库） |
| **问题汇总** | `issues_report` | --period [--platform --shop_code --batch_id --categories --sample_n --source_dirs "<原始账单根目录>"]；{账期}/问题汇总/ 两张固定名表（未匹配映射问题表+缺成本产品清单），口径见 references/issues-report.md |
| 未匹配轻量报告 | `unmatched_report` | --period [--platform --shop_code --batch_id --categories --sample_n --export 0]；聚合+样例，导出 问题汇总/未匹配类型报告.xlsx（固定名）；正式闭环首选 issues_report |
| 汇总 | `bill_pivot_summary` `sku_pivot_summary` | --period [--state --platform --shop_code --bill_batch_id]（带对平门，不平降 partial；固定名覆盖见 §五） |
| 店铺/规则 | `shops` `load_shop_file` / `query_rules` `upsert_rule` `delete_rule` | --file_path [--version] / --platform --rule_kind --rule_key --rule_value [--note] |
| 设置/清理/安全 | `get_settings` `save_settings` / `clear_history --confirm yes` / `dist_check` | |

完整参数以 actions.py 函数签名为准（CLI 未知 --k v 自动收集）；
参数分工：读数/体检/报告类用 --batch_id，阶段定位用 --bill_batch_id；
店铺名称由店铺映射决定（load_shop_file 维护），--shop_name 传入会被显式提示忽略。

## 七、跑完必做核对清单（固定收尾，结果随交付汇报）

**「全绿」必须附带绿的范围**：哪些项命令验了、哪些跳过（skip）要明说；FAIL 禁止静默；
差异先定位差额行给人类，**禁止调容差放行**。（本节=单次跑完收尾；新账期开跑前例行检查见 bill-methodology §6。）

- **bill 跑完**：① `job --id` 终态（partial/failed 先解释）；② `verify_batch --batch_id … --stage bill`
  （行数/合计自洽、货款层勾稽、透视对平 100 倍探针）；③ `issues_report` 未匹配金额>0 → 定类闭环；
  ④ 抖音/小红书看 job notes ⚠️ 金额差异警告；京东确认商家结算款已替换（类别≈19，细则 bill-methodology）；
  ⑤ 无硬门平台（pdd/sph/youzan/xhs/akc/vip）按 bill-methodology §4.3 模板对原始收支合计；
  ⑥ **店铺编码核验**：notes 出现「店铺编码」⚠️（存疑/未核验/已纠正）必须向用户汇报——
  已纠正的说明旧码→新码；存疑的先人工核对再跑 match，否则 SKU 对账会全空。细则 bill-methodology §1b。
- **match 跑完**：① `job --id` 看 matched/unmatched/diff_fen/秒退统计（instant_mismatch_orders>0 必查）；
  ② `verify_batch --stage match`（货款守恒=分摊守恒=bill_goods、秒退两侧一致、处理意见分布、
  毛利率非全空假绿探针）；③ **不要从店铺/款号透视的处理意见列统计五类分布**（那是写死展示标签，用明细）。
- **cost 跑完**：① `verify_batch --stage cost`（五列守恒+缺失敞口）；② **必须汇报** missing_styles 清单
  （或 issues_report 缺成本产品清单）、缺失行数与敞口金额、failed_batches、cost_source
  （assets_sample → 明示不可入账）；③ 缺失清单未清零不出毛利结论。
- **汇总跑完**：① 返回 skipped/errors/mismatch/warnings **必须为空**才算全绿（非空已降 partial，
  列出未纳入批次）；② 同店多目录警告 → 与用户确认防双计；③ 汇总簿路径+合计随交付汇报。

## 八、核心纪律

1. **字典可热修，链序不可乱动**——NOTE_RULES 顺序即口径，改序必跑基准回归；
2. **钱不能丢**——四硬门（京东E卡/淘系收支/快手净额/好衣库现金流）+分摊 0 分门+汇总对平门，不平先定位差额行；
3. **新类别必须财务定类**，不许悄悄归「其他」。闭环四步：**首选 `issues_report`**（未匹配映射问题表：
   聚合+原始字段回查+平台映射机制提示，发财务定类；轻量聚合可用 unmatched_report）
   → 财务确认（是否货款必须明确）→ `upsert_rule` 热修（淘系微信用 `wx_id:`/`wx_type:` 前缀键；
   备注话术类改码+回归）→ 重跑复查清零。细则 bill-methodology §4.2 + issues-report.md；
4. **biz_code 整表覆盖语义**——随包 rules 已全量种子，日常 upsert 单条即可；排除某编码把 value 改
   「未匹配」而不是停用（停用=踢出字典）。xhs 规则不生效；
5. **真实写外部系统**（writeback/chuanyun）缺省 dry-run，须用户明确确认后显式 `--dry_run 0`；
6. **clear_history --confirm yes 只清运行时记录**（留痕+downloads+水位隐藏展示），
   **输出目录文件一个不删**；不要报「批次已删除」；删文件是另行确认的文件管理操作；
7. **批次收敛**——query 缺省只回最新批次；不要扫目录把多批次相加（重跑叠加失真）；
8. 变更验收 = 基准回归（全部数值列防假绿）+ preview_bill + verify_batch + 人类确认。

纪律 SSOT=本节；cli_contract.yaml reject_message 为宿主护栏摘录，改动须两处同步。

## 九、references 路由（按任务场景先读，异常再查分诊）

| 场景 | 先读 |
|---|---|
| 第一次跑/整理某平台账单 | bill-methodology §0-§1（zip/命名/目的）+ platform-{p}.md（数据源/口径/硬门/核对） |
| SKU对账实施 | sku-match-methodology 全文（五类判断/秒退/分摊/状态闭环 SSOT） |
| 成本匹配/换含税表 | cost-match-methodology §0-§2+§5b/5c |
| 解析报错/格式漂移 | bill-methodology §4 分诊 SOP → 对应 platform 文档漂移速查 |
| 未匹配定类/缺成本补价 | **issues-report.md**（两表口径 SSOT）+ bill-methodology §4.2 |
| 透视汇总/对平门不平 | §七汇总节 + bill-methodology §4.3 + verify_batch 定位 |
| 氚云 direct/bridge 细节 | chuanyun-transport.md（失败语义/幂等/auth 门禁） |
| 改 SQL/核对 OMS 列名 | adb-schema.md（三表真实列） |
| 环境/凭据/分发安全 | ops-security-env.md（含 dist_check 纪律）+ setup-install.md（CMD 教程） |
| 批量月度全平台跑/断点续跑 | **playbook/monthly-bill-full-run.md**（2026-10 41 批次全链路实证 SOP） |
| 改口径后回归/发布冒烟 | regression.md（随包回归清单+分发冒烟） |

11 平台文档：jd/taobao/douyin/pdd/kuaishou/sph/xhs/youzan/hyk/akc/vip（每份含数据源→口径→硬门→交付物→漂移速查→基准锚点）。

## 十、回归与分发

改口径必跑随包回归（清单见 **references/regression.md**，临时目录零碰真实数据）；
分发用户日常用 verify_batch 替代；真实账单基准回归留在插件仓库侧不随包。
分享前 `dist_check`（verdict=safe 才可分享；打包排除清单以 packaging_excludes 为准）。

**当前 v1.7.4**：发布前专家组终审修复（架构瘦身/文档对齐/CLI 契约/安全防线）。
版本历史与实证记录见 **references/changelog.md**。