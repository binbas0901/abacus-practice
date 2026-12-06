import asyncio, os
from playwright.async_api import async_playwright
# v2.0.20: Reading (Look) mode must be quiet between problems — no spoken "Work it out" / "Solve it" prompt and no
# per-problem Juni cheer (matching Listening). This drives several reading-mode problems with the real juni voice and
# asserts ZERO spoken lines fire across problems after the first. (speakFeedback stays at its default OFF.)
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
# log every spoken classroom line (Juni/Bixi voice) and every Speaker voice clip
INSTRUMENT = """()=>{ window.__spoke=[];
  try{ const V=window.Classroom.Voice; const op=V.play.bind(V); V.play=function(char,id){ if(id) window.__spoke.push('voice:'+char+':'+(Array.isArray(id)?id.join(','):id)); return op.apply(V,arguments); }; }catch(e){}
  try{ const S=window.App.Speaker; const op=S.playClip.bind(S); S.playClip=function(key){ window.__spoke.push('clip:'+String(key)); return op.apply(S,arguments); }; }catch(e){}
  return 'ok'; }"""
async def answer(pg, v):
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
        # answer the first problem (lets the mode-intro happen), then measure problems 2..5
        d = await pg.evaluate('()=>window.__drill()')
        if d.get('answer') is not None: await answer(pg, d['answer'])
        await pg.wait_for_timeout(900)
        await pg.evaluate("()=>window.__spoke.length=0")   # clear — now measure the following problems
        measured = 0
        for _ in range(5):
            d = await pg.evaluate('()=>window.__drill()')
            if not d or d.get('answer') is None: break
            cur = d['idx']
            await answer(pg, d['answer']); measured += 1
            await pg.wait_for_timeout(700)
            try: await pg.wait_for_function("c=>!window.__drill() || window.__drill().idx>c || window.__drill().done", arg=cur, timeout=6000)
            except Exception: pass
        spoke = await pg.evaluate("()=>window.__spoke")
        check('measured several reading-mode problems', measured>=3, f'measured={measured}')
        check('no spoken Juni/Bixi line fires per problem in reading mode', len(spoke)==0, f'spoke={spoke[:8]}')
        check('no page errors', not errs, errs[:3])
        await b.close()
    print('\nALL PASS' if not fails else f'\n{fails} FAIL(S)')
    return 1 if fails else 0
import sys
sys.exit(asyncio.run(main()))
