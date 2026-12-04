# 抖音发布桥接（成片 → 官方 CLI 投稿）

> **定位**：本技能流水线第 8 步（可选）。用户提出「发布到抖音 / 投稿 / 发出去」时走本篇。
> **SSOT 纪律**：命令参数、请求字段、结果处理的唯一权威是官方技能
> `D:\DesktopAgent\skills\user\douyin-open-cli\`（先读其 `SKILL.md` 路由，再按需 load
> `references/video/publish.md`、`references/auth.md`）。本篇只管**编排与门禁**，不复制参数表；
> 官方 Skill 升级后以升级后的文档为准，禁止照搬本篇示例参数硬撞。

## 0. 前置探活（全部通过才进入发布方案）

按本包「环境断言须探活」纪律，以下路径为 2026-12-04 安装快照，使用前逐项核实：

1. **CLI 存在**：`Test-Path D:\DesktopAgent\tools\douyin-open-cli\bin\douyin-open-cli.exe`
   （用户级 PATH 已含该目录；不在则按官方 install.ps1 重装，`-BinDir`/`-SkillsDir` 指向 D 盘上述位置）。
2. **登录态**：`douyin-open-cli auth status` → `logged_in=true` 且 `missing_scopes` 不含 `video.create`。
   注意：**CLI 登录授权有效期约 1 天**，过期按官方 auth.md 的 begin/complete 扫码流程重新登录
   （二维码必须嵌入发给用户的消息正文，等用户确认后 --complete）。
3. **成片过终审**：本包第 7 步 10 条硬门 + review-scoring 12 项每项 ≥8 已通过。
   **未过终审的草稿禁止投稿**（用户明确要求发草稿除外，须在方案中注明"草稿"）。
4. **目标账号**：`douyin-open-cli user profile` 只读核实当前授权账号昵称，写入发布方案。
   账号不符时停止，先核对授权，不向"以为是"的账号投稿。

## 1. 发布方案（HARD-GATE：先展示，等用户确认）

从制作产物自动组装方案，**逐项列给用户**：

| 项 | 来源 | 说明 |
|---|---|---|
| 视频文件 | `output/videos/` 终版成片 | 列实际文件名、大小；ffprobe 核实时长/分辨率 |
| 目标账号 | 第 0 步 user profile | 实际昵称，不编造 |
| 标题文案 | `定稿_标题.txt` 的标题 + 话题 | 起草 ≤1000 字（含话题）；话题避免强导流；**最终文案必须用户看过** |
| 封面 | 二选一：`cover_tsp` 指定帧秒数（可从分镜标题页取）或自定义封面图 | 自定义封面须先 `video upload-image` 拿 image_id，不能传本地路径/普通 URL |
| 可见范围 | `private_status`：0 公开 / 1 自见 / 2 好友 | **首次投稿或用户未指定时，建议先 1（自见）验证**，用户在抖音端内确认后再改公开（改可见范围需端内操作或重新投稿，CLI 无改已发作品命令） |
| 画幅提示 | 成片实际分辨率 | 本包默认 16:9；抖音信息流以 9:16 竖屏为佳。**只提示不擅自转换**——用户要竖版则回本包路线门重制/裁切，不在发布环节偷偷加黑边或裁切 |
| AI 内容声明 | 制作方式 | 成片含 AI 生成画面/配音的，提醒用户按法规在抖音端内打「内容由 AI 生成」标识；CLI 参数表无 AI 声明字段，**不得声称已代为声明**，发布后提示用户在端内核对补充 |
| 重复检查 | `douyin-open-cli video list --count 10` | 只读比对近期作品标题，疑似重复时明示；不承诺精确排重 |

展示后问「确认按以上方案投稿吗？」。**笼统的"帮我发布"只授权准备方案**；用户确认前不得上传。
文件、标题、封面、可见范围任一变更 → 重新确认。

## 2. 执行（用户确认后）

按官方 publish.md 执行，Windows PowerShell 语法（`&` 调用完整路径；复杂参数用无 BOM UTF-8 文件 + `--data @FILE`）：

```powershell
$cli = "D:\DesktopAgent\tools\douyin-open-cli\bin\douyin-open-cli.exe"
# ① 上传成片（独立写操作；返回加密 video_id，不是作品 ID）
& $cli video upload --file "output\videos\终版成片.mp4" --yes
# ②（可选，方案选了自定义封面才做）上传封面 → image_id
& $cli video upload-image --file "output\images\封面.png" --yes
# ③ 投稿：把①②的真实返回值写入 publish.json（禁止编造 ID）
& $cli video publish --data "@publish.json" --yes
```

publish.json 骨架（字段以官方 publish.md 为准）：

```json
{
  "video_id": "①返回的加密媒体ID",
  "text": "用户确认的标题 #话题",
  "custom_cover_image_url": "②返回的image_id（没做②则删除本行，改用 cover_tsp）",
  "private_status": 1
}
```

**执行纪律（承袭官方 Skill，违者即错）**：
- 上传成功 ≠ 已投稿；投稿受理 ≠ 已发布可见。措辞按实际阶段。
- 超时 / `WRITE_OUTCOME_UNKNOWN` / `REQUEST_TIMEOUT`：**禁止自动重试任何写步骤**；
  先 `video list` 只读核对是否已出现，保留已获得的 video_id / image_id，仍不明则如实告知用户稍后再查。
- 上传成功但投稿失败：保留媒体 ID，核实后可直接用 `--video-id`（或 `--data`）重投，**不重复上传**。
- 例行验证/测试桥接：只跑 `--dry-run` 或只读命令，**不发真实作品**。

## 3. 发布后核对与交付

1. `douyin-open-cli video list --count 5` 只读确认新作品出现，取真实作品 ID / 分享链接给用户。
2. 提醒用户端内核对：AI 声明标识、封面实际效果、可见范围；自见验证满意后由用户在端内改公开。
3. 分身联动（可选）：该账号若已开通 AI 分身评论场景（`avatar biz list` 只读可查），新作品评论将由分身按人设自动回复——发布后 1～2 天可用 `comment list` 抽查回复质量（本包审片纪律的延伸）。
4. 实证回写：首次真实投稿成功后，把实际耗时、失败模式、端内核对要点回写本包 playbook（`skill_playbook`），并更新本篇快照日期。

## 4. 边界

- 本桥接只覆盖**普通视频投稿**（publish_way=0）。图文/slide（publish_clip）、全景视频、小程序锚点、POI、音乐挂载等进阶字段见官方 publish.md，按需扩展，不在本篇承诺。
- B站/小红书/视频号等其他平台发布**不走本 CLI**（它只通抖音官方接口）；多平台分发另选工具（如 social-auto-upload 类浏览器自动化），先与用户对齐。
- 不支持下载他人视频、批量营销、刷量；频控与身份核验不得绕过（官方 CLI 使用说明红线）。