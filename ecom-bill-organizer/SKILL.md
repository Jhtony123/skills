---
name: ecom-bill-organizer
version: 1.0.4
display_name: "电商账单整理"
display_name_en: "Bill Organizer"
description_zh: "电商账单整理专项技能（纯本地、零外部依赖、零凭据）：将淘系/京东/抖音/拼多多/快手/视频号/小红书/有赞/好衣库/爱库存/唯品会 11 平台异构账单归一为统一口径，产出财务交付 Excel（透视+明细）、透视汇总与未匹配问题表，支持规则热修与批次体检。只需 Python≥3.10 与三个核心包，无需任何凭据。"
description_en: "E-commerce bill organizing skill (pure local, zero external dependencies, zero credentials): normalizes heterogeneous bills from 11 platforms (Taobao/Tmall, JD, Douyin, Pinduoduo, Kuaishou, WeChat Channels, Xiaohongshu, Youzan, Haoyiku, Aikucun, Vipshop) into a unified schema, and produces finance-ready Excel deliverables (pivot + detail sheets), cross-shop pivot summaries and unmatched-issue reports, with hot-fixable rules and batch verification. Requires only Python 3.10+ and three core packages; no credentials needed."
description: "电商账单整理专项技能（纯 Skill，零外部依赖、零凭据，zip 即分发）：11 平台异构账单归一为统一五元+分int（淘系/京东/抖音/拼多多/快手/视频号/小红书/有赞/好衣库/爱库存/唯品会）→ 财务交付 Excel（透视+明细）→ 透视汇总 → 未匹配问题表 issues_report → 规则热修 upsert_rule。店铺编码/名称为可选纯标签，不做任何反查。统一 CLI：python bill_cli.py <子命令>；长任务 job --id 轮询或 --sync 1 同步直跑。含 11 平台方法论文档、单批次体检 verify_batch、分发自检 dist_check。"
---

# 账单整理专项 · Skill 使用说明书

**技能**：`bill-organizer` · 本地单机 · v1.0.4（workbuddy 市场版：目录扁平化为两级结构，platforms/ 提升至技能根，功能与 v1.0.3 一致）
**定位**：多平台电商账单 → 统一口径 → 财务交付 Excel 的**纯本地整理工具**，面向多客户分发。
**形态**：无管理页、无 MCP 工具组、**无任何外部系统依赖、无任何凭据**——全部能力经统一 CLI，
AI 用 Bash 调用；规则/留痕/产物全文件态。人只提供账单文件路径与意图。

## 一、能力范围（先读）

| 能力 | 说明 |
|---|---|
| 11 平台账单归一 | 统一五元（订单编号/资金日期/业务类别/收款/退款）+ 分 int 金额，规则可热修 |
| 财务交付 Excel | 透视 + 平台明细 sheet，口径经真实账期逐分实证 |
| 货款层底稿 | bill_goods（业务类别=货款的行），供下游财务流程消费；本技能只整理不做对账 |
| 透视汇总 | bill_pivot_summary，跨店铺固定名覆盖，带对平门 |
| 问题闭环 | issues_report 未匹配映射问题表 → 财务定类 → upsert_rule 热修 → 重跑清零 |
| 质量核对 | precheck_source / preview_bill / verify_batch（文件态秒级体检） |
| 店铺标识 | **可选纯标签**：--shop_code / --shop_name 原样写入透视列与文件名，不做任何反查，不传留空 |

分类即口径：一行归错类别，轻则透视错报，重则货款层底稿失真影响下游流程。
**本技能不含**下游逐单对账、成本核算与任何外部系统对接（属客户专属场景，另行定制）。

## 二、10 分钟上手示例（Windows pwsh，逐条可复制）

