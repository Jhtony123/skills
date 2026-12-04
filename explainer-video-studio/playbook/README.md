# explainer-video-studio Playbook

本目录存放 **`skill_playbook` 工具**沉淀的可复用流程（跨会话自迭代）。

- **读取**：`skill_playbook(action=list|read, skill=explainer-video-studio)` 或 `skill_find load ref=playbook/<id>.md`
- **写入**：任务成功后 `skill_playbook(action=create|update, skill=explainer-video-studio, ...)`
- **约定**：见 `soul/skill-playbooks.md`

## 技能沿革（从 SKILL.md 下沉）

- 2026-11-27：创作指导 / open-motion / remotion-best-practices 三技能物理合并为伞形包。
- 2026-11-30：纳入 humanizer-zh 文案润色单元（独立技能同日卸载，references/humanizer-zh.md 为唯一 SSOT）；整编 leaderai-media-toolkit（MIT）的 lead-media-script v1.2.0 → references/lead-script-methodology.md、审片与修改 → references/review-scoring.md；双源整编 superpowers brainstorming + ECC deep-research → references/research-brief.md。
- 2026-11-30：两轮 review+fix（第二轮按 superpowers 范式派独立审查子代理，报告见会话 output/files/skill-review-round2.md）；确立「环境断言须探活」规约。
