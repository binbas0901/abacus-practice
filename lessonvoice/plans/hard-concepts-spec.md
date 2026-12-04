# Hardest Concepts — Teaching Review + Revised Scripts

Scope: analysis + draft script only. **No source file is edited by this document.** Where a
change can only be made in code (e.g. `curriculum.js explain()`), it is described, not applied.
Target child: ages 6–8. Lessons reviewed: `combined`, `two_digit`, `three_digit`,
`four_digit`, `rows_2d`.

---

## 0. How these lessons are actually driven (read this first)

This matters because **half of each node's scripted dialogue in `audio/lessons.js` never
reaches the screen**, and the live teaching comes from a different place than you'd expect.

For every one of these nodes (`kind` is a demo node, not `numbers`/`flash`), the flow in
`app.js renderLesson` / `advanceLesson` is:

| Phase | What plays | Text source | Voiced by |
|---|---|---|---|
| `intro` | "New skill" card(s) | **`node.intro`** in `curriculum.js` (not lessons.js) | `intro_<nodeId>` (Juni) |
| `demo` ×N | "Watch k of M", beads move | **`C.explain(total, delta)` step `.say`** (curriculum.js) | per-step keys (`t+i.*`, `t+fc.*`, `c+.*`…) |
| `guided` ×M | "Your turn k of M" | `guidedText()` (generic) | first turn only: `l_<id>_turn1`; else generic `juni_turn` |
| `help` | Bixi slips, child fixes | **lessons.js** `bixi_wrong` / `ask_help` / `bixi_thanks` `.text` | `l_<id>_slip` / `_help` / `_thanks` |
| `done` | celebration | hard-coded | `l_<id>_close` |

Consequences, verified in code:

- **`l_<id>_open`, `l_<id>_watch1`, `l_<id>_watch2` are dead for these nodes.** The `watch`
  phase (`renderLesson` line ~1438, `advanceLesson` line ~1645/1648) only runs when
  `n.kind==='numbers'` (the `beads` node). So the carefully written "We have 6. Add 7. The
  big friend of 7 is 3…" watch lines are recorded but **never shown or heard** here. The real
  demo narration is generated live by `explain()`. Any improvement to *how a demo is narrated*
  is an edit to `explain()` in `curriculum.js`, **not** to these watch lines.
- The **interlude example is `guided[0]`** (`interludeExample()` → `n.guided[0] || n.demos[0]`),
  and the **wrong value Bixi lands on is just `target ± 1`** (`bixiWrongValue()`), poked in one
  jump — the slip is *told*, not animated step-by-step.
- The **inner "small friend" of a combined move gets no friend-pair chip.** `lessonPair` is set
  from `friendOfSteps()`, which scans each step's `.say` for the literal pattern
  `"(small|big) friend of D is F"` (`friendIn`, app.js line ~1270). The combined inner step
  says *"take away 3 using the small friend: take away five, then add 2 back"* — no
  `"small friend of 3 is 2"` — so only the **outer** 7&3 big-friend chip ever shows. The
  hardest move has no picture. (Fix is one reword in `explain()`; see §2.4.)

### 0.1 Cross-cutting bugs found (fix these regardless of pedagogy)

