# 氚云对接 transport：direct 直连 / bridge 桥接（v1.7.0 接线）

> 本文自 SKILL.md §五桥接长段与 v1.7.0 版本记要下沉（v1.7.4 终审）。
> 实现：core/chuanyun.py（direct）+ core/chuanyun_bridge.py（bridge）。
> 安全门纪律 SSOT = SKILL.md §八（真实写须用户确认 + 显式 --dry_run 0）。

## 两种 transport

| | direct（缺省） | bridge |
|---|---|---|
| 身份/凭据 | 本地 RECON_H3_ENGINE_CODE/SECRET 直连氚云 OpenAPI | chatmcp corp-data 飞书扫码 JWT（约12h），**本地零氚云密钥** |
| 依赖 | requests | 宿主 yxds-cli（corp_data_cli，独立安装：corp-skill install yxds-cli）；env_status 不探测它 |
| 前提 | 环境变量配好（setup-install.md ②） | `python -m corp_data_cli auth status` 为 live_ok（ok=true 且 live_verified=true 硬门禁）；财务角色须有氚云推送权限（admin 在氚云侧勾选） |
| dry-run | 零 HTTP 调用，payload 预览落 底稿/chuanyun_preview/ | **也走服务端预检**（只读主数据查询+勾稽/幂等 preview，有网络调用零写入） |
| 服务端保障 | 无（本地组装 payload） | 服务端密钥/SchemaCode + 幂等台账 + 金额勾稽硬校验（±0.01） |

## bridge 实现语义（core/chuanyun_bridge.py）

- `ensure_auth()`：业务前硬门禁，auth status 服务端 live 验真；失败抛错引导扫码，禁止先 submit。
  过期重新 `auth login --no-wait` 生成二维码 → 扫码 → `--device-code` 换票 → auth status 复核。
- 通道：`task submit --type h3yun_tool_invoke --args-file --scope-id recon_cy_{账期下划线}`；
  工具全名 h3yun_recon_query_master_data / h3yun_recon_push_shop_bill / h3yun_recon_push_status。
  completed 结果在 result.payload，failed 在 error+result.payload。
- 幂等键 make_idempotency_key（账期+批次+文件名+内容哈希）；剥 SchemaCode 外壳只传 biz_object。
- **失败语义**：pending/conflict/indeterminate 禁自动重推，须人工核对
  （push_status_bridge / task get 查终态）；任务级 failed 且无 decision=business 可重试；
  轮询超时（300s）= indeterminate（服务端任务仍在跑，结果未知）。
- 余额字段暂置 0（服务端余额工具二期），warnings 明示。
- 桥接主数据取数（含 dry-run）经服务端白名单只读查询并留本地快照。

## 实证锚点

2026-10 SPH005 真实桥接 dry-run 冒烟通过：服务端勾稽 651.00/655.15/-4.15 明细=表头对齐，
decision=preview 零写入；回归 verify_bridge 全 mock（计数以脚本输出为准）。