---
title: ComfyUI 自定义节点升级体检 + 非 git 目录 git 化与升级判定
tags: [comfyui, custom_nodes, git, upgrade, audit, blob-archaeology]
updated: 2026-11-09T02:23:19Z
---

# ComfyUI 自定义节点升级体检（本机 <ComfyUI安装根目录>）

适用：「哪些节点可以升级」「检查更新」「批量升级」「把压缩包装的节点改成 git 管理」。

## 0. 不要用 cm-cli check

`cm-cli.py` **没有 check 子命令**（报 `No such command 'check'`）。直接走 git 比对。
噪声：python_embeded 里 urllib3 2.7.0 / chardet 7.4.3 与 requests 声明不匹配，跑 comfy-cli 必打 RequestsDependencyWarning，非故障。

## 1. 全量扫描脚本

`scripts/check_nodes_update.py`。枚举 custom_nodes（跳过 `__pycache__`、`*.disabled`）+ ComfyUI 根目录。
每仓库：`rev-parse HEAD` → `rev-parse --abbrev-ref @{u}`（**分支名大小写不一，impact-pack 是 `Main`**）→ `status --porcelain` → `ls-remote` → `fetch` → `rev-list --count HEAD..origin/<branch>`。
坑：`ls-remote` sha 与本地不等**不能**直接判 update-available，必须 fetch 后数 behind，否则误报。
`ThreadPoolExecutor(16)`，114 仓库 1~2 分钟，Bash timeout 给 600000（上限 600000，**不要写更大**，会直接 reject）。

## 2. 判定风险（别只看 behind 数）

```
git -C <p> log --oneline HEAD..@{u}
git -C <p> diff --stat HEAD @{u} -- requirements.txt pyproject.toml install.py
git -C <p> diff HEAD @{u} -- requirements.txt | Select-String '^[+-][^+-]'
```
- **高风险**：requirements 新增 PyPI 包且节点 import 期加载 → 只 pull 不装包 = 整包加载失败。例 `comfyui_mienodes` 新增 `comfyui-mie-llm/-prompt/-craft>=0.1.4`（16 个模块依赖），同时删掉 imagehash/pillow/requests/tqdm/huggingface_hub/pyyaml（改由 ComfyUI 供给）。
- **中**：单个可选依赖，如 `comfyui_layerstyle` 新增 `khatt>=0.4.0`（只影响阿语/希伯来语文本整形，可暂缓）。
- **低**：无依赖变化，纯 bugfix / 数据库 JSON。
- **行为变更单独提示**：`comfyui-impact-pack` 改过 wildcard 种子策略（固定模式暂停自动 seed、常量 wildcard 输入、保留列表种子）。

## 3. ComfyUI 主程序三个坑

1. **detached HEAD 在 tag v0.44.0**，不在 master → `git pull --ff-only` 被拒（"You are not currently on a branch"），HEAD 不变（安全但升不动）。本机另有 master 分支（停 0df64eb24）+ 30 多个 `backup_branch_*`。要升必须显式 checkout/merge，且**先建备份分支**。
2. **release tag 线 ≠ master 线**，别默认「升最新 tag 就是升级」。`merge-base --is-ancestor v0.44.2 origin/master` 返回 1：
   - `release/v0.44`（v0.44.1/.2，11 提交）：全是 **Partner 云端 API 节点**（Pika、Kling 4.0、GPT Image 2.6、Gemini Omni、腾讯混元 LLM、Seedance 4K）—— 烧 Comfy 积分，本地 3090 用不到。
   - `origin/master`（32 提交）：才是本地收益 —— seedvr2 解码自适应切片（省显存）、Qwen3.x Combine Parallel Linear Weights、崩溃修复 #17543、前端 1.58.5、comfy-kitchen 0.2.41。
   → 用户想要显存/性能修复只能走 master；**先问清走哪条线，不要替他选**。
3. **首次扫描 behind 数可能偏小**：本地 origin/master 引用陈旧（显示 12），完整 fetch 后是 32。报告前确保 fetch 过。

## 4. 执行升级顺序

1. 确认 ComfyUI 未运行：`Test-NetConnection 127.0.0.1 -Port 8188 -InformationLevel Quiet` + `Get-CimInstance Win32_Process -Filter "Name like '%python%'"` 过滤 CommandLine 含 `<ComfyUI安装目录名>`。`stop_comfyui` 只能停 comfy-cli 自己起的进程。
2. `grant_path` <ComfyUI安装根目录>（授权可能中途失效，失败先重列 grant list）。
3. 逐项 `git pull --ff-only`，记录 before/after short sha。
4. 有新依赖先 `pip install`（用 `python_embeded\python.exe -m pip`）再 pull。
5. 校验 `rev-list --count HEAD..@{u}` = 0、`status --porcelain` 空。

## 5. 非 git 目录（压缩包装的）→ git 化 + 升级判定 ★核心新增

**用户明确指出**：这些目录**都有公开上游**，只是当年下压缩包装的，不是「无上游」。别下「勿动」结论。

