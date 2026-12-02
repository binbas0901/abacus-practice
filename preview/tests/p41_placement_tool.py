import asyncio, os
from playwright.async_api import async_playwright
# The onboarding level-check must match the "abacus at home?" answer: a child who said NO gets the on-screen
# soroban to work on (not a keypad); a child who said YES keeps the keypad they type into after using their abacus.
# v2.0.x: onboarding migrated to shadow-DOM kits. The level check is <ab-check-screen> (#suCheckKit) with the pad
# slotted into the light-DOM host #suPadKit. Setup.open('check') jumps straight to the placement — exactly this flow.
PORT = os.environ.get('PORT', '8765')
URL = f'http://localhost:{PORT}/index.html'
fails = 0
def check(label, ok, extra=''):
    global fails
    print(('PASS ' if ok else 'FAIL ') + label + (('  ' + str(extra)) if extra else ''))
    if not ok: fails += 1

def digit(v, rod): return (v // 10 ** rod) % 10
async def tap(pg, rod, kind, k=0):
    sel = f'#suPadKit .to-beadhost .abx-rod[data-rod="{rod}"] .abx-bead[data-kind="{kind}"]' + (f'[data-k="{k}"]' if kind == 'e' else '') + ' .abx-lens'
    await pg.click(sel)
async def do_action(pg, cur, a):
    rod, d = a['rod'], a['delta']; v = digit(cur, rod); e = v % 5
    if a['bead'] == 'heaven': await tap(pg, rod, 'h')
    else: await tap(pg, rod, 'e', e + d - 1 if d > 0 else e + d)
    return cur + d * 10 ** rod
async def by_method(pg, cur, term):
    plan = await pg.evaluate(f"AbacusInput.checkMethod({cur},{term},[]).expected.beads")
    for a in plan: cur = await do_action(pg, cur, a)
    return cur

# Jump straight to the placement/level-check with the abacus answer preset (name already chosen).
async def to_check(pg, abacus):
    await pg.evaluate("localStorage.clear()")
    await pg.evaluate("()=>{ App.settings.name='Leo'; App.settings.hasAbacus=%s; App.saveSettings(); }" % ('true' if abacus == 'yes' else 'false'))
    await pg.evaluate("window.Setup.open('check')")
    await pg.wait_for_function("()=>{const k=document.getElementById('suCheckKit'); const h=document.querySelector('#suPadKit'); return !!k && !k.hidden && !!h && h.children.length>0;}", timeout=20000)
    await pg.wait_for_timeout(400)

# Read the current problem terms straight off the <ab-check-screen> shadow DOM.
async def check_terms(pg):
    return await pg.evaluate("""()=>{const k=document.getElementById('suCheckKit'); return [...k.shadowRoot.querySelectorAll('.prob .term')].map(t=>{const v=parseInt(t.querySelector('b').textContent,10); return t.classList.contains('neg')?-v:v;});}""")

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--no-sandbox', '--autoplay-policy=no-user-gesture-required'])
        pg = await (await b.new_context(viewport={'width': 1180, 'height': 820})).new_page()
        errs = []; pg.on('pageerror', lambda e: errs.append(str(e)))
        await pg.goto(URL); await pg.wait_for_timeout(300)

        # NO abacus at home -> on-screen soroban, no keypad; the child works each problem on the beads.
        await to_check(pg, 'no')
        beads = await pg.eval_on_selector_all('#suPadKit .abx-svg', 'e=>e.length')
        keys = await pg.eval_on_selector_all('#suPadKit .toy-key', 'e=>e.length')
        readout = await pg.evaluate("()=>{const k=document.getElementById('suCheckKit'); return (k.textContent||'');}")
        check('no-abacus placement shows an on-screen soroban', beads >= 1, f'svg={beads}')
        check('no-abacus placement has no keypad', keys == 0, f'keys={keys}')
        check('no-abacus placement gives the child the live bead readout to work on', 'Abacus shows' in readout, repr(readout[:60]))
        # and the child can actually solve a problem on it
        terms = await check_terms(pg)
        answer = sum(terms); cur = 0
        for t in terms: cur = await by_method(pg, cur, t)
        shown = await pg.evaluate("()=>{const k=document.getElementById('suCheckKit'); return (k.ansEl.textContent||'').trim();}")
        check('building the sum on the beads shows the answer', shown == str(answer), f'shown={shown} answer={answer} terms={terms}')
        await pg.evaluate("()=>document.getElementById('suCheckKit').goBtn.click()")
        ok = False
        try:
            await pg.wait_for_function("()=>{const k=document.getElementById('suCheckKit'); return !!k.shadowRoot.querySelector('.fb.ok');}", timeout=4000); ok = True
        except Exception: ok = False
        check('submitting the soroban value is read + accepted as correct', ok)

        # YES abacus at home -> keypad path (they use their real abacus, then type the answer)
        await to_check(pg, 'yes')
        beads2 = await pg.eval_on_selector_all('#suPadKit .abx-svg', 'e=>e.length')
        keys2 = await pg.eval_on_selector_all('#suPadKit .toy-key', 'e=>e.length')
        readout2 = await pg.evaluate("()=>{const k=document.getElementById('suCheckKit'); return (k.textContent||'');}")
        check('has-abacus placement keeps the keypad', keys2 >= 9, f'keys={keys2}')
        check('has-abacus placement has no on-screen soroban', beads2 == 0, f'svg={beads2}')
        check('has-abacus placement does NOT show the on-screen bead readout', 'Abacus shows' not in readout2, repr(readout2[:60]))

        check('no page errors', not errs, errs[:3])
        await b.close()
    print(f"\n{'ALL PASS' if fails == 0 else str(fails) + ' FAIL'}")
    raise SystemExit(1 if fails else 0)

asyncio.run(main())
