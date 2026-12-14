# Half-Narrated Live-Action Short Drama · End-to-End Production Workflow

> Source: MiniMax Design official skill `half-narrated-live-action-short-drama` v1.0.1, integrated into minimax_h3.
> Use: produce a **live-action realistic** half-narrated short-drama episode end to end on the Design platform.
> Prompt templates come from `scene-prompt-templates/` (see the "Template" note in each step).

## Scope

**For**: live-action realistic half-narrated short drama — narration (first or third person) drives the
plot, character dialogue carries the conflict, plus action performance and scene blocking to deliver one episode.

**Not for**: animation, anime, pure commentary, pure talking-head, single image generation, single video
generation, ordinary editing, external provider configuration, API key management, image hosting, local
Electron installation, standalone retouching.

## Production Locks (confirm before starting; never change silently)

| Item | Locked value |
|------|--------------|
| Default image model | `Design Image 2` |
| Default video model | `MiniMax-H3` |
| Image resolution | 2K |
| Video resolution | user confirms `2K` or `768P` before any video generation; uniform for the whole episode |
| Video duration | integer seconds; MiniMax-H3 shots are **5–15 seconds** each |
| Subtitles | off by default; output SRT or burned-in only when the user asks |
| Deliverables | video, narration track, subtitles = **three independent files** |

When the user explicitly names another video model, first check whether it supports the required reference
assets, resolution, duration, dialogue and lip-sync capabilities; only then follow the user's choice and
execute within that model's limits, **without changing the confirmed story structure**.

Do not change an already-decided production plan because image capacity is temporarily unavailable;
continue the affected work items when execution becomes possible. The Skill adds no separate capacity or
safety-interception flow; when the platform reports a task cannot run, follow the platform's actual result.

## Inputs

- Creative seed: inspiration, story premise, theme, story fragment, script or reference material
- Optional: character, costume, prop, location, style, storyboard, image, video or audio references
- Optional: audience, platform, aspect ratio, duration, language, dialogue, narration, music, subtitle
  preferences and content constraints
- Existing footage or episodes needing sequel, adaptation or remake

---

## Workflow (11 steps)

### 1. Idea & Creative Direction

Extract user intent and reference material into a focused direction: story premise, genre, emotional hook,
protagonist, conflict, world and ending landing point. **Confirm the direction before detailed creation.**

### 2. Story & Script

Build the short-drama structure for the target duration: one-line logline, character functions, scene
progression, dialogue or narration, action beats and ending. **Keep voiceover copy separate from visual
direction.** **Confirm the script before high-cost generation.**

### 3. Character Cards & Scene Cards

Character cards always use **16:9** when serving as identity reference. Background must be **pure white** —
no scene background, title, label text or watermark; left side holds a detailed facial close-up, right side
holds front, side and back half-body three-views of the same person.

For live-action realistic projects, write character cards as **real casting / costume / continuity reference
photos**, not concept-art sheets. Facial description must be specific to: face shape, brow bone, brow shape,
eye shape and eyelids, nose bridge and nostrils, lips, cupid's bow, jawline, hairstyle outline, age marks,
skin texture, natural asymmetry, garment structure, fabric behaviour and identity markers. Explicitly keep
real proportions, real hands, real wrinkles and wear; avoid over-smoothing, plastic skin, over-sharpened
edges, anime traits, CG-render look or illustration feel.

Scene cards use **16:9 pure white background** and must contain **no people** — no characters, bodies,
hands, faces, silhouettes or reflections; no readable UI, titles or watermarks. Scene cards show the
effective viewing angle of the environment and equipment layout, keeping spatial relations and repeated
objects consistent.

Later keyframes and videos use **only the final confirmed character and scene cards**. If the user
reorganizes or replaces a grouping, do not keep using the superseded old cards.

### 4. Shot List & Shot Contract

Break the confirmed script into executable shots. Each shot defines: final video time range, integer
duration, subject, character-card mapping, scene-card mapping, action, spatial relations, composition,
camera movement, dialogue or narration timing, keyframe requirements, transitions, continuity handoff, and
the precise prompt elements that must carry into image and video generation.

- When original dialogue runs under 5 seconds, **merge adjacent continuous beats**; every MiniMax-H3 shot
  stays within 5–15 integer seconds.
- Every prompt must explicitly list the relevant characters: narrator, each dialogue speaker, every
  character reference image, scene reference image and keyframe reference image.
- State which characters appear and which do not. **All dialogue and narration must be preserved verbatim.**

### 5. Keyframe Generation

Keep the keyframe step for now. Each executable video shot produces one **16:9 keyframe master image** whose
interior consists of **three horizontally arranged 9:16 vertical keyframes**; the three sub-keyframes
correspond to different content of the same shot, organized in the order **space establishment / main action
/ result or emotional closure**. They share the same character, scene and prop continuity, but composition
angle, subject emphasis and visual information must be clearly differentiated. Keyframes must reflect the
shot's actual composition, subject position, action starting point and continuity handoff. Character identity
comes from the final character cards, world and layout from the final scene cards, shot composition from the
shot list.

For live-action realistic projects, keyframes must look like solid photographic reference images or a
continuity storyboard: stable human structure, believable clothing physics, natural expression — no
illustration feel, toy feel, waxy skin, posterization, or three panels that are merely repeated close-ups.
**Check keyframes before video generation.**

### 6. Image Generation

