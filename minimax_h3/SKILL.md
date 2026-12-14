---
name: minimax_h3
description: Write MiniMax H3 video generation prompts for T2VA, I2VA, FL2VA, L2VA, and Ref2VA, plus a scene-based prompt template library (character card, scene card, three-panel keyframe, single-shot video, SeedAudio narration track, photoreal constraints) and an end-to-end half-narrated live-action short-drama workflow. Use when rewriting multimodal requests into H3 prompt structures, composing integrated_multimodal_description, overall_soundscape, and non_diegetic_music, aligning keyframes, defining reference labels for images/videos/audio, recommending a prompt template for a user scenario, or producing a narrated live-action short drama.
compatibility: Portable to any agent that can read local files — no external API calls, MiniMax Hub tools, or proprietary runtime required. The agents/openai.yaml file only adds optional ChatGPT/Codex UI metadata; it does not restrict the skill to OpenAI agents.
---

# H3 Prompt Writing

## Workflow

1. Identify the task layer: **field structure** (base/ref modes) or **scene template** (template library) or **end-to-end production** (short-drama workflow).
2. Identify the input mode: T2VA, I2VA, FL2VA, L2VA, or full-reference Ref2VA.
3. For base text/keyframe modes, read `references/base-en.txt` and follow its final prompt structure.
4. For full-reference mode, read `references/ref-en.txt` and follow its six-section rewrite format.
5. Preserve the exact field names, section order, labels, and timing notation from the selected guide.
6. **Causality chain (global hard rule)**: every on-screen character action / interaction must be written
   as a stimulus → perception → reaction → action → camera-handoff chain. After the **first** prompt draft,
   run the independent causality review (STEP-C) defined in `references/causality-chain-rules.md`: output
   the per-action checklist; any failing action must be rewritten (二次优化) and re-reviewed before
   delivery. Applies to all modes (T2VA/I2VA/FL2VA/L2VA/Ref2VA), all scene templates and look nodes.

## Causality Chain Reinforcement (全局因果律强化)

Read `references/causality-chain-rules.md` before writing any prompt that contains character actions.

- Before (unqualified): `Alice asks "这里吗?", Bob points at the ticket window, Alice walks over.`
- After (qualified): `Alice asks "这里吗?" — Bob raises his arm and points at the ticket window — Alice's
  head turns to follow his gesture, her eyes lock onto the window — her body pivots in that direction and
  she steps forward — the next shot picks up mid-stride, tracking her while the window comes into frame.`

Five links per key action: **stimulus / perception / reaction / action / camera handoff**. No bare
result-only action lists; receivers must visibly perceive the stimulus; turns precede steps; cross-shot
continuity is stated explicitly; the chain lives inside the timecodes and the shot's total duration.

**STEP-C (mandatory, independent)**: first draft → per-action causality checklist (✅/❌ per link) →
rewrite every ❌ → re-review (max 2 rewrite rounds; if still failing, escalate — usually the duration is
too short, so delete secondary actions instead of compressing links) → only all-✅ prompts are delivered
or written into look nodes / submitted to video generation.

## Scene Prompt Template Library

When the user describes a **scenario / production stage** rather than a raw H3 mode, route through
`references/scene-prompt-templates/INDEX.md` first. It holds ready-to-fill templates and a recommendation
table ("what the user said" → "which template to use").

| Template | Use when |
|----------|----------|
| `scene-prompt-templates/h3-video-prompt-template.md` | Writing the prompt for **one** confirmed shot (internal timecode starts at `00:00`); covers reference assets, in-shot cuts, dialogue, narration, negative constraints |
| `scene-prompt-templates/seedaudio-final-track-prompt-template.md` | Final video merged; generating the **standalone narration track** against the real timeline |
| `scene-prompt-templates/coop-intro-confirmation-image-template.md` | Two-player co-op game intro: the 16:9 **menu confirmation image** prompt (fixed menu framework) |
| `scene-prompt-templates/coop-intro-video-prompt-template.md` | Co-op intro confirmation image **approved**: refill the final intro **video** prompt (fixed event framework) |

Non-template companions:

- `references/short-drama-production-workflow.md` — 11-step end-to-end short-drama workflow.
- `references/coop-game-intro-workflow.md` — 8-step co-op game intro workflow (STEP 4 image approval gate
  before STEP 7 video).
- `references/base-en.txt` / `references/ref-en.txt` — H3 field structure and Ref2VA label rules.