```powershell
$py  = "python"                                     # 你的 python 可执行文件（≥3.10，装齐 requirements.txt；不在 PATH 则填绝对路径）
$cli = "<skill根>\bill_cli.py"                        # skill根 = 本 SKILL.md 所在目录
& $py $cli env_status                                 # ① 依赖就绪自检（缺包按 install_guidance 装）
& $py $cli get_settings                               # ② needs_setup=true → 问用户输出目录后：
& $py $cli save_settings --results_dir "D:\账单整理结果"
& $py $cli precheck_source --platform douyin --file_paths "D:\账单\抖音10月.zip"  # ③ 秒级表头/账期预校验
& $py $cli preview_bill --platform douyin --file_paths "D:\账单\抖音10月.zip"     # ④ 试跑不落盘（11平台全可用）
& $py $cli bill --platform douyin --period 2026-10 --file_paths "D:\账单\a.csv;D:\账单\b.csv" --shop_name "抖音_某店铺" --shop_code DY001
& $py $cli job --id <job_id>                          # ⑤ 隔几秒轮询终态；或直接加 --sync 1 同步直跑
& $py $cli verify_batch --period 2026-10 --platform douyin   # ⑥ 一键体检（见「跑完必做核对」）
& $py $cli issues_report --period 2026-10             # ⑦ 未匹配问题表 → 财务定类闭环
& $py $cli bill_pivot_summary --period 2026-10        # ⑧ 全店铺透视汇总（固定名覆盖）
```

- 输出恒为 JSON（ok/status/summary/data）；长任务立即返回 job_id，`jobs` 列最近作业，`cancel --id …` 取消。
- **`--sync 1` 同步直跑**：宿主沙箱回收分离子进程（job 恒 interrupted）时必用；批量驱动脚本逐店调用推荐。
- **pwsh JSON 参数坑**：`--extra_files '{"wechat":[…]}'` 在 PowerShell 5.1 传原生 exe 会被剥引号——
  复杂 JSON 优先拆 `--k v`，或外层双引号内层 `\"` 转义；解析失败先怀疑引号不是数据。
- 交付一律用批次目录内文件的**绝对路径**（返回 JSON 的 exported_files / batch_dir）。

## 三、术语速览

- **统一五元**：订单编号 / 资金日期 / 业务类别 / 收款 / 退款；金额全程「分」int，导出 Excel 才转元。
- **货款**：平台结算给商家的商品销售款（业务类别=货款）；是否货款必须由财务定类。
- **两条出口**：账单层（全部类别）→ 透视+明细交付；货款层 → bill_goods 底稿（京东等多源平台两者不等价，刻意分开）。
- **账期**：目录/参数用 `YYYY-MM`；交付 Excel 用中文标签 `2026年10月-2026年10月`（唯品会带日）。
  **只传 --period 即自动按该月起止过滤**（v1.0.2 修复：跨期文件不再混入当期；京东保留上月末窗口特例）；
  账期内 0 行的平台（抖音/视频号/小红书）导出空/全零簿，属合法状态不是失败。
- **批次收敛**：查询缺省只回最新批次；重跑覆盖同名目录，不要跨批次相加（会失真）。

## 四、首次使用与数据落位

1. `env_status`（只读自检）→ 缺包：宿主环境提供 `venv_install` 工具组时优先用它（该环境禁 Bash pip install）；
   其他环境（含独立机器）直接 `pip install -r requirements.txt`。核心三包 pandas/numpy/openpyxl；可选加速包全有回落。
   **本技能不需要任何凭据/环境变量密钥。**
2. `get_settings` → `needs_setup=true` 时**问用户**输出目录（绝对路径），`save_settings --results_dir "…"`
   落盘（校验可写；用户说用默认则跳过，每会话至多引导一次）。模板 `assets/settings.example.json`；
   恢复默认 `--results_dir ""`。
3. **店铺标识**：`--shop_code` / `--shop_name` 均为可选纯标签，原样进透视列与文件名；
   名称缺省回落编码，**两者都不传时文件名与批次目录自动省略店铺段**（不产生空段/多余分隔符，
   如 `京东_2026年09月-2026年09月_京东钱包整理.xlsx`）。**没有店铺映射表、没有任何反查**。
   京东提现类别识别不再依赖传店铺名：未传 `--shop_name` 时自动从钱包流水「账户名称」列
   派生关键字（只用于分类，不回填文件名标签）；传入则优先用传入值。

