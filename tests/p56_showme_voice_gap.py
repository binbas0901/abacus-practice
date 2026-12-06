import asyncio, os
from playwright.async_api import async_playwright
# v2.0.22: ONE VOICE AT A TIME in Show me. The worked demo (Speaker) used to start on a fixed timer and talk over
# Juni's spoken lead-in ("Watch the beads move") — two voice systems at once = gibberish. The demo now waits for any
# classroom-voice line to finish first. This drives the READING fix pass (beads, as June uses it), taps Fix then Show
# me, and asserts every demo number/word clip fires while the classroom voice is NOT busy (no overlap).
PORT = os.environ.get('PORT', '8777'); URL = f'http://localhost:{PORT}/index.html'
fails = 0
def check(label, ok, extra=''):
    global fails; print(('PASS ' if ok else 'FAIL ') + label + (('  ' + str(extra)) if (not ok and extra != '') else ''))
    if not ok: fails += 1
SEED = """()=>{ try{window.Fun.data.answerTool='keys';}catch(e){}
  localStorage.setItem('abacus.settings', JSON.stringify({name:'June',settingsVersion:6,voice:'juni',sfx:true,gap:1,hasAbacus:false}));
  localStorage.setItem('abacus.progress', JSON.stringify({current:'sf_add', nodes:{
    beads:{lesson:true,mastered:true,hist:[],modes:{reading:7,listening:7}},
    sf_add:{lesson:true,mastered:null,hist:[]}}})); }"""
# record, for each Speaker demo clip, whether a classroom voice line was playing at that instant
INSTRUMENT = """()=>{ window.__overlap=[]; window.__demo=0;
  const S=window.App.Speaker; const op=S.playClip.bind(S);
  S.playClip=function(key){ const k=String(key);
    // demo/word clips are the sprite voice clips (e.g. "juni:lets_add", "juni:n4"); ignore the sfx/sign clips
    if(/^juni:(?!.*sfx)/.test(k) || /^ljspeech:/.test(k)){ window.__demo++;
      let busy=false; try{ busy = window.Classroom && Classroom.Voice && Classroom.Voice.busy(); }catch(e){}
      if(busy) window.__overlap.push(k); }
    return op.apply(S, arguments); };
  return 'ok'; }"""
async def beads_answer_wrong(pg):
    d=await pg.evaluate('()=>window.__drill()'); v=(d.get('answer') or 0)+1
    for ch in str(v):
        await pg.evaluate("c=>{const b=[...document.querySelectorAll('#pad [data-k]')].find(x=>x.dataset.k===c); if(b)b.click();}", ch)
    await pg.evaluate("()=>{const g=[...document.querySelectorAll('#pad [data-k]')].find(x=>x.dataset.k==='go'); if(g)g.click();}")
async def main():
    async with async_playwright() as pw:
        b = await pw.chromium.launch(headless=True, executable_path='/usr/bin/google-chrome',
            args=['--no-sandbox','--autoplay-policy=no-user-gesture-required'])
        ctx = await b.new_context(viewport={'width':1180,'height':820})
        await ctx.add_init_script("Object.defineProperty(navigator,'webdriver',{get:()=>false});")
        pg = await ctx.new_page(); errs=[]; pg.on('pageerror', lambda e: errs.append(str(e)))
        await pg.goto(URL); await pg.wait_for_function('window.App && window.__practice && window.__drill', timeout=30000)
        await pg.evaluate(SEED); await pg.reload()
        await pg.wait_for_function('window.App && window.__practice && window.__drill', timeout=30000)
        await pg.wait_for_timeout(300); await pg.evaluate('()=>window.App.Speaker.unlock()'); await pg.evaluate(INSTRUMENT)
        await pg.evaluate("()=>window.__practice.start('sf_add')"); await pg.wait_for_timeout(150)
        await pg.evaluate("()=>window.__practice.runMode('reading')")
        await pg.wait_for_function("()=>window.__drill().mode==='visual'", timeout=8000)
        for _ in range(14):
            if await pg.evaluate("()=>!!document.querySelector('.toy-dialog [data-r=\"1\"]')"): break
            d = await pg.evaluate('()=>window.__drill()')
            if not d or d.get('answer') is None: break
            cur=d['idx']; await beads_answer_wrong(pg); await pg.wait_for_timeout(300)
            try: await pg.wait_for_function("c=>window.__drill().idx>c || document.querySelector('.toy-dialog [data-r=\"1\"]')", arg=cur, timeout=8000)
            except Exception: break
        if not await pg.evaluate("()=>!!document.querySelector('.toy-dialog [data-r=\"1\"]')"):
            print('did not reach fix dialog'); await b.close(); return 1
        await pg.evaluate("()=>{window.__overlap.length=0; window.__demo=0;}")
        await pg.click('.toy-dialog [data-r=\"1\"]')         # Fix -> Juni intro
        await pg.wait_for_timeout(500)
        await pg.evaluate("()=>{const b=document.querySelector('#showMeBtn'); if(b) b.click();}")  # Show me
        await pg.wait_for_timeout(9000)                      # let the lead-in + demo play
        demo = await pg.evaluate("()=>window.__demo"); overlap = await pg.evaluate("()=>window.__overlap")
        check('the demo actually narrated (clips fired)', demo>0, f'demo clips={demo}')
        check('no demo clip plays while a spoken line is still going (no two-voice overlap)', len(overlap)==0, f'overlapping clips={overlap[:6]}')
        check('no page errors', not errs, errs[:3])
        await b.close()
    print('\nALL PASS' if not fails else f'\n{fails} FAIL(S)')
    return 1 if fails else 0
import sys
sys.exit(asyncio.run(main()))