**Template recommendation rules**

- Recommend by scenario, never dump the whole library; name at most one or two templates and say why.
- Short-drama stage order: character/scene cards → keyframes → `h3-video-prompt-template.md` → assembly →
  `seedaudio-final-track-prompt-template.md`.
- Templates are contracts: keep field names, order, hard requirements, silence rules and negative
  constraints verbatim. Examples are references only — never substitute user content.
- If the user's stage is unclear, ask one question before picking a template.
- The narration template never mixes with video prompts: narration only, no mixing, no dialogue preservation.
- Preserve dialogue and narration verbatim; a video shot counts from `00:00`, while narration timestamps
  come from the final merged video's real media duration.

## Half-Narrated Live-Action Short Drama (end-to-end)

For "make me a live-action short drama / 半解说短剧 / 旁白推进的真人短剧", read
`references/short-drama-production-workflow.md` and follow its 11 steps (idea → script → character/scene
cards → shot list & shot contract → keyframes → image gen → resolution confirmation → video gen → assembly →
narration track → three separate deliverables), pulling the matching template from the library at each step.

Production locks: image model `Design Image 2` at 2K; video model `MiniMax-H3` at 5–15 integer seconds
per shot; video resolution confirmed by the user (`2K` or `768P`) and kept uniform for the whole episode;
subtitles off unless requested; deliver video / narration audio / subtitles as three independent files.
Out of scope: animation, anime, pure commentary, pure talking-head, single images, ordinary editing.

## Negative Case: Look-node `systemPrompt` pollution (read before writing to canvas)

When prompts are written into an `ext:fashion_studio` `batchLook` / `batchMultiLook` node, **leave
`systemPrompt` EMPTY**. It is not a system-role field: it is concatenated verbatim in front of every
look's final prompt, so the model treats it as content to depict.

Real failure: `systemPrompt` held Chinese rule blocks (`【异能气体铁律】…`, `【对白铁律】…`, `【全片禁止】…`).
The generated video opened with a character saying「高昂，异能气体铁律……」— the rules were spoken as dialogue.

Causes: (1) `systemPrompt` is concatenated, not privileged; (2) without the `<d>…</d>` hard boundary the
model cannot separate "lines to speak" from "rules to obey"; (3) character names inside the rules became
speaker cues.

Rules:
- Video look nodes: `systemPrompt` stays empty. Whole-episode constraints (style, VFX law, bans) must be
  folded into **each look's own** six-section prompt as positive descriptive sentences plus that look's own
  negative constraints. One look = one shot, self-contained.
- Never write rule lists (`铁律 / 禁止 / 不要…`) as prompt body. Convert to positive English description:
  `His lips stay firmly closed.` / `no face and no lips are visible at all`.
- Character names appear once, in `subject_definitions`. Dialogue only as
  `<Subject N> (S1) says … <d>[Chinese] …</d>`.
- Budget speech time at ~4 Chinese characters per second; delete lines rather than compress them.

Full checklist: playbook `look-node-prompt-hygiene`.

## Base Modes

- T2VA: build the full audiovisual timeline from text.
- I2VA: start from the first frame and develop forward from it.
- FL2VA: describe the continuous path between the first and last frames.
- L2VA: infer a plausible opening and converge to the supplied last frame.

Use `integrated_multimodal_description`, `overall_soundscape`, and `non_diegetic_music` in the order shown in `references/base-en.txt`.

## Full-Reference Mode

Ref2VA rewrites use `subject_definitions`, `summary`, `retention_analysis`, `detailed_description`, `overall_soundscape`, and `non_diegetic_music` in that order. Reference labels stay consistent across all sections.

Read `references/ref-en.txt` for label rules, retention analysis, and complete examples.

## Output Rules

- Write rewrite sections in English; preserve dialogue, lyrics, and visible scene text in their original language.
- Describe each shot by composition, subjects, environment, actions, camera, sound, and the exact point where referenced content appears.
- Avoid plot summaries, unresolved reference labels, and timing that does not match the requested duration.

## Tips for Better Results
- Always match the total duration of the description to the requested video length (4–15 seconds).
- Keep reference labels consistent (e.g. `<Picture 1>`, `<Video 1>`, `<Audio 1>`) across every section.
- Prefer concrete visual and audio details over abstract words like "cinematic" or "beautiful".
- When using keyframes (I2VA / FL2VA / L2VA), clearly state how the first and/or last frame connects to the timeline.
