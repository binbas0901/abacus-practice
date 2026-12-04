# Arithmetic drills — polish to the Level-1 bar (spec)

Audit + improvement spec for the **arithmetic drills** (`startDrill`, modes `visual` /
`listen` / `flash`) that drill every level above Level 1 (friends-of-5/10, two-digit,
three/four-digit, long rows, mental math). These predate the Level-1 polish and are
reviewed here against the bar set by **Read the beads** / **Make the number**
(`ReadTeach` / `MakeTeach`, app.js ~line 2474) and the opening **lesson** (`renderLesson`).

**Scope of this doc:** analysis + engineer-ready recommendations only. No source was
edited. Audio lines are described for a later step to record.

---

## TL;DR — the one big gap

Level-1 practice is **no-fail in the moment**: a wrong tap keeps the child *on the same
problem* with help (count-together → hint → retry) and a 6.5 s stuck-timer where Juni
demonstrates, then the child tries again. The child never leaves a problem unsolved
(`waitBead` / `waitRead`, app.js ~2509 / ~2539).

The arithmetic drill's **first pass is a quiz**: a wrong answer is marked "Not quite",
recorded as a miss, and the drill **moves straight to the next problem** — no retry, no
hint, no "Show me", no stuck detection (`submit()` wrong branch, app.js 2279–2296 →
`next()`). The in-the-moment teaching (`showMe` / the fix pass) only exists **after** the
whole set, and in plain drills it is an **optional button** the child can skip. So a
6-year-old who is stuck gets a row of "Not quite"s and only meets help once the set is
over (or never). **Closing that gap is the heart of this spec.**

---

## How the drill works today (what I found)

**Entry points.** `startDrill(m, n)` (app.js 1977) runs two ways:
1. **Structured practice** (`Practice.on`, via the door / level flow) — reading / listening /
   flash / mental. On `finish()` it **auto-polishes**: any misses re-queue into a fix pass
   (`reviewing=true`) that must reach all-correct before the set is credited
   (app.js 2362–2371). No standard summary.
2. **Plain drill** (`Practice.off`, e.g. "Play again", door drill node) — `finish()` shows
   the summary with an **optional** "Polish these with Bix" button (`#fixBtn`,
   app.js 2402–2405). The child can tap **I'm done** / **Play again** and skip all polishing.

**Problem flow.** `presentProblem()` (2016): shows the sum (visual tiles / listen card /
flash card), sets a **silent** per-problem instruction via `JB.setBase(baseLine())` (2024 —
text only, Juni does not speak it except the mode intro and, in Listen, the read numbers).
`#showMeBtn` is shown **only** `reviewing && !LT` (2019) — hidden in the whole first pass.

**Right answer** (`submit()` 2263–2278): "Yes!", optional method praise/correction
(`methodFeedback`, 1877 — beads only, fires only on a *correct* answer), Juni verdict clip,
Bixi cheer (`reactVoice`), feeds Bixi's snack bar (`feedBixi`), advances.

**Wrong answer, first pass** (2279–2285): `feedStreak=0`, "Not quite", Juni "That's okay.
We'll polish it together.", Bixi commiserate, `record(p,false)`, **900 ms wait → `next()`**.
No retry, no demo, no hint.

**Wrong answer, fix pass** (2286–2293): *this* is the good path — red bead, "Let's watch the
beads together" → `showMe(p)` (animated bead-by-bead solution, `playSolution` 2440 /
`showMeHere` 2638) → re-present the **same** problem. Effectively no-fail, but reachable
only in the fix pass.

**Bixi "makes the slip" interlude** (`hasInterlude` / `L.phase==='help'`, app.js 1391–1500):
**lesson-only.** It never runs in drills. In drills Bixi is a reacting sidekick + snack bar.

**Mastery** (`checkMastery`, 2300): last-20 rolling, ≥80% over ≥2 days. First-pass misses
are recorded and count against it; polishing sets `p._fixed` but records **no** success. So a
struggling child is unhelped *and* penalized toward advancement.

**SpeedPanel** (2124): solid. Per-child speed for Listen/Flash, gear to adjust mid-set,
"Try it" preview, tortoise/hare art. No concerns — leave as is.

---

## Where the drills fall short of the Level-1 bar

