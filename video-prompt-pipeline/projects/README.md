# 长剧本项目目录

此目录存放所有长剧本协同创作项目的持久化文件。

## 目录结构

```
projects/
├── README.md              ← 本文件
└── <project-slug>/        ← 每个项目一个目录
    ├── PROJECT.md         ← 项目总览（方案/风格/角色/场景/全局约束）
    ├── CHECKLIST.md       ← 任务清单（⬜🔄✅❌）
    ├── scripts/           ← 剧本
    ├── storyboards/       ← 分镜表
    ├── assets/            ← 图像资产追踪（JSON + asset_id）
    ├── prompts/           ← 视频提示词
    └── notes/             ← 讨论记录/修改日志
```

## 使用方式

- AI 在确认为长剧本任务后自动创建项目目录
- 每次会话结束时更新 CHECKLIST.md 和 PROJECT.md
- 新会话时读取本目录恢复上下文
- 详细规则见 `references/long-script-workspace.md`
