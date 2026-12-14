# skills

Desktop Agent 私有技能同步仓库（Jhtony123）。

## 包含的技能

| 技能 | 用途 |
|---|---|
| ecom-bill-organizer | 电商账单整理 CLI v1.0.4（11 平台账单归一 + 规则热修 + 分发自检，原 bill-organizer 迭代版） |
| blender | Blender MCP + 无头 CLI 双通道伞形技能（31 个子技能 + 16 域知识库） |
| comfy_local | 驱动本机 ComfyUI（comfy-mcp + comfy-cli，出图/出视频/工作流/排障） |
| douyin-open-cli | 抖音开放平台 CLI（授权/投稿/评论/作品分析/AI 分身） |
| explainer-video-studio | 讲解视频制作伞形技能（调研→写稿→分镜→动效→渲染 QA） |
| healing-video-studio | 治愈系短视频创作（水彩绘本插图 + 图生视频微动态 + 配乐金句） |
| image_edit | 多图图像编辑提示词 + 姿势/换装落地（印象画布） |
| minimax_h3 | MiniMax H3 提示词（T2VA/I2VA/FL2VA/L2VA/Ref2VA）+ 场景模板库 + 短剧工作流 + 爆款复刻白模闭环 playbook（量化解析→Blender白模标定→r2v，含测量脚本） |
| lyric_mv_threejs | three.js 歌词动画 MV（词级对齐 + 逐帧导出 mp4） |
| recon-workbench | 电商财务月度对账工作台 |
| video-prompt-pipeline | 多段连续视频提示词流水线（剧本/分镜/图像资产/视频提示词） |

> 含服务器/凭据的技能（aliyun-ecs-ops、chatmcp-prod-winrm、quarkclouddrive、h3yun-data-query、github_ops）**不在本仓库**，仅存本机。

## 其他电脑同步方法

```powershell
# 首次：克隆到 Desktop Agent 的 skills/user 下（每个技能一个子目录）
git clone https://github.com/Jhtony123/skills.git $env:TEMP\skills-sync
Copy-Item $env:TEMP\skills-sync\* <DesktopAgent目录>\skills\user\ -Recurse -Force -Exclude README.md,.gitignore,.git

# 日常更新
cd $env:TEMP\skills-sync; git pull
```

或者直接把本仓库克隆为 `skills/user` 下的工作副本，用软链接/复制方式分发各技能目录。

注意：
- 文档中的本机路径（如 `D:\Blender\...`、`D:\DesktopAgent\...`）是原机器事实，新机器需按实际安装路径调整。
- `__pycache__`、token、profile.json 等运行期文件已被 .gitignore 排除，新机器首次使用时自动重新生成。