| # | Area | Level-1 bar | Drill today | Severity |
|---|------|-------------|-------------|----------|
| 1 | **No-fail / mistakes** | Stay on the problem, help until right (`waitBead`/`waitRead`) | Marked wrong → next problem; help only after the set, optional in plain drills | **High** |
| 2 | **Hints / "show me how"** | Count-together, hint highlight, 6.5 s stuck→demo | `#showMeBtn` hidden in first pass; no stuck timer; no hint | **High** |
| 3 | **Encouragement / Juni+Bixi presence** | Juni *speaks* every prompt; Bixi pipes up | Per-problem instruction is silent text; Juni voice only on mode-intro + verdicts | Medium |
| 4 | **Reviewing missed problems** | n/a (never misses) | Good fix pass exists, but **optional/skippable** in plain drills | Medium |
| 5 | **Bixi "help me fix it"** | Signature warm interlude in the lesson | Absent from drills | Low–Med |
| 6 | **Listen replay cap** | Read-the-beads re-asks freely | Listen "say it again" is **once only** (`p._replayed` guard, 2080/2088/2101); Flash re-flashes freely | Medium |
| 7 | **Mastery penalty** | Teaching advances by session, misses don't block | First-pass misses count against 80%/20; polish adds no success | Medium |

---

## Recommendations (engineer-ready, reuse-first)

Build in scoped slices, in order. Each reuses existing machinery; nothing below needs new
DOM or CSS, and all audio is additive.

### Slice 1 — In-the-moment no-fail (the core). *High priority.*
Make a first-pass miss behave like the fix pass instead of jumping to `next()`. In
`submit()` (app.js 2279–2296), the `!reviewing` wrong branch currently records the miss and
calls `next()`. Change it to a **"second chance then show"** loop, mirroring the fix branch:

- **First miss on a problem:** keep the child on it. Juni: *"Not quite — have another try."*
  Clear the entry (`Tool.reset()` / `setEntry('')`), re-arm input (`Tool.setReady(true)`),
  **reveal `#showMeBtn`** (see Slice 2). Do **not** advance. Track an attempt counter on the
  problem (e.g. `p._tries`).
- **Second miss (or child taps "Show me"):** run the existing teaching beat verbatim from the
  fix branch — red bead, `JB.say("Let's watch the beads together.", 'j_showme', 0)` →
  `await showMe(p)` → `presentProblem()` to retry the same problem. This is **already
  written** at 2286–2293; factor it into a small `teachAndRetry(p)` helper and call it from
  both places.
- **Record the miss once** (on the first wrong answer, as today) so mastery still reflects
  first-try accuracy — but see Slice 6 for the follow-up success record. The problem is only
  counted "done" / advanced once answered correctly (set `results[idx]=true` on the eventual
  correct answer, like the normal right path).

This makes every problem no-fail in the moment, in all three modes, and keeps the
after-set fix pass as a natural no-op (nothing left unfixed). It reuses `showMe`,
`showMeHere`, `playSolution`, and the existing red-bead strip treatment.

### Slice 2 — "Show me" available when stuck. *High priority.*
Two changes, both small:
- **Unhide `#showMeBtn` during the first pass once the child has struggled.** Today line 2019
  gates it on `reviewing`. Instead, reveal it after the first miss on a problem (`p._tries>=1`)
  — so it appears exactly when a child needs it, not before (keeps the "try first" intent).
  `#showMeBtn`'s handler (2424) already calls `showMe` and resets beads cleanly; it works in
  the first pass with no other change.
- **Add a gentle stuck-timer**, mirroring `waitBead`'s 6.5 s (app.js 2519). In
  `presentProblem()`, after the problem is armed and `Tool.setReady(true)`, start a timer
  (cleared on submit / mode re-arm / exit). On fire, don't fail the child — just **surface
  help**: Juni *"Want me to show you?"* and reveal `#showMeBtn` (or auto-run `showMe` after a
  longer beat). Only for `visual` (and `listen`/`flash` **after** the number has been
  presented and input is live — guard on `!locked`). Keep it generous (≈7–8 s) and off during
  `LT` (level test) and `demoing`.

