---
title: 月度多平台账单批量整理与收尾核对（2026-09 实证）
tags: [月度整理, 批量, verify, 对平, Windows]
updated: 2026-12-07T04:56:06Z
---

# 月度多平台账单批量整理（2026-09 全量实证，13 单元全绿）

## 流程
1. Glob 扫描原始账单根目录 → 按平台子目录识别数据源（京东三源/快手双源/淘系微信子目录/唯品会旬目录）。
2. `env_status` + `get_settings`（结果根已设则不再问）；写授权 grant_path 输出目录。
3. 逐源 `precheck_source --period YYYY-MM`（秒级，13 源一次 run_inline 批量跑）。
4. 批量 `bill --sync 1`：Write scripts/bill_batch.py（subprocess 直传 argv，规避 pwsh 引号坑），结果落 output/files/bill_results.json。唯品会大文件可达 13 分钟，run_py 预算 600s 不够就 tool_runtime_budget extend。
5. 收尾四件套：`verify_batch --period`（看 NONPASS 逐条解释）→ `issues_report --source_dirs <原始根>` → `bill_pivot_summary --sync 1`（skipped/errors/mismatch/warnings 须全空）→ 无硬门平台按文档口径对原始收支。

## Windows 坑
- Bash FC 直接 `& python bill_cli.py` 会被 sidecar cli_contract 改写成 `& "&"` 报错 → 一律用 run_py/run_inline subprocess 直传 argv 调 CLI。
- extra_files JSON 用 subprocess 列表参数传，不经 pwsh，无引号剥离问题。

## 核对口径要点（实证）
- 京东：wallet_pivot_only 对平；B3 skip 属多源口径正常；替换成功看透视含「京东结算单」类别（本次 20 类）；match_window 上月末~本月末正常。
- 小红书：透视退款=净额abs、明细=毛额；差=2×冲正金额（本次 2444070 分，佣金返正合计 12220.35 元恰为一半，验证通过）。手工按「正计收/负计退」朴素公式会差恰好 2×返佣，不是丢钱。金额差异列 sum=0 即软门过。
- 爱库存：12 sheet 各有金额列/方向（订单货款全收、售后扣款全退、其余按收付类型），逐 sheet 对平可精确到分。
- 视频号：记账时间过滤+收支类型「收入/支出」分组即对平。
- 拼多多：gb18030 skiprows=4，去 # 合计行，按时间列过滤当期。
- 唯品会：一个账期应三旬（上月下旬+本月上中旬）；本次只给了 08.22-08.31 与 09.01-09.10 两旬，缺 09.11-09.21 → 必须向用户提示补数据，不能默认齐全。

## 店铺标签
用户目录名（抖音1店/拼多多2店）可直接作 --shop_name 纯标签；单店平台不传，文件名自动省略店铺段。
