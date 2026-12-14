# Co-op Game Intro Generator · Production Workflow

> Source: MiniMax Design official skill `co-op-game-intro-generator` v0.2.2, integrated into minimax_h3.
> Use: produce a reusable two-player co-op game **menu intro / opening animation** from player names,
> a game title, a visual style and optional character reference images.
> Templates: `scene-prompt-templates/coop-intro-confirmation-image-template.md` (STEP 3/4) and
> `scene-prompt-templates/coop-intro-video-prompt-template.md` (STEP 6).

## Scope

**For**: game concept videos, social-media openings, character-led menu animation — a repeatable,
platform-ready workflow for two-player co-op game menu intros.

**Not for**: playable game development, complex multi-page UI systems, exact commercial logo replication,
or generic character-free title sequences.

## Required reference files

These two templates are **mandatory runtime inputs**, not optional background material:

- STEP 3 (build the confirmation-image prompt) and STEP 4 (generate the confirmation image) →
  `scene-prompt-templates/coop-intro-confirmation-image-template.md`
- STEP 6 (refill the final video prompt) → `scene-prompt-templates/coop-intro-video-prompt-template.md`

If either template is missing, **stop and state that the skill package is incomplete**. Do not improvise a
different prompt structure.

Other layout rules carried over from the source skill:

- Runtime prompt templates live in `references/` and must be loaded by path — never rewritten from memory.
- Do not hardcode project output paths; use the paths returned by the generation/editing tools.
- **Wait for user approval of the confirmation image before generating the final video.**

---

## STEP 1 · Collect the visual style

Ask the user to pick a preset style or type a custom one. The chosen style has the **highest priority**: it
controls the colour system, background texture, character rendering, costume direction, UI colours, button
and icon style, typographic texture and overall mood.

If the user is unsure about the style, give short style examples first — **do not generate directly**.

## STEP 2 · Collect player and game information

Collect:

- PLAYER 1 name
- PLAYER 2 name
- Game title
- Optional PLAYER 1 character reference image
- Optional PLAYER 2 character reference image

When the user uploads character images, use them **only for identity mapping**: recognizable face shape,
hairstyle, glasses, relative facial proportions and personal traits. Do **not** inherit photographic
realism, real skin texture, real-world lighting, camera quality or the source-image style — unless the
user's chosen style explicitly requires realism.

## STEP 3 · Build the confirmation-image prompt

Load and follow `scene-prompt-templates/coop-intro-confirmation-image-template.md` as the mandatory prompt
skeleton. Fill every placeholder field in order and keep the fixed menu framework unchanged.

The filled prompt must preserve:

1. 16:9 horizontal game main-menu composition
2. Two centred playable characters
3. Player info card at the top left
4. Vertical menu on the right
5. **Continue** as the primary visual focus
6. Game title rendered with clear, readable original title treatment
7. UI, icons, buttons, typography and decorative elements all tied to the same colour system
8. Identity anchors taken from the uploaded character references

The chosen style may change rendering method, materials, textures, visual motifs, light-and-shadow mood, UI
material language and typographic appearance — but it must **not** change the layout hierarchy or menu logic.

## STEP 4 · Generate one confirmation image

Generate **one** confirmation image from the filled template only. This image is a high-cost decision
checkpoint for confirming style, layout, identity mapping, text readability and UI direction.

Do **not** generate the final video in the same step.

## STEP 5 · Wait for approval or revision

Wait for the user to approve the image. If the user changes style, names, game title, identity, layout
readability or visual direction, return to STEP 3 and regenerate the confirmation image.

Continue **only after explicit approval**.

## STEP 6 · Refill the H3 video prompt

After approval, load `scene-prompt-templates/coop-intro-video-prompt-template.md` and refill it with:

- The confirmation image as UI / layout reference
- PLAYER 1 and PLAYER 2 names
- Game title
- Uploaded identity references, if any
- The confirmed visual style and colour language
- Final UI copy
- Timeline events and motion directions
- Negative constraints

The video prompt must keep the **fixed event framework** while rewriting all visual treatment into the
user's chosen style.

**Causality gate (STEP-C)**: character actions in the refilled video prompt must follow
`causality-chain-rules.md` — stimulus → perception → reaction → action → camera handoff. After the first
draft, output the per-action checklist; rewrite any ❌ line and re-review before STEP 7.

## STEP 7 · Generate the final video

Generate the final two-player game intro video **only after** the confirmation image is approved. The final
output must stay tied to the confirmation image and the identity references.

## STEP 8 · Fix common failures

| Symptom | Fix |
|---------|-----|
| Text unreadable | Reduce on-screen text and strengthen typographic constraints |
| Character identities swapped | Reinforce player positions, name mapping, costume anchors and colour mapping |
| Face drift | Reuse the uploaded references, state identity anchors explicitly, and render faces into the chosen style |
| Style weakened | Rewrite the style fields — Overall Style, Color Palette, Character Style, Background, Game UI, Buttons, Icons, Typography — **without changing the fixed framework** |

---

## Trigger examples

**Should trigger**

- "Make a co-op game intro with two player names and a menu screen."
- "帮我做一个双人游戏主菜单开场视频。"
- "Use H3 to create a two-player game menu animation."

**Should not trigger**

- "Build a playable co-op game prototype."
- "Create a generic logo-only title sequence."
- "Design a complex multi-page game settings UI."
