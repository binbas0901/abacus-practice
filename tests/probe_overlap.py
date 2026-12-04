import asyncio, os
from playwright.async_api import async_playwright
PORT = os.environ.get('PORT', '8777'); URL = f'http://localhost:{PORT}/index.html'
# Defeat the headless narration gate (speakTokens bails on navigator.webdriver) so the DEMO actually schedules audio,
# then log every Speaker.playClip/sayClip with its scheduled start time on the audio clock. Overlap = two clips whose
# [start,end] windows collide. Drives the real LISTEN fix pass, taps Show me, answers wrong, and dumps the timeline.
SEED = """()=>{ try{window.Fun.data.answerTool='keys';}catch(e){}
  localStorage.setItem('abacus.settings', JSON.stringify({name:'June',settingsVersion:6,voice:'ljspeech',sfx:true,gap:1,hasAbacus:false}));
  localStorage.setItem('abacus.progress', JSON.stringify({current:'sf_add', nodes:{
    beads:{lesson:true,mastered:true,hist:[],modes:{reading:7,listening:7}},
    sf_add:{lesson:true,mastered:null,hist:[]}}})); }"""
INSTRUMENT = """()=>{ const S=window.App.Speaker; window.__log=[]; window.__stops=[];
  const now=()=>{ try{return S.ctx?S.ctx.currentTime:0;}catch(e){return 0;} };
  // wrap playClip to capture each scheduled source + mark it if it is .stop()'d before it would have started
  const origPlay=S.playClip.bind(S);
  S.playClip=function(key, buf, t, off, dur){
    const rec={name:'playClip', key:String(key), at:+now().toFixed(3), start:(t==null?null:+(+t).toFixed(3)), dur:(dur==null?null:+(+dur).toFixed(3)), stoppedAt:null};
    const before=S.playing.length; const r=origPlay(key, buf, t, off, dur); const src=S.playing[S.playing.length-1];
    if(src && S.playing.length>before){ const os=src.stop.bind(src); src.stop=function(){ rec.stoppedAt=+now().toFixed(3); return os.apply(src, arguments); }; }
    if(rec.dur==null && r!=null) rec.dur=+(+r).toFixed(3);
    window.__log.push(rec); return r; };
  if(S.sayClip){ const origSay=S.sayClip.bind(S);
    S.sayClip=function(id){ const t0=now(); const r=origSay(id); window.__log.push({name:'sayClip', key:'sayClip:'+id, at:+t0.toFixed(3), start:+t0.toFixed(3), dur:+((r||0)/1000).toFixed(3), stoppedAt:null}); return r; }; }
  const origStop=S.stop.bind(S);
  S.stop=function(){ window.__stops.push(+now().toFixed(3)); return origStop(); };
  return 'ok'; }"""
async def pad(pg, v):
    for ch in str(v):
        await pg.evaluate("c=>{const b=[...document.querySelectorAll('#pad [data-k]')].find(x=>x.dataset.k===c); if(b) b.click();}", ch)
    await pg.evaluate("()=>{const g=[...document.querySelectorAll('#pad [data-k]')].find(x=>x.dataset.k==='go'); if(g) g.click();}")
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
        await pg.wait_for_timeout(300); await pg.evaluate('()=>window.App.Speaker.unlock()')
        await pg.evaluate(INSTRUMENT)
        await pg.evaluate("()=>{ window.__practice.start('sf_add'); }"); await pg.wait_for_timeout(150)
        await pg.evaluate("()=>window.__practice.runMode('listening')")
        await pg.wait_for_function("()=>window.__drill().mode==='listen'", timeout=8000)
        # miss the set to reach the fix pass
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
            print('did not reach fix dialog'); await b.close(); return
        await pg.evaluate("()=>window.__log.length=0")  # clear; focus on the fix pass
        await pg.click('.toy-dialog [data-r=\"1\"]')
        await pg.wait_for_function("()=>window.__drill().reviewing===true", timeout=8000)
        print('--- entered fix pass; letting it auto-start ---')
        await pg.wait_for_timeout(2500)
        print('--- tapping Show me (while numbers may still be dictating) ---')
        await pg.click('#showMeBtn'); await pg.wait_for_timeout(3000)
        print('--- tapping Show me AGAIN mid-demo (reproduces the video double-demo) ---')
        await pg.evaluate("()=>{const b=document.querySelector('#showMeBtn'); if(b) b.click(); const a=document.querySelector('#showmeReplay'); if(a) a.click();}")
        await pg.wait_for_timeout(6000)
        # answer wrong on the fix pass to trigger the retry re-present
        d = await pg.evaluate('()=>window.__drill()')
        print('--- answering wrong on fix pass (answer was', d.get('answer'), ') ---')
        if await pg.evaluate("()=>document.querySelector('#showme.active')"):
            await pg.evaluate("()=>{const x=document.querySelector('#showmeClose'); if(x)x.click();}"); await pg.wait_for_timeout(500)
        try:
            await pg.wait_for_function("()=>{const s=document.querySelector('#listenStage'); return s&&(s.dataset.lstate==='reading'||s.dataset.lstate==='answer');}", timeout=8000)
        except Exception: pass
        if d.get('answer') is not None: await pad(pg, d['answer']+1)
        await pg.wait_for_timeout(5000)
        log = await pg.evaluate("()=>window.__log"); stops = await pg.evaluate("()=>window.__stops")
        def plays(e):   # a clip actually sounds unless it was stopped at/before its scheduled start
            return e['start'] is not None and e['dur'] and (e['stoppedAt'] is None or e['stoppedAt'] > e['start']+0.02)
        print(f'\n=== timeline ({len(log)} events) — [x]=cancelled before it sounded ===')
        for e in log:
            s=e['start']; d=e['dur']; end=(round(s+d,3) if (s is not None and d) else None)
            mark = '   ' if plays(e) else '[x]'
            print(f"  {mark} sched@{e['at']:>7} | {e['name']:<8} {e['key']:<20} play {s}->{end}" + (f"  stopped@{e['stoppedAt']}" if e['stoppedAt'] is not None else ''))
        print(f"\nSpeaker.stop() called at: {stops}")
        # TRUE overlap: only clips that actually sound
        pcs = sorted([e for e in log if e['name']=='playClip' and plays(e)], key=lambda e: e['start'])
        print('\n=== REAL overlaps (clips that actually sound, windows collide > 80ms) ===')
        found=0
        for i in range(len(pcs)):
            for j in range(i+1, len(pcs)):
                a,bb=pcs[i],pcs[j]
                if bb['start'] >= a['start']+a['dur']-0.08: break
                ov=round(min(a['start']+a['dur'], bb['start']+bb['dur'])-bb['start'],3)
                if ov>0.08:
                    found+=1; print(f"  OVERLAP {ov}s: [{a['key']} {a['start']}-{round(a['start']+a['dur'],3)}] vs [{bb['key']} {bb['start']}-{round(bb['start']+bb['dur'],3)}]")
        if not found: print('  (none — audio is clean)')
        rsg=[e for e in log if 'rsg' in e['key'] and plays(e)]
        print(f"\nrsg countdowns that actually sound: {len(rsg)} -> {[e['at'] for e in rsg]}")
        print('errors:', errs[:3]); await b.close()
        return found
asyncio.run(main())
