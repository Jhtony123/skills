# Scene Prompt Template Library · Index & Recommendation Routing

Ready-to-fill prompt templates organized **by production scenario**. Locate the scenario first, then read
the matching template file and follow it field by field — never compress a template into a generalized
prompt. Field order, hard requirements, silence rules and negative constraints must survive verbatim.

## Templates

| File | Scenario | Output | Upstream dependency |
|------|----------|--------|---------------------|
| `h3-video-prompt-template.md` | Shot list confirmed; write the prompt for **one** H3 video shot | One shot prompt, internal timecode starting at `00:00` | Character cards / scene cards / keyframes / shot contract |
| `seedaudio-final-track-prompt-template.md` | Final video merged; generate the **standalone narration track** | One Seed Audio narration prompt | Real duration and real shot boundaries of the final video |
| `coop-intro-confirmation-image-template.md` | Two-player co-op game intro; build the **menu confirmation image** prompt | One 16:9 game main-menu approval image prompt | Player names, game title, chosen visual style, optional character references |
| `coop-intro-video-prompt-template.md` | Confirmation image **approved**; refill the final co-op intro video prompt | One H3 intro-video prompt with fixed event framework | Approved confirmation image, player data, UI copy, timeline events, motion directions |

Supporting documents (not templates):

- `../short-drama-production-workflow.md` — the 11-step end-to-end short-drama workflow that calls these two
  templates at steps 8 and 10.
- `../coop-game-intro-workflow.md` — the 8-step co-op game intro workflow that calls the two `coop-intro-*`
  templates at steps 3/4 and 6.
- `../base-en.txt` — H3 base modes (T2VA / I2VA / FL2VA / L2VA) field structure; the **field foundation**
  for `h3-video-prompt-template.md`.
- `../causality-chain-rules.md` — **global** causality-chain rules for all character-action descriptions
  (stimulus → perception → reaction → action → camera handoff) plus the mandatory independent STEP-C
  review checklist after any first prompt draft.
- `../ref-en.txt` — Ref2VA six-section rewrite; the **label-rule source** when multiple reference assets
  are involved.

## Recommendation Routing

| User says / current stage | Recommend | Note |
|---------------------------|-----------|------|
| "Write me an H3 video prompt" / "write one shot" | `h3-video-prompt-template.md` | Ask for shot purpose, duration and reference assets first |
| "Make a live-action short drama" / "半解说短剧" | `../short-drama-production-workflow.md`, which pulls `h3-video-prompt-template.md` at step 8 and `seedaudio-final-track-prompt-template.md` at step 10 | End-to-end 11 steps |
| "Characters look different every time" | Shot template's reference-asset block + workflow step 3 (character cards) | Final character cards are the only identity source |
| "Scene continuity breaks / spatial relations drift" | Workflow step 3 (scene cards) + step 4 (shot contract) | Scene cards must contain no people |
| "Video doesn't match the storyboard" | Workflow step 5 (three-panel keyframes) | Keyframes are the visual anchor; check before generating video |
| "Looks like AI beauty filter / illustration / CG" | Workflow step 6 (image generation) realism rules + shot template negative constraints | Push toward film-still / continuity-reference language |
| "I need voiceover / a narration track" | `seedaudio-final-track-prompt-template.md` | Must read the final video's real duration first; never use planned durations |
| "The track has noise / music / ambience" | Narration template's silence rules | Unmarked intervals are absolutely silent |
| "Just one image, no video" | Workflow steps 3 / 5 / 6 only | Do not produce a video shot |
| "Multiple characters in frame, with transitions" | Shot template + workflow step 8.1 assembly order | Never write it as one prose paragraph |
| "Make a co-op game intro" / "双人游戏主菜单开场视频" / "two-player game menu animation" | `../coop-game-intro-workflow.md`, which pulls `coop-intro-confirmation-image-template.md` at STEP 3/4 and `coop-intro-video-prompt-template.md` at STEP 6 | 8 steps; **STEP 4 image must be approved before STEP 7 video** |
| "Game menu confirmation image looks wrong / style weakened / identities swapped" | `../coop-game-intro-workflow.md` STEP 8 fix table | Rewrite style fields only; never change the fixed framework |

## Usage Discipline

1. **Scenario first, template second**: when the user's production stage is unclear, ask one question
   before recommending — do not default to the video shot template.
2. **Templates are contracts**: field names, order, hard-requirement counts and negative constraints are
   not editable. Examples are references only; never substitute them for user content.
3. **Verbatim preservation**: dialogue, narration, lines and punctuation stay exactly as confirmed —
   no rewriting, adding, deleting or padding.
4. **Time basis**: a video shot counts internally from `00:00`; narration timestamps come from the
   **final merged video's real media duration**, never from planned storyboard timings.
5. **Single upstream source**: identity comes only from final character cards, space only from final scene
   cards, composition only from final keyframes. Superseded cards must not be reused.
6. **Never mix the two templates**: the narration template covers narration only — no mixing, no dialogue
   preservation, no ducking. Keep it separate from video prompts.
7. **Recommend narrowly**: name at most one or two templates and say why; never dump the whole library.
8. **Causality chain (global)**: every character action / interaction prompt must pass the STEP-C review
   in `../causality-chain-rules.md` — first draft → per-action causality checklist → rewrite failures
   (二次优化) → re-review → deliver only all-✅ prompts.
