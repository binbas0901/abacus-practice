# Mental math (anzan) — teaching review & improvement spec

Analysis of how "Bix Abacus" currently teaches **anzan** (mental abacus) to a 6–8 year
old, and concrete, reuse-first recommendations to scaffold the hardest part: the
**beads → mental** transition. Analysis only — no source files were changed.

Scope: the three flash/anzan content nodes — `anzan` (L3), `anzan_more` (L4, 5 numbers),
`anzan_2d` (L5, two-digit) — plus the Mental Math practice *mode* that sources its
problems from them (`anzanForLevel`). Root files are authoritative; `preview/` holds a
stale duplicate and was ignored.

---

## TL;DR

The transition from moving real beads to visualizing them is **not taught**. A rich,
well-written scripted anzan lesson already exists in `audio/lessons.js` (picture the
beads, watch them slide, your turn, keep the picture still) — but it is **dead content**:
the flash-node code path never runs it. In practice a child taps through one or two
narrated *text* cards and is dropped straight into fast-flashing numbers with the abacus
hidden. There is no bead picture, no fading of the board, no slow warm-up. The gating
(mental math only unlocks after physical fluency) and the per-child speed control are
sound, but the default pace is the same for a first-timer as for a fluent child.

The highest-value, lowest-cost fix is to **wire the lesson that already exists** and add
a **fade-the-board** scaffold and a **slower first exposure**, all by reusing mechanisms
the app already has.

---

## How it works today (what the code actually does)

**Gating (good).** `anzanEligible()` is true only once the child has mastered the
`combined` skill (both friends together) — `app.js:81`. Until then Mental Math is not
offered; `levelModes()` adds `'mental'` only when eligible (`app.js:83`). So a child
always has real bead fluency before any mental work. Keep this.

**The lesson jumps straight to flashing.** For a flash node, `startLesson` builds only
the **intro text pages** from the curriculum `intro` string (`lessonPages`, `app.js:1345`
→ uses `n.intro`, not the scripted lesson). Juni narrates each card
(`intro_<nodeId>`, `app.js:1414`). On the last card the button reads **"Start"**
(`app.js:1412`), and `advanceLesson` then does:

```
// app.js:1644
if (n.kind==='flash'){ node(n.id).lesson=true; saveProgress(); stopVoices();
                       return startDrill('flash', n); }   // "the card IS the lesson"
```

i.e. it sets the node learned and goes **straight into the drill**, never entering the
`watch` / `your_turn` / `close` phases.

**The scripted anzan lesson is never reached (dead content).** `audio/lessons.js`
defines full teaching scripts for `anzan` (lines ~596–643), `anzan_more` (~713–753) and
`anzan_2d` (~895–927), e.g. `l_anzan_watch1` *"Picture 5. Add 2. See the two little
beads slide up. Now the picture shows 7."*, a Bixi aside `l_anzan_bixi`, a your-turn
`l_anzan_turn1`, and a close `l_anzan_close` *"The picture lives in your head now. Slow
and clear comes first."* These are only consumed in the `watch`/`guided`/`done` phases
(`app.js:1438, 1478, 1504`), which flash nodes **bail out of before reaching**
(`app.js:1644–1645`). So none of this teaching ever plays. The recorded clips likely
exist in `clips_lesson/` but are orphaned on the flash path.

**No bead-visualization scaffold in the drill.** The drill deliberately refuses to show
the abacus in flash mode — `switchTo(kind){ if (kind==='beads' && mode==='flash')
return; }` (`app.js:1846`). There is no ghosted/faded board, no "picture 5" animation,
no bridge. The child sees numbers pop in `#flashNum` one at a time with +/− signs
(`flash()`, `app.js:2180`) and then answers on keypad or beads (`app.js:2185`). The only
abacus the lesson ever animates (`lessonAb`, used by the `watch`/`your_turn` phases) is
never invoked for anzan.

**Pacing.** Default `flashSec` = **1.0s** per number, `flashGap` = 0.2s (`app.js:14`);
range 0.3–3.0s (`app.js:35`). A node may ship its own pace — `anzan` uses the 1.0s
default, `anzan_more` 1.0s, `anzan_2d` 1.5s (`curriculum.js:113,141,166`) — but only
"until someone picks one" (`flashSeconds()`, `app.js:1962`). The speed gear
(tortoise/hare) is available on Listen and Flash sets (`app.js:1999`) and is a child-
owned decision (no grown-up gate). A set is **10 problems**, a mode needs **7 sets**
(`MODE_SESSIONS=7, SET_LEN=10`, `app.js:68`). Number count climbs sensibly: 3 → 5 → 3×2-digit.

