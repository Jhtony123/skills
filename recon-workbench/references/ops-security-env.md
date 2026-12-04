# 运行环境 · 凭据 · 分发安全（skill 版，2026-11-19 重写合并原 docs/ 两文）

> 本文是 SKILL.md 第五/十节的深读版。原插件版 docs/SECURITY.md、docs/dependencies.md
> 含管理页/MCP/plugin.db 等过时描述，已按 skill 形态重写合并至此（口径只写一处纪律）。

## 一、依赖分层（SSOT = core/envcheck.py DEPENDENCIES）

`requirements.txt` 与 `environment_checks.yaml`（skill 根）与之同步，
`scripts/verify_envcheck.py` 有一致性断言。**改依赖只改 envcheck.py 再同步两文件**。

| 层 | 包 | 用途 | 缺失后果 |
|---|---|---|---|
| 核心必需 | pandas>=2.0 / numpy>=1.24 / openpyxl>=3.1 | 数据处理/Excel 读写 | 整体不可用 |
| 条件依赖 | mysql-connector-python>=8.0 | 巨益 ADB（SKU对账取数/回传真实落库） | 仅真实路径报可读错误；本地功能与 dry-run 不受影响 |
| 条件依赖 | requests>=2.28 | 氚云 OpenAPI 真实推送 | 仅真实推送不可用；dry-run 零 HTTP 不受影响 |
| 可选加速 | xlsxwriter / pyarrow / python-calamine | 写引擎/parquet 底稿/大簿秒读 | 自动回落 openpyxl/CSV/流式读，结果一致 |

自检入口：`python recon_cli.py env_status`（只读，不连库不发HTTP不安装）→
逐包 installed/version + 六能力就绪矩阵 + install_guidance + 凭据就绪状态。

缺包安装：Desktop 环境让 AI 调宿主 `venv_install(packages=[…])`（会请求用户确认）；
**禁止 Bash pip install 到系统 Python**。独立机器按 requirements.txt 装到所用 Python。
最小组合：纯本地=pandas numpy openpyxl；+SKU对账/回传=mysql-connector-python；+氚云真实推送（direct）=requests。
桥接推送不依赖 requests/RECON_H3_*，依赖宿主 yxds-cli（corp_data_cli，独立安装：
corp-skill install yxds-cli），env_status 不探测它——chuanyun --transport bridge 报
「corp-data CLI 不可用」时按此安装（细节见 chuanyun-transport.md）。

## 二、凭据（只走环境变量，技能目录零凭据文件）

| 变量 | 用途 |
|---|---|
| RECON_ADB_HOST / PORT / USER / PASSWORD / DATABASE | 巨益 ADB（DATABASE 缺省 xianxia） |
| RECON_H3_ENGINE_CODE / RECON_H3_ENGINE_SECRET | 氚云 OpenAPI（仅 --transport direct 需要；bridge 模式免本地氚云密钥，身份=yxds-cli 飞书扫码，见 chuanyun-transport.md） |

- 读取链路：进程环境优先 → 缺失回落 `HKCU\Environment` 用户级注册表（setx 后新进程即用，
  不必重启桌面智能体）；
- 代码/settings/文档只有变量**名**没有值；探活只报「已配/缺失」不回显值；AdbConfig 口令恒 `***`；
- 氚云 SchemaCode 常量是表单标识符非凭据；
- dry-run 预检（direct）、账单整理、成本匹配、透视汇总、issues_report、verify_batch
  **不需要任何凭据**；**bridge 例外**：dry-run 也走服务端预检，须 yxds-cli 已装且
  `python -m corp_data_cli auth status` live_ok（约12h，过期先扫码 login），
  财务角色须有氚云推送权限（见 chuanyun-transport.md）；
- AI 与用户都不要在聊天里粘贴口令原文；配置用系统设置或 setx。
- 纪律 SSOT=SKILL.md §八；cli_contract.yaml reject_message 为宿主护栏摘录，改动须两处同步。

## 三、运行时数据在哪（分享技能目录不会带出）

全部在技能目录外的运行时目录（`RECON_DATA_DIR` → `DESKTOP_AGENT_HOME/data/skills/recon-workbench`
→ `~/.recon-workbench`）：settings.json（仅路径偏好）、shops.json（店铺映射，业务数据非凭据）、
results/ downloads/（财务数据）、logs/jobs.jsonl、jobs/、chuanyun_master.json
（氚云主数据快照，**业务敏感勿随包分发**）、history_cleared.json。
**skill 版零本地数据库**（原 plugin.db 仅首次初始化时只读迁移，不写不删）。

## 四、分发前自检（最后一道闸）

`python recon_cli.py dist_check`（只读，不改文件不连库不发HTTP）：
1. 工作区扫描：本机环境变量里的**真实凭据值**作为已知秘密在全部文本文件找子串；
   另扫硬编码口令样赋值与 PEM 私钥块；
2. git 全历史扫描（如有 .git）；
3. 运行时文件混入检查（settings/shops/results/logs/*.db/ssh_known_hosts 等）；
4. verdict：**safe** 可分享 / **caution** 按 packaging_excludes 剔除后可分享 /
   **blocked** 先清理 findings（文件+行号，值打码）再分享。

打包排除清单以 `dist_check.packaging_excludes` 为准（含 `.git/ __pycache__/ *.pyc
results/ downloads/ logs/ extracted/ jobs/ *.db *.parquet settings.json shops.json
history_cleared.json chuanyun_master.json *ssh_known_hosts* .venv/`）。
建议连 .git/ 剔除。若未来某次提交混入凭据：仅删文件不够，须改写历史并**轮换该凭据**。

## 五、接收方拿到 zip 后

1. 解压任意目录 → `env_status` 自检 → 缺包按 install_guidance 装；
   **CMD 逐条可复制命令（setx 配凭据 → env_status → db_status，双完整路径写法）见
   references/setup-install.md**——新用户两大坑：PATH 无 python（用 Desktop Agent
   自带 runtime）、cd 错目录找不到 recon_cli.py（用完整路径任意目录可跑）；
2. 凭据为空是正常态：各自配自己的环境变量（值不会从分享方带过去）；
   不配凭据也能用全部本地功能与 dry-run；
3. 店铺映射开箱即有（assets/OMS店铺.xlsx 种子自动初始化）；更新用 `load_shop_file`；
4. 输出目录 `get_settings`/`save_settings` 引导设置（见 SKILL.md 第五节）；
5. 店铺表/成本样例含业务主数据——**仅限公司内分发**。