Use `Design Image 2` at 2K by default to generate character cards, scene cards, keyframes and shot images.
Use the confirmed reference characters, preserving identity, subject count, scene geography and required
visual features. For live-action realistic projects, prompts must explicitly push toward photographic
realism: film still / continuity reference / casting-photo language, real lighting, natural skin texture,
visible pores and fine hair, believable fabric folds, correct lens perspective and restrained colour
grading. Do not add unrequested text, titles, watermarks or background elements, and do not let results
drift into over-retouched AI beauty shots, illustration or CG poster style.

### 7. Video Resolution Confirmation

Before generating any video, **ask the user** to choose `2K` or `768P`. Record the choice as a production
lock and use the same confirmed resolution for every shot in the episode. Never choose, change or mix
resolutions silently after confirmation.

### 8. Video Generation

→ Template: `scene-prompt-templates/h3-video-prompt-template.md`

Use `MiniMax-H3` at the confirmed resolution to generate each confirmed shot at 5–15 integer seconds.
**A single video task or single shot must count its timecode from `00:00`**, not from the upstream
storyboard segment time.

When the shot list requires keyframes, use the three-panel keyframe master image as the shot's visual anchor
while binding the matching character and scene cards. Preserve character, world, action, camera intent,
dialogue timing and visual style.

**8.1 Assembly order**: for shots with multiple characters, transitions or continuity constraints, assemble
the prompt in fixed segment order rather than as one prose paragraph — shot purpose and exact time range;
locked identity sources; live-action realism target; narration-mapped visuals and dialogue-mapped visuals;
subject blocking; action beats and emotional states; composition and camera movement (including in-shot
cuts, push-ins, focus pulls, occlusion reveals or spatial transitions); dialogue, narration and exact
lip-sync ownership; continuity constraints; negative constraints.

**8.2 Failure handling**: keep successful shots, analyse the cause, then **retry only the missing shot
once**; if it still fails, switch only that shot to another compatible available model. Do not redo the
whole project, retry the same model repeatedly, or change the shot topology.

**8.3 Causality review gate (STEP-C, mandatory before submitting any shot)**: after each shot prompt's
**first draft**, run the independent causality review from `causality-chain-rules.md` — every character
action must form a stimulus → perception → reaction → action → camera-handoff chain. Output the
per-action checklist (✅/❌); rewrite every ❌ line (二次优化) and re-review, max 2 rounds; if the chain
still does not fit the shot duration, delete secondary actions rather than compress links. A shot prompt
is submitted to `MiniMax-H3` **only when its checklist is all ✅**. This gate also applies to the step-4
shot contract, where the action/causality chain is first written down.

### 9. Assemble the Final Video

Order shots by the **written shot numbers**, not by canvas return order. Merge into the final video, then
read that final video's **real media duration, real shot boundaries and real picture-end time** as the
**only time basis** for the narration track. Do not split audio, analyse dialogue or mix here.

### 10. Final Narration Generation

→ Template: `scene-prompt-templates/seedaudio-final-track-prompt-template.md`
(**must read this template first and follow its structure exactly**)

Extract the final video's real timeline, verify narration against picture only, and form the final
narration table: precise start/end timestamps; speaker role; verbatim narration lines; source type
(Seed Audio narration / absolute silence); time corrections derived from the final video.

The text field sent to Seed Audio must contain the template body, all character voice descriptions, all
timestamps, all silence intervals and all narration lines, **verbatim and complete**; do not compress it
into a short generalized prompt.

This flow does not split the original video audio, does not keep the original video dialogue as an audio
source, performs no dialogue ducking, and does not apply post-hoc speed changes, time stretching or
re-cutting alignment to narration segments; it produces no mixed audio-video. Intervals without marked
narration stay in **absolute silence**, and total audio duration equals the final video's real duration.

### 11. Delivery

Output the **final merged video, subtitles and Seed Audio narration track** as **three independent
deliverables**. Do not mix the narration track back into the video and do not produce an extra remixed
version. Generate subtitles primarily from the final synced video and narration script; when the user asks
for SRT or burned-in subtitles, output them against the final merged video's real timeline.

---

## Output Checklist

- Confirmed creative direction and short-drama premise
- Script, narration, dialogue, scene breakdown and time structure
- Final 16:9 pure-white character cards (left facial close-up + right three-view half-body)
- Final 16:9 pure-white people-free scene cards
- 9:16 keyframes and shot contracts
- 2K integer-second images, plus video assets from MiniMax-H3 (or a user-chosen model that passed the
  capability check)
- One Seed Audio standalone narration track synced to the final video's real timestamps
- Final merged video, plus SRT or burned-in subtitle version when requested

## Verification Checklist (before delivery)

- [ ] Continuity: character identity, costume, props, wetness, wounds and spatial handoff do not jump
- [ ] Lip-sync: only the designated speaker mouths words; characters stay closed-mouth during narration
- [ ] Composition: matches the three-panel keyframes; no unrequested text or watermarks
- [ ] Pacing: every shot is 5–15 integer seconds; total duration meets the target
- [ ] Dialogue ownership: speakers correct, lines verbatim unchanged
- [ ] Final duration: narration track total = final video's real media duration
- [ ] Resolution: uniform across the episode at the user-confirmed value
- [ ] Deliverables: video / narration track / subtitles remain three independent files, never remixed
- [ ] Causality: every shot prompt passed the STEP-C causality checklist (all ✅) before submission;
      no bare result-only action descriptions remain

## Boundaries

Never silently change confirmed character identity, scene geography, speaker ownership, script text, shot
order or user-selected output constraints.
