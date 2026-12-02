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
