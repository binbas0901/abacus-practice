import asyncio, os
from playwright.async_api import async_playwright
# v2.0.19: two specific fixes from BB.
#  (1) Listen fix pass: "Ready, set, go" must play ONCE for the pass, not before every problem.
#  (2) Show-me demo: stop restating the intermediate running total each step. The narration must contain NO
#      "we_have" clips and exactly ONE "now_shows" clip (the final answer), while the technique clips remain.
# Drives the real listen fix pass (narration gate defeated so clips actually schedule) and asserts both.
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
INSTRUMENT = """()=>{ const S=window.App.Speaker; window.__k=[];
  const op=S.playClip.bind(S); S.playClip=function(key){ window.__k.push(String(key)); return op.apply(S,arguments); };
  if(S.sayClip){ const os=S.sayClip.bind(S); S.sayClip=function(id){ window.__k.push('sayClip:'+id); return os.apply(S,arguments); }; } return 'ok'; }"""
async def pad(pg, v):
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
        await pg.evaluate("()=>window.__practice.runMode('listening')")
        await pg.wait_for_function("()=>window.__drill().mode==='listen'", timeout=8000)
        for _ in range(16):
            if await pg.evaluate("()=>!!document.querySelector('.toy-dialog [data-r=\"1\"]')"): break
            d = await pg.evaluate('()=>window.__drill()')
            if not d or d.get('answer') is None: break
            cur=d['idx']
            if await pg.evaluate("()=>{const g=document.querySelector('#listenGo'); return g&&g.style.display!=='none';}"):
                await pg.click('#listenGo')
            await pg.wait_for_function("()=>{const s=document.querySelector('#listenStage'); return s&&(s.dataset.lstate==='reading'||s.dataset.lstate==='answer');}", timeout=15000)
            await pad(pg, d['answer']+1); await pg.wait_for_timeout(300)
            await pg.evaluate("()=>{const c=document.querySelector('#showme.active'); if(c){const x=document.querySelector('#showmeClose'); if(x)x.click();}}")
            try: await pg.wait_for_function("c=>window.__drill().idx>c || document.querySelector('.toy-dialog [data-r=\"1\"]')", arg=cur, timeout=15000)
            except Exception: break
        if not await pg.evaluate("()=>!!document.querySelector('.toy-dialog [data-r=\"1\"]')"):
            print('did not reach fix dialog'); await b.close(); return 1
        await pg.evaluate("()=>window.__k.length=0")   # clear — measure only the fix pass
        await pg.click('.toy-dialog [data-r=\"1\"]')
        await pg.wait_for_function("()=>window.__drill().reviewing===true", timeout=8000)
        await pg.wait_for_timeout(2600)               # fix problem 1 auto-starts (rsg #1 here)
        # answer problem 1 wrong -> re-present (must NOT replay rsg)
        d = await pg.evaluate('()=>window.__drill()')
        if d.get('answer') is not None: await pad(pg, d['answer']+1)
        await pg.wait_for_timeout(3000)
        rsg_so_far = await pg.evaluate("()=>window.__k.filter(x=>x==='sayClip:rsg').length")   # count the sayClip, not the sfx:rsg clip it triggers
        check('"Ready, set, go" plays once per fix pass, not before every problem', rsg_so_far==1, f'rsg count={rsg_so_far}')
        # now open the demo and capture its narration; poll until the final answer ("now it shows") is spoken or ~55s
        await pg.evaluate("()=>window.__k.length=0")
        await pg.click('#showMeBtn')
        await pg.wait_for_selector('#showme.active', timeout=5000)
        try:
            await pg.wait_for_function("()=>window.__k.some(k=>k.indexOf('now_shows')>=0)", timeout=55000)
        except Exception: pass
        await pg.wait_for_timeout(500)
        keys = await pg.evaluate("()=>window.__k")
        we_have = [k for k in keys if 'we_have' in k]
        now_shows = [k for k in keys if 'now_shows' in k]
        technique = [k for k in keys if any(t in k for t in ('big_friend','small_friend','lets_add','friend_is','add_ten','then_take'))]
        check('demo never restates the running total ("we have X")', len(we_have)==0, f'we_have fired {len(we_have)}x')
        check('demo says the final answer exactly once ("now it shows X")', len(now_shows)==1, f'now_shows fired {len(now_shows)}x')
        check('demo still narrates the technique (friends / add steps)', len(technique)>0, f'technique clips={len(technique)}')
        check('no page errors', not errs, errs[:3])
        await b.close()
    print('\nALL PASS' if not fails else f'\n{fails} FAIL(S)')
    return 1 if fails else 0
import sys
sys.exit(asyncio.run(main()))
