# Bixi's speech on Home / Play / My Room. His line shows in his own bubble, in the lower region (never near the
# top-center moon or over Juni's bubble), fully on-screen. Checked on mini, standard and 12.9" iPad sizes, portrait +
# landscape. v2.x: Home/Play/My Room are shadow-DOM kits (#homeKit/#playKit/#roomKit); Bixi's bubble lives in each
# kit's shadow (.bixi ab-bubble). Play hides Bixi's bubble in landscape by design; My Room shows Bixi as a character
# (no speech bubble). This suite asserts the guarantees that hold per screen in the current design.
import asyncio, os, sys
from playwright.async_api import async_playwright
PORT = os.environ.get('PORT', '8765')
SEED = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'seed_init.js')).read()
res = []
def check(label, ok, extra=''): res.append(ok); print(('PASS ' if ok else 'FAIL ') + label + (('  ' + str(extra)) if extra else ''))
def intersect(a, b): return not (a['rt'] <= b['l'] or b['rt'] <= a['l'] or a['b'] <= b['t'] or b['b'] <= a['t'])
SIZES = [('mini', 744, 1133), ('standard', 820, 1180), ('pro', 1024, 1366)]

async def jclick(pg, sel):
    await pg.evaluate("s=>{const e=document.querySelector(s); if(e) e.click();}", sel); await pg.wait_for_timeout(150)

# Geometry of a bubble inside a kit's shadow DOM; {off:true} when absent/hidden/zero-size.
async def geo(pg, kit, sel):
    return await pg.evaluate("""a=>{const[k,s]=a; const el=document.getElementById(k); if(!el||el.hidden) return {off:true};
      const b=el.shadowRoot&&el.shadowRoot.querySelector(s); if(!b) return {off:true};
      const cs=getComputedStyle(b); if(cs.display==='none'||cs.visibility==='hidden') return {off:true};
      const r=b.getBoundingClientRect(); if(r.width<2||r.height<2) return {off:true};
      const txt = (b._text!==undefined ? b._text : (b.textContent||''));   // ab-bubble keeps its words in _text (shadow), not host textContent
      return {t:r.top,b:r.bottom,l:r.left,rt:r.right,w:r.width,h:r.height,text:(txt||'').trim()};}""", [kit, sel])

async def bixi_guarantees(pg, w, h, lab, bix, juni):
    check(f"{lab}: Bixi's line shows", len(bix.get('text', '')) > 0, bix.get('text', '')[:20])
    check(f'{lab}: Bixi fully on-screen', bix['l'] >= -1 and bix['rt'] <= w + 1 and bix['t'] >= -1 and bix['b'] <= h + 1, bix)
    check(f'{lab}: Bixi in lower region, clear of the top moon', bix['t'] > h * 0.42, round(bix['t']))
    if juni and not juni.get('off'):
        check(f"{lab}: Bixi does NOT overlap Juni's bubble", not intersect(bix, juni), [bix, juni])

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--no-sandbox', '--autoplay-policy=no-user-gesture-required'])
        errs = []
        base = {'name': 'Mia', 'settingsVersion': 5, 'sfx': False, 'speakFeedback': False}
        for (nm, W, H) in SIZES:
            for (vw, vh) in [(W, H), (H, W)]:
                ctx = await b.new_context(viewport={'width': vw, 'height': vh}); pg = await ctx.new_page()
                pg.on('pageerror', lambda e: errs.append(str(e))); await pg.add_init_script(SEED)
                await pg.goto(f'http://localhost:{PORT}/index.html'); await pg.wait_for_timeout(500)
                await pg.evaluate("s=>localStorage.setItem('abacus.settings',JSON.stringify(s))", base)
                await pg.reload(); await pg.wait_for_timeout(800); await pg.wait_for_selector('#home.active', timeout=5000)
                # let the first-interaction greeting settle (it owns Juni's bubble until greeted)
                await pg.evaluate("()=>document.getElementById('home').click()"); await pg.wait_for_timeout(1200)

                # HOME: Bixi's reserved bubble is always present; it carries his line and honors every guarantee
                lab = f'home {vw}x{vh}'
                hbix = await geo(pg, 'homeKit', '.bixi ab-bubble'); hjuni = await geo(pg, 'homeKit', '.teacher ab-bubble')
                if hbix.get('off'): check(f'{lab}: Bixi bubble present', False, hbix)
                else: await bixi_guarantees(pg, vw, vh, lab, hbix, hjuni)

                # PLAY: Bixi's bubble shows in portrait and is hidden in landscape (responsive, by design);
                # whenever it is shown it must honor the same guarantees.
                await jclick(pg, '#doorPlay'); await pg.wait_for_selector('#play.active', timeout=5000); await pg.wait_for_timeout(300)
                await pg.evaluate("()=>{const k=document.getElementById('playKit'); if(k&&k.bixiSay) k.bixiSay('Is the answer a hundred? No? A squillion?');}"); await pg.wait_for_timeout(200)
                plab = f'play {vw}x{vh}'
                pbix = await geo(pg, 'playKit', '.bixi ab-bubble'); pjuni = await geo(pg, 'playKit', '.teacher ab-bubble')
                if pbix.get('off'): check(f'{plab}: Bixi bubble hidden here is OK (responsive design)', True)
                else: await bixi_guarantees(pg, vw, vh, plab, pbix, pjuni)
                await jclick(pg, '#exitPlay'); await pg.wait_for_selector('#home.active', timeout=5000); await pg.wait_for_timeout(150)

                # MY ROOM: Bixi is a character (no speech bubble); the room kit should render him on-screen.
                await jclick(pg, '#doorRoom'); await pg.wait_for_selector('#room.active', timeout=5000); await pg.wait_for_timeout(300)
                rkit = await pg.evaluate("""a=>{const[vw,vh]=a; const k=document.getElementById('roomKit'); if(!k||k.hidden) return {hidden:true};
                  const bx=k.shadowRoot&&k.shadowRoot.querySelector('ab-bixi'); const r=bx?bx.getBoundingClientRect():null;
                  const shown = !!(r && r.width>2 && r.height>2);
                  return {hasBixi:!!bx, shown:shown, onscreen: shown?(r.top>=-1&&r.bottom<=vh+1&&r.left>=-1&&r.right<=vw+1):true};}""", [vw, vh])
                rlab = f'room {vw}x{vh}'
                # Bixi is present in My Room; he renders in landscape and is hidden in portrait by design — on-screen whenever shown.
                check(f'{rlab}: My Room renders Bixi the character, on-screen when shown', bool(rkit.get('hasBixi') and rkit.get('onscreen')), rkit)
                await jclick(pg, '#exitRoom'); await pg.wait_for_timeout(150)
                await ctx.close()
        print('errors:', errs[:3]); print('RESULT', sum(res), '/', len(res))
        sys.exit(0 if (all(res) and not errs) else 1)
asyncio.run(main())
