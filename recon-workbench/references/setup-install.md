# 首次安装与凭据配置（CMD 逐条可复制，2026-11-20 新用户实证）

> 本文自 SKILL.md §五「首次安装验证」下沉（v1.7.4 渐进式披露终审）。
> 凭据纪律 SSOT 见 ops-security-env.md §二；本文只讲怎么配。

前提：技能已解压/安装到 `D:\DesktopAgent\skills\user\recon-workbench`（按实际安装目录替换）。
**两个高频坑**：① 系统 PATH 没有 python → 用 Desktop Agent 自带运行时（下面命令已写全路径）；
② cd 到了 Python 目录而不是技能目录 → `recon_cli.py` 找不到。**用双完整路径，任意目录都能跑**：

**使用方法：整段复制到 CMD → 只改「尖括号占位符」为真实值 → 逐条回车执行。**
占位符一律 `<…>` 格式；带默认值的行不改也能用。值只在自己终端里改，**勿贴进聊天/代码/截图**。

```bat
:: ① 巨益 ADB 凭据（SKU对账取数/真实回传/店铺编码核验需要；账单整理不需要）
setx RECON_ADB_HOST "<数据库地址，如 xxx.mysql.rds.aliyuncs.com>"
setx RECON_ADB_PORT "<端口，默认 3306，不改可跳过本行>"
setx RECON_ADB_USER "<用户名>"
setx RECON_ADB_PASSWORD "<口令>"
setx RECON_ADB_DATABASE "<库名，默认 xianxia，不改可跳过本行>"

:: ② 氚云 OpenAPI 密钥（仅 --transport direct 真实推送 dry_run=0 需要；
::    走 bridge 桥接或不推送氚云可整段跳过）
::    取值：氚云管理后台 → 系统集成 → OpenAPI → EngineCode / EngineSecret
setx RECON_H3_ENGINE_CODE "<氚云 EngineCode>"
setx RECON_H3_ENGINE_SECRET "<氚云 EngineSecret>"

:: ③ 依赖/凭据自检（只读；看 features 六能力矩阵 + credentials.adb.ready / h3yun.ready）
D:\DesktopAgent\runtime\python\python.exe D:\DesktopAgent\skills\user\recon-workbench\recon_cli.py env_status

:: ④ ADB 真实连通验证（返回 "数据库连接正常" / stage=connected 即配置完成）
D:\DesktopAgent\runtime\python\python.exe D:\DesktopAgent\skills\user\recon-workbench\recon_cli.py db_status

:: ⑤ 氚云验证（可选；需该账期已有账单整理批次。缺省 dry-run 预检不写氚云，只看预检）
D:\DesktopAgent\runtime\python\python.exe D:\DesktopAgent\skills\user\recon-workbench\recon_cli.py chuanyun --period <账期，如 2026-10>
```

- 氚云密钥是否配好，看 ③ env_status 返回的 `credentials.h3yun.ready=true` 即可，不必等 ⑤；
  首次安装还没有对账批次时 ⑤ 会报「没有可用批次」，属正常引导态。
- **桥接模式（免本地氚云密钥）**：`chuanyun --transport bridge` 前提与失败语义见
  chuanyun-transport.md；上面 ② 可整段跳过。
- setx 写入的是**用户级注册表**，已开着的 CMD 读不到新值——**开新终端**再跑 ③④⑤（技能进程走注册表兜底，不受影响）。
- **更换账号/密码**：重新 setx 同名变量覆盖即可（无需先删除，技能目录零凭据文件）。
  ⚠️ 与首次配置不同：读取优先级是**进程环境 → 注册表兜底**，已在运行的常驻进程
  （桌面智能体）环境里还留着旧值且优先生效 → 换凭据后须**重启桌面智能体**，
  AI 驱动的对账才用新凭据；命令行用户开新终端跑 db_status 即可验证。
  若变量当初配在「系统变量」而非用户变量，系统级值会盖过用户级 setx，须去原处改。
- 独立机器（无 Desktop Agent）：把 `D:\DesktopAgent\runtime\python\python.exe` 换成自己的
  python（≥3.10，先按技能根 requirements.txt 装依赖）；`python -m recon_cli.py` 是错误写法（-m 跟模块名不带 .py）。
- 最省事路径：在 Desktop Agent 里对 AI 说「**帮我检查对账环境**」，AI 自动跑 env_status/db_status 并引导补齐。