运行时目录：`BILL_DATA_DIR` → `DESKTOP_AGENT_HOME/data/skills/bill-organizer` → `~/.bill-organizer`。
结果根：`save_settings` 自定义，缺省 运行时目录/results。

| 数据 | 位置 |
|---|---|
| 解析规则 | `{skill}/rules/{platform}.json`（11 平台已全量种子，热修 upsert 单条即可；xhs 走 `component:{原始列名}` 组件列通道，如 运费实付/实退→运费） |
| 客户专属副字典 | akc `shop:{店铺ID}`=名称\|编码\|品牌；vip `brand:{品牌名}`、`vshop:{品牌}`=名称\|编码、`skubrand:{序号}:{前缀}`=品牌（**随包为空，须按客户 upsert_rule 配置**，未配置回落中性占位） |
| 留痕/作业 | `{runtime}/logs/jobs.jsonl`、`{runtime}/jobs/{id}.json` |
| 账单产物 | `{results}/{YYYY-MM}/账单整理/{批次}/`（交付 Excel + 底稿/manifest+bill_detail/bill_goods） |
| 汇总 | `{results}/{YYYY-MM}/汇总/账单整理透视汇总表.xlsx`（固定名直接覆盖） |
| 问题表 | `{results}/{YYYY-MM}/问题汇总/未匹配映射问题表.xlsx`（固定名覆盖；口径见 references/issues-report.md） |
| 设置/水位 | `{runtime}/settings.json`、`history_cleared.json` |

表格底稿扩展名由环境定（parquet/csv）：读一律 artifacts.read_detail()/read_goods()，**不要拼后缀**。
金额全程分 int，导出 Excel 才转元。

## 五、子命令速查

| 类别 | 子命令 | 关键参数 |
|---|---|---|
| 状态 | `capability_status` `env_status` `overview` `platforms` | — |
| 试跑 | `precheck_source` `preview_bill` | --platform --file_paths [--period]（precheck 秒级只读表头；preview 走完整 parse 口径，硬门生效） |
| 账单整理 | `bill` | --platform --period(或 --s_date --e_date) --file_paths [--shop_code --shop_name --extra_files --batch_id --sync 1] |
| 作业 | `job --id …` `jobs` `cancel --id …` `run --stage bill --json '{…}'` | 长任务通用 --sync 1 |
| 读数 | `bill_batches` `query_bill_rows` `query_job_log` | --period --platform --shop_code --batch_id --limit |
| **体检** | `verify_batch` | --batch_id 或 --period [--platform --shop_code]（文件态秒级，纯本地） |
| **问题表** | `issues_report` | --period [--platform --shop_code --batch_id --categories --sample_n --source_dirs "<原始账单根目录>"] |
| 未匹配轻量报告 | `unmatched_report` | --period [--categories --sample_n --export 0]；正式闭环首选 issues_report |
| 汇总 | `bill_pivot_summary` | --period [--platform --shop_code --bill_batch_id]（带对平门，不平降 partial；固定名覆盖） |
| 规则 | `query_rules` `upsert_rule` `delete_rule` | --platform --rule_kind --rule_key --rule_value [--note] |
| 设置/清理/安全 | `get_settings` `save_settings` / `clear_history --confirm yes` / `dist_check` | |

完整参数以 actions.py 函数签名为准（CLI 未知 --k v 自动收集）。

## 六、跑完必做核对清单（固定收尾，结果随交付汇报）

**「全绿」必须附带绿的范围**：哪些项验了、哪些 skip 要明说；FAIL 禁止静默；
差异先定位差额行给人类，**禁止调容差放行**。

