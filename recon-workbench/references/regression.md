# 随包回归与分发冒烟（维护者场景）

> 自 SKILL.md §十下沉（v1.7.4 终审）。日常对账用户用 verify_batch 即可，不必跑本清单。
> 纪律：临时目录零碰真实数据，全部行为断言；计数以脚本实际输出为准（文档不写死计数）。

## 随包回归清单

```
python scripts/verify_clear_history.py    # 清理水位+硬闸门+包结构
python scripts/verify_writeback.py        # 回传 dry-run 零连库+SQL 口径
python scripts/verify_chuanyun.py         # 氚云 dry-run 零 HTTP+payload 逐字段
python scripts/verify_summaries.py        # 透视汇总聚合+对平门
python scripts/verify_verify_batch.py     # 体检缺陷注入（100倍/假绿/守恒差1分/秒退漏标）
python scripts/verify_unmatched_report.py # 未匹配报告聚合/样例/导出
python scripts/verify_assets_seed.py      # 店铺种子初始化
python scripts/verify_shop_code.py        # 店铺编码核验（订单号反查，全 mock 零连库）
python scripts/verify_feedback_fixes.py   # workbuddy 分发反馈修复（小样本崩溃/B6口径/sync）
python scripts/verify_settings.py         # 设置引导/校验/切换/复位
python scripts/verify_envcheck.py         # 依赖清单一致性
python scripts/verify_distcheck.py        # 分发安全扫描器
python scripts/verify_bridge.py           # 氚云桥接 transport（全 mock：auth门禁/剥壳/幂等/失败语义）
python scripts/verify_issues.py           # 问题汇总（固定名覆盖/原始字段回查/PII脱敏/缺成本除税列，全 mock）
python scripts/make_vip_import.py --dir "<唯品会批次目录>"  # 三旬 sheet1→多 sheet 人工导入氚云表（platform-vip.md §5）
```

## 基准回归与分发冒烟

- 真实账单基准回归（vs 影刀基准）依赖开发机原始账单，留在插件仓库 recon_workbench/scripts/
  不随包分发；**改口径先在插件侧跑基准再同步 core**。分发用户用 verify_batch 替代。
- **分发冒烟**：发布前把 zip 解压到临时目录，跑一遍上述 verify 脚本（验证无开发机路径依赖），
  再 dist_check（verdict=safe 才可分享；打包排除清单以 packaging_excludes 为准，含 __pycache__）。
- 脚本自描述模板：docstring 三段=背景/用法（python scripts/xxx.py + 参数）/口径纪律，
  范本见 scripts/make_vip_import.py；路径一律 Path(__file__).resolve().parent.parent，
  禁止硬编码开发机绝对路径（verify_assets_seed 曾因此分发即坏，v1.7.4 已修）。
- mock 原始账单必须带真实格式头部（如淘系支付宝 csv 前 4 行头+gb18030），
  否则按平台 read_options 回查行错位（verify_issues 首版教训）。