### 5.1 定位上游（七步，不靠名字猜）
1. **离线提取**：读 pyproject.toml / comfyui.json / README / setup.py 里的 github 链接（作者打包时自己写的，最权威）+ Manager `custom-node-list.json` 做标题/精确 slug 匹配。
2. **过滤噪声**：剔除 `user-attachments/assets`（GitHub 图床）、`comfyanonymous/ComfyUI`、shields.io、README 里引用的第三方依赖仓库（insightface、flash-attention、LayerStyle 等）。
3. **全目录深扫**：仍无线索的目录遍历所有文本文件（跳过图片/权重/zip）再抽链接。
4. **可达性**：`git ls-remote --symref <url> HEAD` 拿默认分支 + HEAD sha。**TLS `unexpected eof` 是代理瞬时抖动，退避重试 4 次**，别当地址错。
5. **相似度实证（关键）**：抓远端 raw 文件与本地同名文件 difflib 比对，≥0.85 confirmed / 0.55~0.85 probable。这步纠正了两个致命误判：
   - `segformer_ultra_fast` 曾被错指 chflame163/ComfyUI_LayerStyle（README 引用它），实际 lihaoyun6/ComfyUI-SegFormer_Ultra_Fast（1.0）
   - `comfyui-easy-use` 曾被错指 TinyTerra/ComfyUI_tinyterraNodes，实际 yolain/ComfyUI-Easy-Use（0.96）
6. **作者名回溯**：无元数据时用 Manager 库找同作者其它包 → 拼仓库名 → 验证。例 `ComfyUI-YCNodes-MiniMax-H3` 靠 `yichengup/ComfyUI-YCNodes` 定位到 `yichengup/ComfyUI-YCNodes-MiniMax-H3`（__init__.py 0.97）。
7. **GitHub 仓库搜索 API 配额极少**（search 只剩 ~10 次），**只用于最后确实无线索的目录**，不要批量扫。零结果才能判「无公开上游」。

### 5.2 非破坏性 git 化（`scripts/adopt_git.py`）
```
git init -b <branch> → remote add origin <url> → fetch origin <branch>
→ git reset --mixed origin/<branch>   # 只移 HEAD + 重写索引，不 checkout 任何文件
→ git status --porcelain              # = 本地文件 vs 上游最新的全量差异
```
**两道必加闸门**：
- init 后校验 `git rev-parse --show-toplevel` == 该目录本身 —— 规避 MOSS-Merge-Presets 老坑（无独立 .git 时 git 落到上级 ComfyUI 主仓库）。
- 全程禁 checkout / clean / pull / stash，任何可能覆盖文件的动作都不做。
- **EXCLUDE 名单**：本地魔改过的（如 FileIterator-Lite，2026-11-07 改过 iterators.py 跳过子文件夹）+ 确认无上游的，一律不做 git 化。
结果：32 adopted / 0 失败 / 2 excluded。

**副作用必须告知用户**：reset --mixed 把 HEAD 移到上游最新，所以 `git status` 显示的是「本地 vs 上游最新」差异（大量 M/D 属正常），不是「你改了什么」。想改回以本地为基线需 `git add -A && git commit`（会在每个仓库生成提交，**不可逆历史写入，必须用户确认，不要替他做**）。

### 5.3 blob 哈希考古：区分「旧快照」vs「魔改」（`scripts/archaeology.py`）
status 差异无法区分这两者，必须做考古：
对签名文件（pyproject.toml / __init__.py / nodes.py / requirements.txt / README.md）
1. `git hash-object -- <local file>` 取本地 blob 哈希
2. `git log origin/<branch> --format=%H|%ci -- <path>` 遍历该路径历史（取前 200），逐个 `git rev-parse <sha>:<path>`
3. 命中 → 本地就是上游某个旧提交快照，`rev-list --count <sha>..origin/<branch>` 得真实落后数，**升级安全**
4. 全历史找不到 → 该文件被人为改过 → **升级会冲突/覆盖**

判定分四类：identical-to-upstream-latest（M=0 D=0）/ outdated-snapshot（全命中）/ mixed（部分命中）/ locally-patched（签名文件全未命中）。
本机结果：12 / 13 / 5 / 2。最大滞后 ComfyUI-MAINodes ~562、comfyui-easy-use ~215（快照停 2025-09-02）。

**M/D/U 读法要解释给用户**：对已确认是旧快照的目录，D 主要是上游后续**新增**的文件（本地快照里没有），不是「用户删了」。MAINodes D=407 就是这么来的。U 大（如 Goohaitools 407）多为该包自带资源未被上游收录。

### 5.4 升级前安全动作
先 `git add -A && git commit -m "local snapshot before upgrade"` 固化本地状态（含魔改），再 `git checkout origin/<branch> -- .`。纯旧快照目录可直接覆盖（无本地改动，不会丢）。

## 6. 长时间任务的跑法

adopt/archaeology 这类要跑几分钟的脚本：`Start-Process -FilePath <py> -ArgumentList <script> -RedirectStandardOutput <log> -WindowStyle Hidden`，然后**单独 Bash 轮询 log**（不要在同一个 Bash 里长 sleep，会撞 120s soft budget）。撞 budget 时用 `cancel_tool_call` 取消挂起的 Bash —— Start-Process 分离的进程不受影响，继续轮询即可。

## 7. 交付

长报告走 Canvas（体检表 + 风险分级 + 执行结果 + 升级清单），聊天只给结论表。
`patch_canvas_sections` **单次 ≤12KB**，长报告要拆 2~3 次 append（一次塞全会报 `ops_too_large`）。
`workflow_draft` 的 `items` 必须是**数组**，不能传字符串（会报 not of type 'array'）。
原始 JSON 落 `output/files/`：nodes_update_report / nongit_candidates / nongit_upstream_verified / nongit_upstream_retry / unresolved_deepscan / git_adoption_result / nongit_archaeology / nongit_upgrade_plan。