- **bill 跑完**：① `job --id` 终态（partial/failed 先解释）；② `verify_batch --batch_id …`
  （行数/合计自洽、货款层勾稽、透视对平 100 倍探针）；③ `issues_report` 未匹配金额>0 → 定类闭环；
  ④ 抖音/小红书看 job notes ⚠️ 金额差异警告；京东确认商家结算款已替换（类别≈19，细则 bill-methodology）；
  ⑤ 无硬门平台（pdd/sph/youzan/xhs/akc/vip）按 bill-methodology §4.3 模板对原始收支合计。
- **汇总跑完**：① 返回 skipped/errors/mismatch/warnings **必须为空**才算全绿（非空已降 partial，
  列出未纳入批次）；② 同店多目录警告 → 与用户确认防双计；③ 汇总簿路径+合计随交付汇报。

## 七、核心纪律

1. **字典可热修，链序不可乱动**——备注关键字链顺序即口径，改序必跑基准回归；
2. **钱不能丢**——四硬门（京东E卡/淘系收支/快手净额/好衣库现金流）+汇总对平门，不平先定位差额行；
3. **新类别必须财务定类**，不许悄悄归「其他」。闭环四步：`issues_report` → 财务确认（是否货款必须明确）
   → `upsert_rule` 热修（淘系微信用 `wx_id:`/`wx_type:` 前缀键；备注话术类改码+回归）→ 重跑复查清零。
   细则 bill-methodology §4.2 + issues-report.md；
4. **biz_code 整表覆盖语义**——随包 rules 已全量种子，日常 upsert 单条即可；排除某编码把 value 改
   「未匹配」而不是停用（停用=踢出字典）。xhs 只有 component: 组件列通道生效；
5. **clear_history --confirm yes 只清运行时记录**（留痕+downloads+水位隐藏展示），
   **输出目录文件一个不删**；不要报「批次已删除」；
6. **批次收敛**——query 缺省只回最新批次；不要扫目录把多批次相加；
7. **分发新客户前**：`dist_check`（verdict=safe 才可分享）；客户专属副字典（akc shop:/vip brand:·vshop:·skubrand:）
   随包为空，须按该客户实际店铺/品牌 upsert_rule 配置后再跑对应平台；
8. 变更验收 = preview_bill + verify_batch + 对平模板 + 人类确认。

## 八、references 路由（按任务场景先读）

| 场景 | 先读 |
|---|---|
| 第一次跑/整理某平台账单 | bill-methodology §0-§1 + platform-{p}.md（数据源/口径/硬门/核对） |
| **客户首次运行失败/缺数据源** | 对应 platform 文档 **§0 首次运行必读**：淘系（官网导出缺「业务基础订单号/业务描述」→ 账单设置加字段 24 小时生效；先跑支付宝后补微信必须整体重跑）、京东（钱包无订单销售明细，须结合结算单含历史月份）、快手（资金账单是打包净额，区分明细须补订单流水）。AI 按 §0 引导用户补数据源，不要改码 |
| 解析报错/格式漂移 | bill-methodology §4 分诊 SOP（第 0 步表含首次运行三大高频坑）→ 对应 platform 文档漂移速查 |
| 未匹配定类 | **issues-report.md** + bill-methodology §4.2 |
| 透视汇总/对平门不平 | §六汇总节 + bill-methodology §4.3 + verify_batch 定位 |

11 平台文档：jd/taobao/douyin/pdd/kuaishou/sph/xhs/youzan/hyk/akc/vip
（每份含数据源→口径→硬门→交付物→漂移速查）。

## 九、分发

- 本技能零凭据、零客户数据：rules 内客户专属条目已清空（akc/vip 副字典），可直接 zip 分发；
- 分享前跑 `dist_check`（verdict=safe 才可分享；打包排除清单以 packaging_excludes 为准，
  剔除 `__pycache__/`、results/logs/jobs 等运行时残留）；
- 接收方只需 python≥3.10 + requirements.txt 三包，`env_status` 自检后即可用；
- 下游逐单对账/成本核算/外部系统对接属客户专属定制，不在本技能范围内。