1. **Combined "your turn" voice contradicts the screen.** `l_combined_turn1` says *"Show 12
   and take away 7"* but `guided[0]` is `[6, 6]`, so the card reads **6 + 6** while Juni says
   "12 take away 7." (The other four nodes' `turn1` lines happen to match their `guided[0]`.)
2. **Every interlude's `bixi_wrong`/`ask_help`/`bixi_thanks` text names numbers that don't
   match the card.** `combined` slip text says *"We have 6, add 7 … take away 3"* over a
   **6 + 6** card; `two_digit` slip text says *"We have 38, add 27"* over a **12 + 34** card.
   Because `bixiWrongValue` is generic and the example is always `guided[0]`, the robust fix is
   to **make these lines number-agnostic** (below). Alternatively add a per-node `interlude`
   example field and point the lines at it — but that is a source change for little gain.
3. **`two_digit`'s interlude example (`12 + 34`) can't demonstrate its own lesson.** The slip
   is "started on the units instead of the tens," but 12 + 34 has no carry, so order changes
   nothing and the child sees no reason it was wrong. Needs a carry example (e.g. 38 + 27).

---

## 1. `combined` — "Both friends together"  (hardest concept overall)

### Assessment
This is the genuinely hard one: a big-friend (complement-of-10) move whose "take the big
friend off" step itself needs a small-friend (complement-of-5) move — two decompositions
nested in one answer.

- **The live demo narration is actually good.** `explain()` for 6 + 7 produces: *"There's no
  room for 7. The big friend of 7 is 3. So we add ten on the next rod…" → "Add one on the tens
  rod." → "Then take away 3 using the small friend: take away five, then add 2 back." → "And
  now it shows 13."* It names both friends and the inner move is **two visible bead actions**
  (`-5` then `+2`). This is step-by-step, not merely stated. Keep it.
- **The intro is too abstract for 6–8.** `intro_combined`: *"…Use the small friend inside the
  big-friend move."* "Inside" is the exact idea a child can't picture. It also doesn't say
  **why** this case is different from the big-friend lesson they just passed.
- **The inner small friend is invisible** (no chip; see §0 point 4). The child sees the 7&3
  chip but the thing that trips them is the 3→2 swap.
- **The "your turn" voice line is wrong** (§0.1 #1).
- **The interlude is well-chosen** (Bixi adds 10, then tries to take the big friend straight
  off with no beads there — the classic freeze) but its numbers don't match the card (§0.1 #2).
- **Example coverage** (`demos [[6,7],[5,8],[12,-7],[11,-6]]`, `guided [[6,6],[7,7],[5,9],
  [13,-7],[14,-6],[13,-8]]`) is reasonable and easiest-first (two adds, then two takes), and
  across demo+guided all of +6..+9 and −6..−8 appear. Fine to keep; one reorder suggested below.

### Improvements

**(a) Rewrite the intro to be concrete and to bridge from "big friends."** Keep id
`intro_combined`.
> **New `intro_combined`:** "Last time, the big friend came right off. This time it won't —
> there are no little beads to take it off with! So we take the big friend off with a small
> friend. First add ten, then take the big friend using five. Two friends, one answer."

(This is 4 short sentences; `lessonPages()` splits on sentences and fits ≤3 lines/page, so it
will page cleanly.)

**(b) Make the inner small friend visible** — reword the combined step in `curriculum.js
explain()` so `friendIn` fires and the 3&2 chip shows during the inner move. *(Source change —
describe only.)* Current:
> `"Then take away ${f} using the small friend: take away five, then add ${FRIEND5[f]} back."`

Proposed:
> `` `We can't take ${f} off, so use its small friend: the small friend of ${f} is ${FRIEND5[f]} — take away five, then add ${FRIEND5[f]}.` ``

and the subtract twin:
> `` `We can't add ${f} on, so use its small friend: the small friend of ${f} is ${FRIEND5[f]} — add five, then take ${FRIEND5[f]} off.` ``

Now `friendOfSteps` returns the **inner** pair, so the chip flips to 3&2 exactly when that
move happens. New per-step voice keys will be needed (same `t+fc.*` / `t-fc.*` key scheme, new
wording → re-record those keys).

**(c) Fix the "your turn" line** (id `l_combined_turn1`) so it stops naming a specific sum —
this makes it robust to any `guided[0]`:
> **New `l_combined_turn1`:** "Your turn now. Add ten first, then let the small friend finish
> the big friend."

**(d) Fix the interlude to be number-agnostic** (ids kept). Text is read verbatim from
`lessons.js`, so these are the strings to change there (and re-record the matching keys):
> **`l_combined_slip` (bixi_wrong):** "I added the ten next door… now I take the big friend
> off… but there are no little beads to take! I'm stuck."
> **`l_combined_help` (ask_help):** "Bixi is so close! The big friend won't come off by
> itself. Which small friend helps it off? Show Bixi."
> **`l_combined_thanks` (bixi_thanks):** "Take five and add the small friend back — that's how
> the big friend comes off! Thank you! Two friends, one move."

**(e) Reorder demos so the gentlest combined add is first.** Suggested
`demos: [[5,8],[6,7],[12,-7],[11,-6]]` — 5 + 8 lands on a clean **13** and its inner move is
`+5 −3` from a 5-bead-only rod, the clearest "no earth beads to take" case. Optional; both
orders are valid under `curriculum.test.js` (each requires a `combined` move).

---

## 2. `two_digit` — Two-digit add/subtract (first multi-rod carry)

### Assessment
The new mechanic is the **carry**: when the units overflow, a ten jumps **left** onto the tens
rod you already finished. A child who just learned "tens first, then units" is surprised to go
*back up* to the tens.

- `intro_two_digit` (*"Work left to right: tens rod first, then units. Every rod uses the same
  friends."*) teaches the order but **never mentions the carry at all** — the actual hard part.
- Demos `[[23,45],[38,27],[64,-29]]` are well ordered: no-carry → units-carry → subtract-borrow.
  Good easiest-first.
- The interlude teaches order, which is secondary, and its example (12 + 34) can't show why
  order matters (§0.1 #3), and its text names 38 + 27 (§0.1 #2).

### Improvements

**(a) Put the carry in the intro.** Keep id `intro_two_digit`.
> **New `intro_two_digit`:** "Two rods now: tens and units. Always start on the left, with the
> tens. Then do the units. If the units make a whole ten, that ten jumps left to the tens rod —
> that's a carry."

**(b) Re-aim the interlude at the carry** (the real pitfall), and make the example match. Two
options:
- *Content-only (preferred, no code):* keep the "wrong rod first" slip but rewrite the text
  number-agnostic so it's honest over any card, AND change `guided[0]` so the shown example has
  a carry. Since `interludeExample` uses `guided[0]`, set `guided` to start with a carry pair,
  e.g. `guided: [[28,37],[25,48],[57,36],[72,-45],[60,-27],[81,-56]]` (28 + 37 = 65, a units
  carry; still 6 pairs, still within the drill — verify with `curriculum.test.js`).
- Revised lines (ids kept):
  > **`l_two_digit_slip` (bixi_wrong):** "I'll start with the units… 8 and 7 is fifteen… wait,
  > where does the extra ten go? I've muddled it up."
  > **`l_two_digit_help` (ask_help):** "Good catch, Bixi. Start on the **left** — the tens — so
  > the carry has somewhere to land. Which rod first?"
  > **`l_two_digit_thanks` (bixi_thanks):** "Tens first, like reading! Then the units, and the
  > carry jumps left. Thank you!"

**(c) Fix the carry narration emphasis** *(source: `explain()`, describe only).* When a units
add carries, `explain()` currently says just *"Add one on the tens rod."* For this node it
would help to flag the jump, e.g. *"The units made a ten — carry it left: add one on the tens
rod."* This is the generic carry step (`c+.r`), shared by all multi-digit nodes, so changing it
improves `three_digit`/`four_digit`/`rows_2d` too. New wording → re-record `c+.*` / `c-.*` keys.

---

## 3. `three_digit` — Three-digit add/subtract

### Assessment
- `intro_three_digit` (*"…Each rod is just a one-digit sum you already know."*) is an
  **excellent** reframe — keep it. Reduces a scary 3-digit sum to three familiar single-rod sums.
- Demos `[[125,341],[468,275],[703,-458]]`: no-carry → double-carry → subtract-borrow. Good.
- **No interlude** (no `bixi_wrong` in lessons.js). The real hazard here is the **carry chain**:
  a units carry lands on a tens rod that is *also* full, so it carries again. Nothing calls this
  out and no Bixi moment rehearses it.

### Improvements

**(a) Add an interlude for the chained carry.** New ids on the existing scheme:
> **`l_three_digit_slip` (bixi_wrong):** "Units carry a ten to the tens rod… done! Oh — but the
> tens rod was already full, so now *it's* overflowing. What happens to that ten?"
> **`l_three_digit_help` (ask_help):** "Bixi found a tricky one! When a carry lands on a rod
> that's already full, the ten keeps going. Which way does it jump?"
> **`l_three_digit_thanks` (bixi_thanks):** "Left again — onto the hundreds! One carry can push
> the next. Thank you!"

Choose a `guided[0]` that actually chains so the card matches, e.g. prepend `[196, 7]`-style is
too small for a 3-digit drill; instead use a 3-digit chainer like `[168, 243]` (168 + 243: units
8+3 carry → tens 6+4+1=11 carry → hundreds). Verify against `curriculum.test.js`.
Requires `hasInterlude()` to see a `bixi_wrong` step — satisfied once the lines are added to
`lessons.js`. (No app.js change needed; the interlude machinery is already generic.)

---

## 4. `four_digit` — Four-digit add/subtract

### Assessment
- `intro_four_digit` is fine (same honest "one rod at a time, every friend still works").
- Demos `[[1234,2345],[4876,3459],[8205,-3768]]`: no-carry → carries → borrow. Good.
- Same gap as `three_digit`: no interlude; the only *new* difficulty vs 3-digit is a carry
  chain that runs **further** (units → tens → hundreds → thousands). At this level the child's
  pitfall is **losing their place** across four rods, not a new rule.

### Improvements

**(a) Keep it light — this is a "stretch, don't re-teach" node.** Rather than a second
carry-chain interlude (the `three_digit` one already teaches the rule), reinforce **place-keeping**
in the intro:
> **New `intro_four_digit`:** "Four rods now: thousands, hundreds, tens, units. Keep your eyes
> moving left to right and don't lose your place. Same friends, same carries — just a longer
> walk."

**(b) Optional interlude** only if you want a Bixi beat here: reuse the place-losing slip.
> **`l_four_digit_slip` (bixi_wrong):** "So many rods! I added the hundreds to the tens rod by
> mistake… which rod was I on?"
> **`l_four_digit_help` (ask_help):** "Easy to lose your place with four rods. Point to the rod
> that matches each digit. Where does the hundreds digit go?"
> **`l_four_digit_thanks` (bixi_thanks):** "Each digit has its own rod — thousands, hundreds,
> tens, units. Thank you!"

Mark (b) optional; the strongest single win here is the intro reword.

---

## 5. `rows_2d` — Five two-digit numbers in a row

### Assessment
Two hard things stacked: (1) a **carry onto the hundreds** rod — a *third* rod appears mid-row,
after the child set up for two; (2) holding a **running total** across five problems without a
reset.

- `intro_rows_2d` already names the hundreds carry — good.
- Demos `[[46,38],[84,57],[141,-65]]`: units-carry → **tens-carry-to-hundreds** (the new thing)
  → borrow. The hundreds-carry case is demo #2; only one demo shows it.
- `guided` is a genuine running row (35+47=82, +82=... → ends 44) — good modelling of "keep the
  total on the beads."
- **No interlude.** The signature `rows_2d` mistake is **forgetting the carry onto the
  hundreds**, landing one rod short (e.g. 84 + 57 → child leaves 31 instead of 141).

### Improvements

**(a) Lead with a clean hundreds-carry demo.** Reorder/augment so the **first** demo shows the
tens→hundreds carry on an otherwise easy sum, then the harder mixed one:
> suggested `demos: [[80,50],[84,57],[141,-65]]` — 80 + 50 = 130 isolates the hundreds carry
> with zero units noise (clearest possible "a third rod lit up"). Validate with
> `curriculum.test.js` (needs a `ten`/`combined` move on rods 1–2, which 80+50 provides).

**(b) Add the "forgot the hundreds carry" interlude.** New ids:
> **`l_rows_2d_slip` (bixi_wrong):** "Tens: 8 and 5… that's more than a ten! But I just left it
> on the tens rod. It can't hold that many. Where should the extra ten go?"
> **`l_rows_2d_help` (ask_help):** "Bixi's tens rod is overflowing. When the tens make a ten,
> it carries one rod left — to a brand-new rod. Which one?"
> **`l_rows_2d_thanks` (bixi_thanks):** "The hundreds! The ten jumps onto the hundreds rod.
> Thank you — I nearly left it behind!"

Pick a `guided[0]` whose tens carry to hundreds so the card matches (the current `[35,47]` does
not carry to hundreds; `[65,58]` does — consider leading the row with it, or adding a
hundreds-carrying pair first).

---

## 6. New demo / guided pairs — summary

All additions must keep each node's `curriculum.test.js` invariant (every example requires a
move the node teaches). Proposed, by node:

| Node | Change | Pair(s) | Why |
|---|---|---|---|
| `combined` | reorder demos | `[[5,8],[6,7],[12,-7],[11,-6]]` | gentlest combined add (clean 13) first |
| `two_digit` | change `guided[0]` | lead with `[28,37]` | interlude example must have a carry |
| `three_digit` | add interlude example | lead `guided` with a chainer e.g. `[168,243]` | card must match the chained-carry slip |
| `rows_2d` | lead demo | `[80,50]` before `[84,57]` | isolate the tens→hundreds carry cleanly |
| `rows_2d` | lead `guided` | a tens→hundreds carrier e.g. `[65,58]` | interlude example must carry to hundreds |

No new *nodes* are proposed; all changes fit existing nodes and the existing lesson engine.

---

## 7. New / changed audio lines (another step owns generation)

All are **Juni** lines except the three `*_slip` / `*_thanks` which are **Bixi**. Ids reuse the
`l_<nodeId>_*` and `intro_<nodeId>` scheme. **Rewrites** re-record an existing key; **new** keys
are brand-new. Per-step demo keys (`t+fc.*`, `t-fc.*`, `c+.*`, `c-.*`) change only if the
`explain()` rewrites in §1(b)/§2(c) are adopted.

| id | who | kind | text (see section for exact string) |
|---|---|---|---|
| `intro_combined` | Juni | rewrite | §1(a) |
| `intro_two_digit` | Juni | rewrite | §2(a) |
| `intro_four_digit` | Juni | rewrite | §4(a) |
| `l_combined_turn1` | Juni | rewrite | §1(c) |
| `l_combined_slip` | Bixi | rewrite | §1(d) |
| `l_combined_help` | Juni | rewrite | §1(d) |
| `l_combined_thanks` | Bixi | rewrite | §1(d) |
| `l_two_digit_slip` | Bixi | rewrite | §2(b) |
| `l_two_digit_help` | Juni | rewrite | §2(b) |
| `l_two_digit_thanks` | Bixi | rewrite | §2(b) |
| `l_three_digit_slip` | Bixi | **new** | §3(a) |
| `l_three_digit_help` | Juni | **new** | §3(a) |
| `l_three_digit_thanks` | Bixi | **new** | §3(a) |
| `l_rows_2d_slip` | Bixi | **new** | §5(b) |
| `l_rows_2d_help` | Juni | **new** | §5(b) |
| `l_rows_2d_thanks` | Bixi | **new** | §5(b) |
| `l_four_digit_slip`/`_help`/`_thanks` | Bixi/Juni/Bixi | **new (optional)** | §4(b) |
| `t+fc.*` / `t-fc.*` (combined inner move) | Juni | rewrite *(only if §1(b) adopted)* | per-digit, generated from `explain()` |
| `c+.*` / `c-.*` (carry step) | Juni | rewrite *(only if §2(c) adopted)* | per-rod, generated from `explain()` |

Lines also belong in the node's `lessons.js` entry (the `*_slip`/`_help`/`_thanks` **text** is
read on screen from there, so lessons.js and the voice TSV must agree) and in the Juni voice
TSV (`base-juni.tsv` for `l_*`, `intros-lines.tsv` for `intro_*`).

### 7.1 Source changes implied (for whoever implements — not done here)
- `curriculum.js`: optional `explain()` rewords (§1b, §2c); demo/guided reorderings (§6).
- `audio/lessons.js`: add `bixi_wrong`/`ask_help`/`bixi_thanks` steps to `three_digit`,
  `rows_2d` (and optionally `four_digit`) so `hasInterlude()` turns them on; update existing
  slip/help/thanks/turn1 text. The dead `open`/`watch1`/`watch2` steps can be left or pruned.
- No `app.js` change is required: the interlude, chip, carry narration and example selection are
  all already generic. (Making the interlude example something other than `guided[0]` *would*
  need an app change; the recommendations above instead align `guided[0]` with the script, which
  avoids it.)

---

## 8. Priorities (biggest click-per-effort first)
1. **Fix the three mismatch bugs** (§0.1) — content-only, removes outright contradictions a
   child will notice.
2. **Concrete `intro_combined` + visible inner-friend chip** (§1a, §1b) — directly makes the
   single hardest concept click.
3. **Carry in `intro_two_digit` + a carry-bearing interlude example** (§2) — names the real
   multi-digit difficulty.
4. **Carry-chain interlude for `three_digit`** and **hundreds-carry interlude for `rows_2d`**
   (§3, §5) — give the two "a new rod appears" moments a rehearsed Bixi beat.
5. **`four_digit` place-keeping intro** (§4a) — small, cheap reinforcement.
