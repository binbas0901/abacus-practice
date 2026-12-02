import asyncio, os, sys
sys.path.insert(0, os.path.dirname(__file__))
from playwright.async_api import async_playwright
from _helpers import pass_gate
# Quick win (v4.54): the child's FIRST real interaction is one guaranteed soroban success, right after meeting Bixi and
# BEFORE the grown-up "do you have an abacus?" question / placement. Teach-Bixi framing: slide one earth bead up to make 1
# on the on-screen soroban (AbacusInput). This suite drives a fresh profile and asserts the beat appears in the right
# place, nudges the exact bead, succeeds on make-1, re-nudges on a pause, and stays robust with voice OFF and when audio
# fails/hangs (the beat() pattern never blocks on audio).
# v2.0.x: onboarding is now shadow-DOM kits — greeting (#suGreeting) -> grown-up gate -> welcome/name (#suWelcome) ->
# meet Bixi (#suMeetKit) -> quick win (<ab-activity-screen id="suWinKit">, soroban in #suWinHostKit) -> abacus question
# (#suChooseKit) -> level -> check (#suCheckKit). Captions live on each kit's <ab-bubble> (readable via el.bubble._text).
PORT = os.environ.get('PORT', '8765')
URL = f'http://localhost:{PORT}/index.html'
SHOTS = '/tmp/v454'
TARGET = '#suWinHostKit .abx-bead[data-kind="e"][data-k="0"]'
fails = 0
def check(label, ok, extra=''):
    global fails
    print(('PASS ' if ok else 'FAIL ') + label + (('  ' + str(extra)) if extra else ''))
    if not ok: fails += 1

# Fresh profile -> greeting -> gate -> name -> meet -> quick win. pre_start_js runs on the greeting screen (set audio).
async def reach_quickwin(pg, name, pre_start_js=None):
    await pg.evaluate("localStorage.clear()"); await pg.reload()
    await pg.wait_for_function("()=>{const g=document.getElementById('suGreeting');return !!g&&!g.hidden;}", timeout=20000)
    if pre_start_js: await pg.evaluate(pre_start_js)
    await pg.evaluate("()=>document.getElementById('suGreeting').dispatchEvent(new CustomEvent('ab-action',{detail:{action:'start'}}))")
    await pass_gate(pg, open_first=False)   # the grown-up gate (kit keypad / text fallback)
    await pg.wait_for_function("()=>{const w=document.getElementById('suWelcome');return !!w&&!w.hidden;}", timeout=20000)
    await pg.evaluate("(n)=>{const w=document.getElementById('suWelcome'); w.value=n; w.dispatchEvent(new CustomEvent('ab-action',{detail:{action:'submit'}}));}", name)
    # the meet-Bixi cutscene runs, then hands to the quick win
    await pg.wait_for_function("()=>{const s=document.getElementById('suWinKit');return !!s&&!s.hidden;}", timeout=25000)
    await pg.wait_for_timeout(400)

def win_cap(pg):    return pg.evaluate("()=>{const s=document.getElementById('suWinKit'); return (s.bubble&&s.bubble._text)||'';}")
def choose_cap(pg): return pg.evaluate("()=>{const c=document.getElementById('suChooseKit'); const bb=c.shadowRoot&&c.shadowRoot.querySelector('ab-bubble'); return (bb&&bb._text)||'';}")

