"""Shared test helpers. The grown-ups gate became a shadow-DOM keypad component (<ab-gate-screen id="gateKit">)
on wide viewports, with a text-field fallback; these helpers drive whichever is live through the app's real
submit path, so tests stay faithful and don't each re-implement stale gate steps."""

# Reveal the gate question and submit the correct answer, through the real gate logic (kit or text fallback).
# Assumes the gate is already open (call open_grownups first, or pass open_first=True).
_PASS_GATE_JS = """()=>{
  window.__gateHold();                                   // hold complete -> show the question; sets window.__gateAnswer
  const ans = String(window.__gateAnswer);
  const gk = document.getElementById('gateKit');
  if (gk && !gk.hidden){                                 // keypad kit (shadow DOM)
    const i = gk.shadowRoot && gk.shadowRoot.querySelector('.ans');
    if (i) i.value = ans;
    gk.dispatchEvent(new CustomEvent('ab-action', { detail:{ action:'submit' } }));
  } else {                                               // text-field fallback
    const a = document.getElementById('gateA'); if (a) a.value = ans;
    const ok = document.getElementById('gateOk'); if (ok) ok.click();
  }
}"""

async def open_grownups(pg):
    await pg.evaluate("document.getElementById('grownups').click()")
    await pg.wait_for_selector('#gate.active', timeout=10000)

async def pass_gate(pg, open_first=True):
    """Open (optionally) and clear the grown-ups gate, landing in the grown-ups area (#parent) or running the pending action."""
    if open_first:
        await open_grownups(pg)
    else:
        await pg.wait_for_selector('#gate.active', timeout=10000)
    await pg.wait_for_timeout(50)
    await pg.evaluate(_PASS_GATE_JS)
    await pg.wait_for_timeout(200)

# The lesson exit moved to the lesson kit's shadow-DOM back control (ab-action 'back'); the old light-DOM #exitLesson
# header is hidden. This drives the real exit regardless.
async def exit_lesson(pg):
    await pg.evaluate("""()=>{ const lk=document.getElementById('lesKit');
      if (lk && !lk.hidden){ lk.dispatchEvent(new CustomEvent('ab-action',{detail:{action:'back'}})); }
      else { const e=document.getElementById('exitLesson'); if (e) e.click(); } }""")

# Size (px) of the live lesson back control — the kit's shadow back button, or the light-DOM fallback.
async def lesson_back_size(pg):
    return await pg.evaluate("""()=>{ const lk=document.getElementById('lesKit');
      if (lk && !lk.hidden && lk.shadowRoot){ const b=lk.shadowRoot.querySelector('[data-a=back]'); if (b){ const r=b.getBoundingClientRect(); return Math.min(r.width,r.height); } }
      const e=document.getElementById('exitLesson'); return e ? e.getBoundingClientRect().height : 0; }""")

# Launch a game by id through the real launch function (the play-hub cards are now a shadow-DOM kit over 0x0 placeholders).
async def open_game(pg, gid):
    # Games.open is async and its promise resolves only when the game FINISHES — never return/await it here,
    # or the evaluate hangs for the whole session. Fire it (undefined return) and wait for the screen instead.
    await pg.evaluate("(g)=>{ window.Games.open(g); }", gid)
    await pg.wait_for_selector('#game.active', timeout=8000)

# Exit a game: the game kit's back action routes to #exitGame.click(), which also works via a direct JS click.
async def exit_game(pg):
    await pg.evaluate("()=>{ const e=document.getElementById('exitGame'); if (e) e.click(); }")

# Size (px) of the live game back control — the game kit's shadow back button, or the light-DOM fallback.
async def game_back_size(pg):
    return await pg.evaluate("""()=>{ const gk=document.getElementById('gameKit');
      if (gk && !gk.hidden && gk.shadowRoot){ const b=gk.shadowRoot.querySelector('[data-a=back]'); if (b){ const r=b.getBoundingClientRect(); return Math.min(r.width,r.height); } }
      const e=document.getElementById('exitGame'); return e ? e.getBoundingClientRect().height : 0; }""")