**Data gap.** `anzan` (L3) has **no `demos`/`guided`** pairs (`curriculum.js:107–113`),
unlike `anzan_more`/`anzan_2d`. So even if the lesson were wired, L3 has no "your turn"
material. Also the `watch` renderer reads only the **first** number in a step's text as
the bead target (`app.js:1439`), which fits the single-value beads lesson but not the
anzan scripts, which describe a *running sum* ("Picture 5. Add 2 … shows 7").

---

## Assessment: where a 6–8 year old flounders

1. **The cliff.** The child goes from hands-on beads to "hold the whole sum in your head,
   numbers gone in 1 second" with nothing in between. For this age that is the single
   biggest failure point — working memory + a brand-new visualization skill + time
   pressure, all at once.
2. **No picture is ever built.** The one thing that makes anzan learnable — *seeing* the
   beads move in the mind — is scripted but never shown. "Close your eyes and picture the
   abacus" only works if the child has first been guided to form that picture.
3. **Too fast by default.** 1.0s/number is a fluent pace. A first-timer needs ~2–2.5s and
   a visible model. The slow option exists but is hidden behind the gear and off by
   default, so most children meet the hard version first.
4. **No "your turn" bridge.** There is no half-step where the child does a mental add with
   a bead picture still available, before the picture is taken away.
5. **Silent on recovery.** When the picture collapses mid-row (very common), there is only
   "Try again" at full speed; nothing says *slow down / use fewer numbers / picture it
   again*.

The good news: items 1, 2 and 4 are largely solved by **content that already exists** —
it just needs wiring. Item 3 is a one-line default change plus an auto-ramp.

---

## Recommendations (reuse-first, one scoped slice each)

Ordered by value-per-effort. Each is independently shippable.

### R1 — Wire the existing anzan lesson before the first flash set (biggest win)
Route a flash node's **first-time** lesson through the scripted `watch → your_turn →
close` phases (which animate `lessonAb` and let the child move real beads), *then* into
the drill — instead of bailing at `app.js:1644`.
- **Reuse:** the `watch` phase renderer (`app.js:1437`), the `your_turn`/guided handling
  (`app.js:1478`), the `close` done card (`app.js:1504`), and `lessonScript()`
  (`app.js:1383`) — all already built and already have recorded Juni lines.
- **Trigger:** only when `!node(n.id).lesson` (first time). Repeat visits keep today's
  straight-to-drill behavior via `startFlash` (`app.js:941–944`), so daily practice stays
  fast — matches the "card IS the lesson" intent for returning children, but gives a real
  first lesson.
- **Watch-step fix:** the anzan watch steps describe a running sum, which the current
  single-value animation (`app.js:1439`) can't show. Two options: (a) add an optional
  `from`/`to` (or `showValue`) field per watch step so the animation plays *start → +term
  → total* on `lessonAb`; or (b) restructure each anzan watch step to one value and let
  Juni's narration carry the "add". Option (a) is truer to anzan and reuses `lessonAb.move`.

### R2 — "Fade the board" scaffold (teaches the picture, not just names it)
During the wired lesson, show `lessonAb` solid for the first watch step, **ghosted**
(reduced opacity) for the second, and **gone** for "your turn" — so the child literally
watches the board become a mental image.
- **Reuse:** `lessonAb` / `DemoAbacus` is already on the lesson screen; add a CSS opacity
  class toggled per `watchIdx`. No new component. This is the concrete realization of
  "Close your eyes and picture the abacus."

### R3 — Slow, auto-ramping first exposure
Make the **first flash set** run slower regardless of saved speed, then ramp toward the
node/child default over the first few sets.
- **Concrete:** first set 2.5s, second 2.0s, third 1.5s, then the node/child value. Clamp
  to the existing 0.3–3.0 range.
- **Reuse:** `flashSeconds()` (`app.js:1962`) already chooses node vs. child pace; add a
  "first N sets" ease without touching `settings.flashSec` (so the child's saved choice
  and `flashOwn` are untouched). Drive the ramp off `modeDone(id,'mental')`
  (`app.js`), which already counts completed sets.
- **Default:** also raise the shipped `anzan` default toward **2.0s** for L3
  (`curriculum.js:113` currently inherits 1.0s) — first mental node should not be the
  fastest.

### R4 — "Picture it" half-step in the drill (optional, heavier)
For the **first one or two mental sets only**, allow a faint ghost board behind the answer
area while the child works, then remove it. This is the intermediate rung between "beads
visible" and "nothing visible."
- **Reuse:** the answer-on-beads tool already exists (`app.js:2185`); gate a low-opacity
  board on first sets, then enforce today's "never reveal the abacus" rule (`app.js:1846`)
  from set 3 on. Mark as risky → real QA before ship (per your build rule).

### R5 — Fill the L3 data gap
Add `demos`/`guided` pairs to the `anzan` node (`curriculum.js:107`) so the wired lesson
(R1) has "your turn" material at L3, matching `anzan_more`/`anzan_2d`. Keep them add-only
and inside `maxTotal:99`, e.g. `demos:[[5,2],[6,3]]`, `guided:[[4,3],[7,2],[5,4]]`.

### R6 — Recovery nudge on a missed mental row
On a wrong answer in flash mode, have Juni offer the slow path once ("Let's picture it
slower") and visibly bump `flashSec` up one step for the retry.
- **Reuse:** the retry path (`#flashAgain`, `app.js:2187`) and `SpeedPanel.set`
  (`app.js:2129`). Small, low-risk.

