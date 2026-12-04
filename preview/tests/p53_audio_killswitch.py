import asyncio, os
from playwright.async_api import async_playwright
# v2.0.18: proves the audio "kill switch". On real iOS, calling source.stop() does not always cancel a clip that was
# already scheduled ahead on the clock — that is how two voices ended up talking over each other. The fix routes every
# voice clip through a gain "bus" and disconnects it on Speaker.stop(), which severs ALL scheduled audio from the output
# regardless of whether source.stop() worked. This test SIMULATES the device failure (source.stop made a no-op) and
# asserts: clips connect to the bus, Speaker.stop() disconnects that exact bus, and the next clip gets a fresh bus.
PORT = os.environ.get('PORT', '8777'); URL = f'http://localhost:{PORT}/index.html'
fails = 0
def check(label, ok, extra=''):
    global fails; print(('PASS ' if ok else 'FAIL ') + label + (('  ' + str(extra)) if (not ok and extra != '') else ''))
    if not ok: fails += 1
PROBE = r"""()=>{
  const S = window.App.Speaker; const c = S.ensureCtx();
  // SIMULATE THE DEVICE BUG: source.stop() does nothing, so per-source cancellation can't save us.
  try{ Object.getPrototypeOf(c.createBufferSource()).stop = function(){ /* no-op: device-style failure */ }; }catch(e){}
  // track gain disconnects so we can prove the bus was severed
  const G = Object.getPrototypeOf(c.createGain()); const origDisc = G.disconnect;
  G.disconnect = function(){ this.__disconnected = true; return origDisc.apply(this, arguments); };
  const mkbuf = ()=>{ const b=c.createBuffer(1, Math.round(c.sampleRate*0.3), c.sampleRate); b.getChannelData(0).fill(0.1); return b; };
  // schedule a clip -> it must connect to the bus
  S.playClip('test:A', mkbuf(), c.currentTime+0.05, undefined, 0.3);
  const busA = S._bus, busAconnected = !!(busA);
  // now STOP — even though source.stop is a no-op, the bus must be disconnected (clip A can no longer reach output)
  S.stop();
  const busA_disconnected = !!(busA && busA.__disconnected);
  const busCleared = (S._bus == null);
  // next clip must get a FRESH bus (audible), not the dead one
  S.playClip('test:B', mkbuf(), c.currentTime+0.05, undefined, 0.3);
  const busB = S._bus;
  return { busAconnected, busA_disconnected, busCleared, freshBus: !!(busB && busB!==busA), busBdisconnected: !!(busB && busB.__disconnected) };
}"""
async def main():
    async with async_playwright() as pw:
        b = await pw.chromium.launch(headless=True, executable_path='/usr/bin/google-chrome',
            args=['--no-sandbox','--autoplay-policy=no-user-gesture-required'])
        pg = await (await b.new_context(viewport={'width':1180,'height':820})).new_page()
        errs=[]; pg.on('pageerror', lambda e: errs.append(str(e)))
        await pg.goto(URL); await pg.wait_for_function('window.App && window.App.Speaker', timeout=30000)
        await pg.evaluate('()=>window.App.Speaker.unlock()'); await pg.wait_for_timeout(200)
        r = await pg.evaluate(PROBE)
        check('a voice clip plays through the gain bus', r['busAconnected'], r)
        check('Speaker.stop() disconnects the bus (severs already-scheduled audio even when source.stop() fails)', r['busA_disconnected'], r)
        check('the dead bus is cleared after stop()', r['busCleared'], r)
        check('the next clip gets a FRESH, still-connected bus (new audio unaffected)', r['freshBus'] and not r['busBdisconnected'], r)
        check('no page errors', not errs, errs[:3])
        await b.close()
    print('\nALL PASS' if not fails else f'\n{fails} FAIL(S)')
    return 1 if fails else 0
import sys
sys.exit(asyncio.run(main()))
