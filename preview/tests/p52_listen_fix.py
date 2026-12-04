import asyncio, os
from playwright.async_api import async_playwright
# v2.0.17: the LISTEN-mode fix pass ("Polishing"). Reproduces the two bugs from BB's device recording:
#   (1) the "Show me" button did nothing — armListen set locked=true and the handler bailed on `if(locked)`.
#   (2) the fix pass showed a "Ready" tap gate instead of auto-starting the numbers.
# This drives the REAL listen flow (keypad), misses the set, enters the fix pass, and asserts:
#   - no "Ready" gate is left up (startListen auto-runs; #listenGo stays hidden), and
#   - tapping #showMeBtn opens the worked-solution overlay even in the armed/locked window.
# (Audio is silent under webdriver by design; this verifies the control flow, which is where both bugs lived.)
PORT = os.environ.get('PORT', '8777'); URL = f'http://localhost:{PORT}/index.html'
fails = 0
def check(label, ok, extra=''):
    global fails; print(('PASS ' if ok else 'FAIL ') + label + (('  ' + str(extra)) if (not ok and extra != '') else ''))
    if not ok: fails += 1
SEED = """()=>{ try{window.Fun.data.answerTool='keys';}catch(e){}
  localStorage.setItem('abacus.settings', JSON.stringify({name:'June',settingsVersion:6,voice:'ljspeech',sfx:false,gap:1,hasAbacus:true}));
  localStorage.setItem('abacus.progress', JSON.stringify({current:'sf_add', nodes:{
    beads:{lesson:true,mastered:true,hist:[],modes:{reading:7,listening:7}},
    sf_add:{lesson:true,mastered:null,hist:[]}}})); }"""
async def pad(pg, v):
    for ch in str(v):
        await pg.evaluate("c=>{const b=[...document.querySelectorAll('#pad [data-k]')].find(x=>x.dataset.k===c); if(b) b.click();}", ch)
    await pg.evaluate("()=>{const g=[...document.querySelectorAll('#pad [data-k]')].find(x=>x.dataset.k==='go'); if(g) g.click();}")
async def main():
    async with async_playwright() as pw:
        b = await pw.chromium.launch(headless=True, executable_path='/usr/bin/google-chrome',
            args=['--no-sandbox', '--autoplay-policy=no-user-gesture-required'])
        pg = await (await b.new_context(viewport={'width':1180,'height':820})).new_page()
        errs = []; pg.on('pageerror', lambda e: errs.append(str(e)))
        await pg.goto(URL); await pg.wait_for_function('window.App && window.__practice && window.__drill', timeout=30000)
        await pg.evaluate(SEED); await pg.reload()
        await pg.wait_for_function('window.App && window.__practice && window.__drill', timeout=30000)
        await pg.wait_for_timeout(300); await pg.evaluate('()=>window.App.Speaker.unlock()')
        await pg.evaluate("()=>{ try{window.Fun.data.answerTool='keys';}catch(e){} window.__practice.start('sf_add'); }")
        await pg.wait_for_timeout(200); await pg.evaluate("()=>window.__practice.runMode('listening')")
        await pg.wait_for_function("()=>{const d=window.__drill(); return d.mode==='listen';}", timeout=8000)

        # --- miss the whole set, through the real keypad ---
        for _ in range(16):
            if await pg.evaluate("()=>!!document.querySelector('.toy-dialog [data-r=\"1\"]')"): break
            d = await pg.evaluate('()=>window.__drill()')
            if not d or d.get('answer') is None: break
            cur = d['idx']
            # first problem of the set needs the Ready tap (iOS gesture); then the pad goes live during dictation
            if await pg.evaluate("()=>{const g=document.querySelector('#listenGo'); return g && g.style.display!=='none';}"):
                await pg.click('#listenGo')
            await pg.wait_for_function("()=>{const s=document.querySelector('#listenStage'); return s && (s.dataset.lstate==='reading'||s.dataset.lstate==='answer');}", timeout=15000)
            await pad(pg, d['answer'] + 1)   # wrong on purpose
            # a wrong answer may open the teach-once overlay; dismiss it
            await pg.wait_for_timeout(400)
            await pg.evaluate("()=>{ if(document.querySelector('#showme.active')){ const c=document.querySelector('#showmeClose'); if(c) c.click(); } }")
            try:
                await pg.wait_for_function("c=>{const d=window.__drill(); return (d&&d.idx>c) || document.querySelector('.toy-dialog [data-r=\"1\"]');}", arg=cur, timeout=15000)
            except Exception:
                break

        ok_dialog = await pg.evaluate("()=>!!document.querySelector('.toy-dialog [data-r=\"1\"]')")
        check('opt-in fix dialog appears after a missed listen set', ok_dialog, await pg.evaluate('()=>window.__drill()'))
        if not ok_dialog:
            print(f'\n{fails} FAIL(S)'); await b.close(); return 1

        await pg.click('.toy-dialog [data-r="1"]')  # accept -> fix pass
        await pg.wait_for_function("()=>{const d=window.__drill(); return d.reviewing===true && d.mode==='listen';}", timeout=8000)
        check('fix pass starts in listen reviewing mode', True)

        # --- BUG 2: no "Ready" gate — it must auto-start (startListen hides #listenGo) ---
        await pg.wait_for_timeout(400)
        ready_gate_up = await pg.evaluate("()=>{const g=document.querySelector('#listenGo'); return !!(g && g.style.display!=='none');}")
        check('fix pass does NOT show a "Ready" tap gate (auto-starts)', not ready_gate_up,
              'listenGo visible -> still gated on a tap')

        # --- BUG 1: Show me works even while the problem is armed/locked ---
        shown = await pg.evaluate("()=>{const d=window.__drill(); return d.showMe;}")
        check('"Show me" button is present in the fix pass', shown)
        await pg.click('#showMeBtn')
        try:
            await pg.wait_for_selector('#showme.active', timeout=5000)
            check('tapping "Show me" opens the worked-solution overlay (was dead while locked)', True)
        except Exception:
            check('tapping "Show me" opens the worked-solution overlay (was dead while locked)', False)
        await pg.wait_for_function("()=>{const t=document.querySelector('#showmeText'); return t && t.textContent.trim().length>0;}", timeout=6000)
        check('the demo shows step text (narration/beads run)', True)
        await pg.evaluate("()=>{const c=document.querySelector('#showmeClose'); if(c) c.click();}")

        check('no page errors through the listen fix-pass / Show-me path', not errs, errs[:3])
        await b.close()
    print(('\nALL PASS' if not fails else f'\n{fails} FAIL(S)'))
    return 1 if fails else 0
import sys
sys.exit(asyncio.run(main()))