---

## New Juni lines needed (id + text; audio owned by a later step)

The core teaching lines **already exist** (`l_anzan_open/watch1/watch2/bixi/turn1/close`
and the `_more`/`_2d` variants in `audio/lessons.js`). These are the **new** lines the
scaffolding above needs. IDs follow the existing `l_<node>_*` convention; keep them in the
lesson TSV / manifest.

Fade-the-board (R2):
- `l_anzan_fade1` — "Watch the beads one more time… now they go a little see-through."
- `l_anzan_fade2` — "The board is fading. Try to keep seeing it inside your head."
- `l_anzan_fade_gone` — "The board is gone now — but your picture stays. That's anzan!"

Slow first set (R3):
- `l_anzan_slowstart` — "The first few are nice and slow. We'll speed up when you're ready."
- `l_anzan_speedup` — "You've got it — let's make them a tiny bit quicker now."

Your-turn bridge for L3 (R1/R5), to match the `_more`/`_2d` pattern:
- `l_anzan_turn2` — "One more. Picture 4. Add 3 in your head. What do you see?"

Recovery (R6):
- `l_anzan_retry_slow` — "No worries — let's picture that one again, slower."
- `l_anzan_retry_fewer` — "Let's do it with fewer numbers first, then build back up."

(If R4 ships) ghost-board working aid:
- `l_anzan_ghost` — "Here's a faint board to help. Soon you won't need it at all."

---

## Pacing suggestions (summary)

| Node | Numbers | Today's pace | Suggested first-exposure | Steady pace |
|------|---------|--------------|--------------------------|-------------|
| `anzan` (L3)   | 3   | 1.0s (inherited) | 2.5 → 2.0 → 1.5s ramp | 1.5–2.0s |
| `anzan_more` (L4) | 5 | 1.0s | 2.0 → 1.5s | 1.0–1.5s |
| `anzan_2d` (L5) | 3×2-digit | 1.5s | 2.5 → 2.0s | 1.5s |

- Keep `flashGap` ≥ 0.3s for first exposure (more "settle" time between numbers than the
  current 0.2s); the gap is where the child re-forms the picture.
- Keep the child-owned speed gear exactly as is; the ramp should ease the *default*, never
  override a speed the child has chosen (`settings.flashOwn`).
- Keep set length at 10 but consider a shorter **first** mental set (e.g. 5) so the first
  success comes sooner; reuse `SET_LEN` with a first-set override.

---

## Open questions

- Do the recorded clips for the dead anzan lesson lines still exist in `clips_lesson/`?
  If so R1 is almost free; if not, they need recording.
- R1 watch-step animation: option (a) new `from/to` field vs (b) restructure steps —
  which does the audio/lesson-build pipeline (`build_lesson.py`) prefer?
- Should the fade (R2) also appear on *review* visits, or only the first lesson?
- Is a ghost-board working aid (R4) desirable, or does it undercut "real" anzan? (It is
  the most pedagogically debatable item here.)