async def main():
    os.makedirs(SHOTS, exist_ok=True)
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--no-sandbox', '--autoplay-policy=no-user-gesture-required'])
        pg = await (await b.new_context(viewport={'width': 1180, 'height': 820})).new_page()
        errs = []; pg.on('pageerror', lambda e: errs.append(str(e)))
        await pg.goto(URL)

        # ---- 1. voice OFF: appears after meeting Bixi, before placement; nudges the right bead; make-1 advances ----
        await reach_quickwin(pg, 'June', "()=>{try{App.settings.bixTalks=false;}catch(e){}}")
        st = await pg.evaluate("""()=>({
          winOn: !document.getElementById('suWinKit').hidden,
          abacusYet: !document.getElementById('suChooseKit').hidden,
          svg: document.querySelectorAll('#suWinHostKit .abx-svg').length })""")
        check('quick win is the step right after meeting Bixi, BEFORE the abacus question/placement',
              st['winOn'] and not st['abacusYet'], st)
        check('quick win shows the on-screen soroban (AbacusInput)', st['svg'] == 1, st)
        # the exact bead to move (earth k=0 = make 1) carries the animated nudge (pulsing ring + up-arrow)
        await pg.wait_for_selector(TARGET + '.qw-nudge', timeout=20000)
        nud = await pg.evaluate("(sel)=>{const b=document.querySelector(sel);return {nudge:b.classList.contains('qw-nudge'), ring:!!b.querySelector('.qw-ring'), arrow:!!b.querySelector('.qw-arrow')};}", TARGET)
        check('the exact bead (earth k=0) is nudged with a ring + up-arrow', nud['nudge'] and nud['ring'] and nud['arrow'], nud)
        jb = await win_cap(pg)
        check('Juni frames it on screen (teach-Bixi, make 1)', 'Bixi' in jb and '1' in jb, repr(jb))
        await pg.screenshot(path=f'{SHOTS}/qw_prompt.png')

        # a pause re-nudges: drop the highlight, wait, and it comes back on its own (idle re-nudge)
        await pg.evaluate("(sel)=>document.querySelector(sel).classList.remove('qw-nudge')", TARGET)
        reappeared = True
        try: await pg.wait_for_selector(TARGET + '.qw-nudge', timeout=9000)
        except Exception: reappeared = False
        check('if the child pauses, the nudge gently re-appears (idle re-nudge)', reappeared)

        # slide the bead up to make 1 -> readout shows 1 -> immediate success -> advances to the abacus question
        # (force: the nudge ring overlays the bead; the real tap handler is delegated via closest('.abx-bead'))
        await pg.click(TARGET, force=True)
        await pg.wait_for_timeout(300)
        ro = (await pg.evaluate("()=>(document.querySelector('#suWinHostKit .abx-readout')||{}).textContent||''"))
        check('making 1: the readout shows 1', '1' in ro, repr(ro))
        jbw = await win_cap(pg)
        check('making 1: Juni gives a specific process-praise line', 'did it' in jbw.lower() or 'made 1' in jbw.lower(), repr(jbw))
        await pg.screenshot(path=f'{SHOTS}/qw_success.png')
        await pg.wait_for_function("()=>{const c=document.getElementById('suChooseKit');return !!c&&!c.hidden;}", timeout=20000)
        adv = await pg.evaluate("()=>(!document.getElementById('suChooseKit').hidden) && document.getElementById('suWinKit').hidden")
        chc = await choose_cap(pg)
        check('success advances to the abacus question, with placement still to follow', adv and 'abacus' in chc.lower(), repr(chc))
        # the existing placement check still comes after (abacus: no -> level -> find my level -> check screen)
        await pg.evaluate("()=>document.getElementById('suChooseKit').dispatchEvent(new CustomEvent('ab-choose',{detail:{id:'no'}}))")
        await pg.wait_for_timeout(400)
        await pg.evaluate("()=>document.getElementById('suChooseKit').dispatchEvent(new CustomEvent('ab-choose',{detail:{id:'check'}}))")
        reached = True
        try: await pg.wait_for_function("()=>{const k=document.getElementById('suCheckKit');return !!k&&!k.hidden;}", timeout=20000)
        except Exception: reached = False
        check('placement check still follows the quick win', reached)
        await pg.screenshot(path=f'{SHOTS}/qw_then_placement.png')

        # ---- 2. audio FAILS/HANGS with voice ON: the beat() pattern must still reach + pass the quick win ----
        await reach_quickwin(pg, 'Kai', "()=>{ window.App.settings.bixTalks=true; window.Classroom.Voice.play=function(){ return new Promise((_,rej)=>setTimeout(()=>rej(new Error('audio fail')),10)); }; }")
        check('audio fails: the quick win still appears (never blocks on audio)', not (await pg.evaluate("()=>document.getElementById('suWinKit').hidden")))
        jb2 = await win_cap(pg)
        check('audio fails: the words are still on screen (bubble shows the prompt)', 'Bixi' in jb2 and '1' in jb2, repr(jb2))
        await pg.wait_for_selector(TARGET + '.qw-nudge', timeout=20000)
        await pg.click(TARGET, force=True)
        reached2 = True
        try: await pg.wait_for_function("()=>{const c=document.getElementById('suChooseKit');return !!c&&!c.hidden;}", timeout=25000)
        except Exception: reached2 = False
        check('audio fails: making 1 still succeeds and advances', reached2)

        check('no page errors', not errs, errs[:3])
        await b.close()

asyncio.run(main())
print('\n' + ('ALL PASS' if not fails else 'FAILURES'))
import sys as _s; _s.exit(1 if fails else 0)
