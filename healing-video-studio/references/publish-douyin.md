# 抖音发布通道（2026-12-06 实证 SSOT）

> ⚠️ **douyin-open-cli 投稿通道已下线**：`video upload`/`video publish` 服务端返回 err_no=28001056「该能力API已下线」；升级到 1.0.12 后 upload/publish 命令组整体移除（仅剩 auth/user/video 查询）。CLI 仍可用于授权状态与作品查询，**发布一律走创作服务平台浏览器自动化**。
> Windows 上 CLI 自升级不支持：需官方 `install.ps1 -Force` 沿用原 `-BinDir`/`-SkillsDir`（安装记录在 bin/.douyin-open-cli-install）。

## 发布前确认（HARD-GATE）

投稿是远端写操作，先给用户确认方案再执行：**文件+规格 / 账号（昵称）/ 标题+文案+话题 / 封面 / 可见范围**。用选项卡确认；「先仅自己可见试发」是常备候选。

## 浏览器自动化流程（playwright-cli，实证 2026-12-06「十二月」40s）

1. **持久化登录**：`playwright-cli open https://creator.douyin.com/creator-micro/content/upload --profile=creator.douyin.com`。首开停在扫码登录页，截图/提示用户扫码；登录后 profile 保存 cookies，后续免扫码。
2. 登录后可能落在首页：点「作品发布」按钮 → 上传页。
3. **上传**：点「上传视频」按钮触发 File chooser → `playwright-cli upload <成片绝对路径>`。页面自动跳到 post/video 编辑页。
4. 关掉「视频预览功能」提示弹窗（「我知道了」）。
5. **标题**：`fill` 标题 textbox（**上限 30 字**，长金句+文案要拆：标题放主句，其余进简介）。
6. **简介（大坑）**：简介是 contenteditable 富文本编辑器，不是 textbox。
   - 用 `run-code`：`page.locator('[contenteditable=true]').first()` → click → `page.keyboard.type(...)`（建议 delay:30）。
   - **type 后必须回读 `innerText` 核对**：话题联想面板会把候选词混进 innerText；发现重复/混杂就 `Control+a` + `Delete` 清空重打一次。
   - PowerShell 会吃掉 run-code 字符串里的嵌套引号——**属性选择器不要带引号值**（用 `[contenteditable=true]` 而非 `[data-placeholder="..."]`）。
   - 打完按 `Escape` 关闭话题联想面板。
7. **封面**：点「设置封面」→ 竖封面「选择封面」→ 对话框「上传封面」区触发 File chooser → upload 封面图。
   - 竖封面比例 **3:4**（不是 9:16！）：`ffmpeg -ss <秒> -i 成片 -frames:v 1 -vf "crop=1080:1440:0:360" -q:v 2 cover.jpg`（从 1080×1920 居中裁）。
   - 点「完成」后会弹「设置横封面获更多流量」推荐弹窗 → 点「暂不设置」（横封面 4:3 可选，非必须）。
   - 核验：封面区「选择封面」占位文字消失 = 已生效（snapshot 里 img 可能不显示，别误判失败）。
8. **发布设置核对**：谁可以看=公开 / 立即发布 / 保存权限（默认不允许，尊重默认）。发文助手「快速检测」应显示「作品未见异常」。
9. **发布**：`getByRole('button', {name:'发布', exact:true})` click（页面 ref 常失效，run-code 按角色名定位更稳）。成功标志：URL 跳到 `content/manage?enter_from=publish`。
10. **核验**：内容管理列表出现新条目（时长/标题/发布时间与方案一致；作品总数 +1）。刚发布播放/点赞为 0 正常；关掉「合集管理」「评论管理」引导弹窗后 reload 再核对。

## 通用坑

- 页面 DOM 更新后旧 ref 全部失效（`Ref not found`）：重新 snapshot，或改用 run-code 按唯一文案/角色定位。
- snapshot 截断时读 `.playwright-cli/page-*.yml` 全文再定位。
- 上传/发布失败**不要盲目重试写操作**：先 snapshot 确认当前状态（是否已入列），再决定。
- 发布结果回报用户：账号昵称、发布时间、标题文案、封面、可见范围、核验凭证；审核/流量分发有延迟属正常。

## B站/视频号

暂无 CLI 通道：交付成片 + 标题/简介/标签文案，用户手动上传；或复用本浏览器自动化模式（站点未实证，先探索再固化）。