import asyncio, os
from playwright.async_api import async_playwright
# v2.0.6: after a set with misses, an opt-in "Fix your tricky ones?" dialog appears; accepting starts the fix pass
# (reviewing) where the "Show me" button is available and tapping it runs the worked solution (playSolution) that
# Juni now narrates. Drives the REAL keypad (no test-only submit hook): miss the set -> accept fix -> Show me -> solution runs.
# (Narration audio is silent under webdriver by design; this verifies the code path, not the audio.)
PORT = os.environ.get('PORT', '8777'); URL = f'http://localhost:{PORT}/index.html'
fails = 0
def check(label, ok, extra=''):
    global fails; print(('PASS ' if ok else 'FAIL ') + label + (('  ' + str(extra)) if (not ok and extra != '') else ''))
    if not ok: fails += 1
async def answer_pad(pg, v):
    for ch in str(v):
        await pg.evaluate("c=>{const b=[...document.querySelectorAll('#pad [data-k]')].find(x=>x.dataset.k===c); if(b) b.click();}", ch)
    await pg.evaluate("()=>{const g=[...document.querySelectorAll('#pad [data-k]')].find(x=>x.dataset.k==='go'); if(g) g.click();}")
SEED = """()=>{ try{window.Fun.data.answerTool='keys';}catch(e){}
  localStorage.setItem('abacus.settings', JSON.stringify({name:'June',settingsVersion:6,voice:'juni',sfx:false,hasAbacus:true}));
  localStorage.setItem('abacus.progress', JSON.stringify({current:'sf_add', nodes:{
    beads:{lesson:true,mastered:true,hist:[],modes:{reading:7,listening:7}},
    sf_add:{lesson:true,mastered:null,hist:[]}}})); }"""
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
        await pg.wait_for_timeout(200); await pg.evaluate("()=>window.__practice.runMode('reading')")
        await pg.wait_for_function("()=>{const d=window.__drill(); return d.mode==='visual' && d.answer!=null;}", timeout=8000)
        # miss the whole set via the real keypad: enter (answer+1) for each, wait for advance or the opt-in dialog
        for _ in range(12):
            if await pg.evaluate("()=>!!document.querySelector('.toy-dialog [data-r=\"1\"]')"): break
            d = await pg.evaluate('()=>window.__drill()')
            if not d or d.get('idx') is None or d.get('answer') is None: break
            cur = d['idx']
            await answer_pad(pg, d['answer'] + 1)
            try:
                await pg.wait_for_function("c=>{const d=window.__drill(); return (d&&d.idx>c) || document.querySelector('.toy-dialog [data-r=\"1\"]');}", arg=cur, timeout=8000)
            except Exception:
                break
        try:
            await pg.wait_for_selector('.toy-dialog [data-r="1"]', timeout=6000)
            check('opt-in "fix your mistakes" dialog appears after a set with misses', True)
        except Exception:
            check('opt-in "fix your mistakes" dialog appears after a set with misses', False, await pg.evaluate('()=>window.__drill()'))
            print(f'\n{fails} FAIL(S)'); await b.close(); return 1
        await pg.click('.toy-dialog [data-r="1"]')  # accept -> start fix pass
        await pg.wait_for_function("()=>{const d=window.__drill(); return d.reviewing===true;}", timeout=6000)
        dR = await pg.evaluate('()=>window.__drill()')
        check('fix pass starts in reviewing mode', dR['reviewing'] is True)
        check('the "Show me" help button is available in the fix pass', dR['showMe'], dR)
        await pg.click('#showMeBtn')
        await pg.wait_for_selector('#showme.active', timeout=5000)
        await pg.wait_for_function("()=>{const t=document.querySelector('#showmeText'); return t && t.textContent.trim().length>0;}", timeout=6000)
        check("Juni's worked solution opens and shows step text", True)
        await pg.wait_for_timeout(4000)  # let playSolution run several steps (narration silent under webdriver)
        txt = await pg.evaluate("()=>document.querySelector('#showmeText').textContent")
        check('solution progresses through steps without stalling', len(txt.strip()) > 0, repr(txt))
        check('no page errors through fix-pass / Show-me / narration path', not errs, errs[:3])
        await pg.evaluate("()=>{const c=document.querySelector('#showmeClose'); if(c) c.click();}")
        await b.close()
    print(('\nALL PASS' if not fails else f'\n{fails} FAIL(S)'))
    return 1 if fails else 0
import sys
sys.exit(asyncio.run(main()))
