import asyncio, os
from playwright.async_api import async_playwright
# REAL audio-recovery test (not a guess): force the Web Audio context into the exact states iOS puts it in when the app
# is backgrounded or left idle, and prove the app recovers so numbers still play.
#   1) SUSPENDED (background/idle): revive() must resume the SAME context -> running.
#   2) CLOSED/dead (interrupted, resume impossible): revive() must rebuild a NEW context, RE-DECODE the voice onto it,
#      and a number clip must then schedule on the running context without throwing (the old stale-buffer path was the
#      "had to kill the browser" bug).
PORT = os.environ.get('PORT', '8777'); URL = f'http://localhost:{PORT}/index.html'
fails = 0
def check(label, ok, extra=''):
    global fails; print(('PASS ' if ok else 'FAIL ') + label + (('  ' + str(extra)) if (not ok and extra != '') else ''))
    if not ok: fails += 1
SEED = """()=>{ localStorage.setItem('abacus.settings', JSON.stringify({name:'June',settingsVersion:7,voice:'juni',sfx:false,hasAbacus:true,speakFeedback:false})); }"""
async def main():
    async with async_playwright() as pw:
        b = await pw.chromium.launch(headless=True, executable_path='/usr/bin/google-chrome',
            args=['--no-sandbox', '--autoplay-policy=no-user-gesture-required'])
        pg = await (await b.new_context()).new_page()
        errs = []; pg.on('pageerror', lambda e: errs.append(str(e)))
        await pg.goto(URL); await pg.wait_for_function('window.App && window.App.Speaker', timeout=30000)
        await pg.evaluate(SEED); await pg.reload(); await pg.wait_for_function('window.App && window.App.Speaker', timeout=30000)
        await pg.wait_for_timeout(300)
        # prime: unlock (gesture) + load the number voice, like a real session
        prep = await pg.evaluate("""async()=>{ const S=window.App.Speaker; S.unlock(); await S.prepare();
            return { kind:S.kind(), state:S.ctx&&S.ctx.state, hasSprite:!!S.sprite.juni, hasBytes:!!S.spriteB64.juni, n5:!!(S.spriteMap.juni&&S.spriteMap.juni.n5) }; }""")
        check('number voice is the sprite voice', prep['kind']=='sprite', prep)
        check('voice loaded + bytes cached for re-decode', prep['hasSprite'] and prep['hasBytes'], prep)
        check('audio context is running after unlock', prep['state']=='running', prep)
        check('a number clip (n5) exists in the voice', prep['n5'], prep)

        # 1) SUSPENDED -> revive must resume the SAME context
        r1 = await pg.evaluate("""async()=>{ const S=window.App.Speaker; const before=S.ctx; await S.ctx.suspend();
            const sus=S.ctx.state; await S.revive();
            return { suspended:sus, after:S.ctx.state, sameCtx:S.ctx===before }; }""")
        check('context goes suspended when iOS backgrounds/idles it', r1['suspended']=='suspended', r1)
        check('revive() RESUMES a suspended context back to running', r1['after']=='running', r1)
        check('a suspend+resume keeps the same context (no needless rebuild)', r1['sameCtx'], r1)
        # a clip still schedules after the resume
        s1 = await pg.evaluate("""()=>{ const S=window.App.Speaker; try{ const ms=S.sayClip('n5'); return {ms, state:S.ctx.state, threw:false}; }catch(e){ return {threw:true, err:String(e)}; } }""")
        check('a number still plays after suspend->resume (no throw, running ctx)', (not s1.get('threw')) and s1.get('ms',0)>0 and s1.get('state')=='running', s1)

        # 2) CLOSED/dead -> revive must rebuild + RE-DECODE, and a clip must schedule on the new context
        r2 = await pg.evaluate("""async()=>{ const S=window.App.Speaker; const oldCtx=S.ctx; const oldBuf=S.sprite.juni;
            window.__oldClosed=false; try{ await S.ctx.close(); window.__oldClosed=(oldCtx.state==='closed'); }catch(e){}
            await S.revive();
            let ms=0, threw=false, err=''; try{ ms=S.sayClip('n5'); }catch(e){ threw=true; err=String(e); }
            return { closedOld:window.__oldClosed, newCtx:S.ctx!==oldCtx, state:S.ctx.state, reDecoded:S.sprite.juni!==oldBuf, ms, threw, err }; }""")
        check('a dead context is detected (old one closed)', r2['closedOld'], r2)
        check('revive() REBUILDS a new running context when resume is impossible', r2['newCtx'] and r2['state']=='running', r2)
        check('the voice is RE-DECODED onto the new context (no stale buffer)', r2['reDecoded'], r2)
        check('a number plays on the rebuilt context (the "kill the browser" bug is gone)', (not r2['threw']) and r2['ms']>0, r2)

        check('no page errors through the whole recovery', not errs, errs[:3])
        await b.close()
    print(('\nALL PASS' if not fails else f'\n{fails} FAIL(S)'))
    return 1 if fails else 0
import sys
sys.exit(asyncio.run(main()))