### Slice 3 — Juni speaks every prompt (presence/warmth). *Medium.*
In Level-1, Juni voices each prompt ("What number is this?", "Can you make 5?"). In drills
the per-problem line is silent (`JB.setBase`, 2024). Give `visual` and `flash`-answer prompts
a spoken Juni line on the **first problem of a set** and occasionally after (every 2–3, like
Bixi's cadence at 2577), rather than every problem (avoids nagging a fast child). Reuse a
small rotating key pool like `PR_YES`/`PR_BIX`. Keep Listen as-is (Juni already reads the
numbers). New lines below.

### Slice 4 — Make polishing non-skippable in plain drills (or strongly led). *Medium.*
Structured practice already auto-polishes (2362). Plain drills offer `#fixBtn` but let the
child leave via **I'm done** (`#homeBtn`, 2426) / **Play again**. Options, least to most
invasive:
- (a) When `toFix.length`, make the **fix pass the default** `#againBtn` action and keep
  "I'm done" present but secondary (visual de-emphasis only — no logic change beyond button
  prominence). *Recommended — low risk, preserves the child's exit.*
- (b) Auto-enter the fix pass on `finish()` for plain drills too (match Practice), summary
  shown only after all-correct. *Higher behaviour change; confirm with product before doing.*

With Slice 1 in place, misses are already largely resolved in-pass, so (a) is usually enough.

### Slice 5 — Optional: a Bixi "help me" moment in drills. *Low–Med, do last.*
Port the lesson's `L.phase==='help'` warmth (1480) into drills as a **once-per-set** beat:
after a clean correct answer mid-set, Bixi occasionally lands a visibly-wrong bead value
(`bixiWrongValue`, 1394) and the child is invited to fix it. Reuse `bixiWrongValue`,
`Fun.Mascot.react`, and the Bixi voice path. Gate behind `settings.bixiMistakes!==false`
(same flag as the lesson, 1392) and keep it rare so it stays delightful, not repetitive.
Only attempt after Slices 1–3 ship and QA clean.

### Slice 6 — Fairer mastery under no-fail. *Medium (ships with Slice 1).*
With in-the-moment retries, decide how a *polished* problem counts. Recommended: keep the
first-try miss in `hist` (so mastery still measures genuine first-try skill) **but** once the
child reaches the correct answer after help, append a lightweight success marker so a child
who learns within the set isn't permanently stuck below the 80%/20 gate. Simplest: on the
eventual correct answer after a miss, `record(p, true)` in addition to the earlier
`record(p,false)` — tune by watching `checkMastery` behaviour. Confirm the intended policy
with product (measure first-try accuracy vs. reward learning-within-set) before finalizing.

### Leave alone
SpeedPanel, the snack bar (`feedBixi` — already no-punish, 2223), the verdict styling
("Not quite", never red, gentle wobble, 2191), `methodFeedback` praise on correct answers,
and the summary/`sumBeads` bowl. All already meet the bar.

---

## New Juni / Bixi lines to record (another step owns audio)

Describe-only; keys are suggestions matching existing naming (`j_*` Juni, `b_*`/`bx_*` Bixi).

| Key (suggested) | Speaker | Text | Used where |
|---|---|---|---|
| `j_try_again` | Juni | "Not quite — have another try." | Slice 1, first miss (replaces silent re-arm) |
| `j_offer_show` | Juni | "Want me to show you?" | Slice 2, stuck-timer / Show-me offer |
| `j_prompt_solve1` | Juni | "Solve it, then tell me the answer." | Slice 3, Look/Flash prompt (variant) |
| `j_prompt_solve2` | Juni | "Work it out — you've got this." | Slice 3, Look/Flash prompt (variant) |
| `j_prompt_beads` | Juni | "Move the beads, then tap Check." | Slice 3, Look prompt when beads tool is active |
| `bx_encore1` | Bixi | (wordless cheer / "Keep going!") | Slice 3, occasional mid-set pipe-up (reuse `bx_try_*` if preferred) |
| `b_help_me` | Bixi | (sheepish "Oops — can you fix mine?") | Slice 5 interlude (or reuse lesson `bixi_wrong`) |

Reuse where possible instead of recording new: `j_showme` (already used by `showMe`),
`PRAISE_TEXT`/`j_praise_*`, the Bixi `b_react_*` pools, and `PR_YES`/`PR_BIX`.

---

## Suggested build order (one scoped slice at a time)
1. **Slice 1 + 6** (no-fail loop + mastery policy) — biggest payoff; factor `teachAndRetry(p)`.
2. **Slice 2** (Show-me in first pass + stuck-timer).
3. **Slice 3** (spoken prompts).
4. **Slice 4a** (lead the fix pass in plain drills).
5. **Slice 5** (Bixi interlude) — only if 1–3 QA clean.

Record each decision/open question as you go. Open questions flagged above: Slice 4 (a vs b),
Slice 6 (mastery policy), Slice 5 (cadence).
