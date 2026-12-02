import asyncio, re, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from playwright.async_api import async_playwright
from _helpers import pass_gate
def check(label, ok, extra=''): print(('PASS ' if ok else 'FAIL ')+label+(('  '+str(extra)) if extra else ''))
# The grown-ups gate is a shadow-DOM keypad kit now; pass_gate drives it (or the text fallback) and lands in #parent.
async def gate(pg):
    await pass_gate(pg, open_first=True)
    await pg.wait_for_selector('#parent.active', timeout=10000); await pg.wait_for_timeout(400)
async def pick_treat(pg, name):   # expand a treat card (JS click: off-screen cards fail Playwright actionability)
    await pg.evaluate("n=>{const c=[...document.querySelectorAll('.tcard')].find(x=>x.textContent.includes(n)); if(c&&!c.classList.contains('hi')) c.click();}", name)
    await pg.wait_for_timeout(300)
async def treat_btn(pg, name, attr):   # click the [data-goal]/[data-get] button inside the expanded treat card
    await pg.evaluate("a=>{const [n,at]=a; const c=[...document.querySelectorAll('.tcard')].find(x=>x.textContent.includes(n)); const btn=c&&c.querySelector('['+at+']'); if(btn) btn.click();}", [name, attr])
    await pg.wait_for_timeout(300)
async def jclick(pg, sel):   # JS click: room/shop/grown-up nav + control buttons sit off-screen at the test viewport
    await pg.evaluate("s=>{const e=document.querySelector(s); if(e) e.click();}", sel); await pg.wait_for_timeout(150)
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--no-sandbox','--autoplay-policy=no-user-gesture-required'])
        pg = await b.new_page(viewport={'width':1180,'height':820}); await pg.add_init_script(open(__import__('os').path.join(__import__('os').path.dirname(__import__('os').path.abspath(__file__)),'seed_init.js')).read()); errs=[]; pg.on('pageerror', lambda e: errs.append(str(e))); pg.on('dialog', lambda d: asyncio.ensure_future(d.accept()))
        await pg.goto('http://localhost:%s/index.html' % __import__('os').environ.get('PORT','8765')); await pg.evaluate("localStorage.setItem('abacus.settings', JSON.stringify({name:'Mia', settingsVersion:5, sfx:false, speakFeedback:false}))"); await pg.reload(); await pg.wait_for_timeout(500)
        check('home bead chip and jar start empty', (await pg.text_content('#roomBeads')).strip()=='0' and (await pg.text_content('#jar .jar-n')).strip()=='0' and await pg.locator('#jar .j-bead').count()==0, await pg.text_content('#jar'))
        # a finished GAME earns nothing (games are just for fun now) — run the real game-completion path (as p3_fun does)
        await pg.evaluate("window.App.activityDone('game',{gold:true,leveled:true,game:'pop'})"); await pg.wait_for_timeout(300)
        w=json.loads(await pg.evaluate("window.__legacy('fun')"))['wallet']
        check('finishing a game earns NO beads (games are just for fun now)', w['beads']==0, w)
        # shop: My Room -> treat jar
        await pg.evaluate("document.getElementById('doorRoom').click()"); await pg.wait_for_selector('#room.active')
        check('jar stays empty after a game (no beads earned)', (await pg.text_content('#roomBeads')).strip()=='0', await pg.text_content('#jar .jar-n'))
        await jclick(pg, '#jar'); await pg.wait_for_selector('#shop.active')
        names = await pg.eval_on_selector_all('.tcard .tname','els=>els.map(e=>e.textContent)')
        check('shop lists the new treats, cheapest first', names==['Piece of candy','Mac & cheese','New stencil','Ice cream','Chick-fil-A','Texas Roadhouse','New books'], names)
        await pg.screenshot(path='/tmp/p3_shop0.png')
        await pick_treat(pg, 'Ice cream'); await treat_btn(pg, 'Ice cream', 'data-goal'); await pg.wait_for_timeout(300)
        check('save for the ice cream outing', await pg.locator('.tcard.goal:has-text("Ice cream")').count()==1, await pg.text_content('#bixShop .bubble'))
        await jclick(pg, '#exitShop'); await pg.wait_for_selector('#room.active'); await pg.wait_for_timeout(300)
        check('jar shows the goal tag + Juni counts the beads still to go (Bixi mounted)', 'Ice cream' in await pg.text_content('#jar .jar-sub') and await pg.locator('#jar .j-goal').count()==1 and 'more bead' in await pg.text_content('#roomJuni') and await pg.locator('#bixRoom .bix').count()>=1, f"{await pg.text_content('#jar .jar-sub')} | {await pg.text_content('#roomJuni')}")
        await pg.screenshot(path='/tmp/p3_home_jar.png'); await jclick(pg, '#exitRoom')
        # grown-up adds beads
        await gate(pg); await jclick(pg, '[data-adj="5"]'); await jclick(pg, '[data-adj="1"]'); bead_txt = await pg.text_content('#tpBeads')
        await pg.screenshot(path='/tmp/p3_parent_treats.png')
        await jclick(pg, '#parentDone'); await pg.evaluate("document.getElementById('doorRoom').click()"); await jclick(pg, '#roomWish'); await pg.wait_for_selector('#shop.active')
        can = await pg.eval_on_selector_all('.tcard.can .tname','els=>els.map(e=>e.textContent)')
        check('with beads, cheap treats unlock', 'Mac & cheese' in can and 'Texas Roadhouse' not in can, f"beads={bead_txt} can={can}")
        await pick_treat(pg, 'Mac & cheese'); await treat_btn(pg, 'Mac & cheese', 'data-get'); await pg.wait_for_selector('#shopAsk.active'); await pg.screenshot(path='/tmp/p3_ask.png')
        await jclick(pg, '#askYes'); await pg.wait_for_timeout(600)
        await pg.screenshot(path='/tmp/p3_shop_bought.png')
        w=json.loads(await pg.evaluate("window.__legacy('fun')"))['wallet']
        check('buy a treat: beads spent, ticket made', w['tickets'][-1]['name']=='Mac & cheese' and not w['tickets'][-1]['given'] and w['beads']==int(bead_txt)-5, f"beads={w['beads']} tickets={[t['name'] for t in w['tickets']]} | shop shows: {await pg.text_content('#shopTickets')}")
        await jclick(pg, '#exitShop'); await jclick(pg, '#exitRoom'); await gate(pg)
        check('ticket shows in Grown-ups', 'Mac & cheese' in await pg.text_content('#tpTickets'), (await pg.text_content('#tpTickets'))[:60])
        await jclick(pg, '#tpTickets [data-give]'); await pg.wait_for_timeout(200)
        check('mark given', 'Nothing waiting' in await pg.text_content('#tpTickets'), await pg.text_content('#tpTickets'))
        # edit list
        await pg.fill('#tpList tr:nth-child(1) input[data-f=price]', '2'); await pg.dispatch_event('#tpList tr:nth-child(1) input[data-f=price]','change')
        await jclick(pg, '#tpAdd'); last='#tpList tr:last-child'
        await pg.select_option(f'{last} select[data-f=emoji]','🛝')   # the picture is chosen by name (drawn pictures, no emoji on screen)
        await pg.fill(f'{last} input[data-f=name]','Library visit'); await pg.dispatch_event(f'{last} input[data-f=name]','change')
        await pg.fill(f'{last} input[data-f=price]','15'); await pg.dispatch_event(f'{last} input[data-f=price]','change')
        st=json.loads(await pg.evaluate("window.__legacy('settings')"))
        check('grown-up edits price + adds non-food treat', st['treats'][0]['price']==2 and st['treats'][-1]['name']=='Library visit', [(t['emoji'],t['name'],t['price']) for t in st['treats']])
        await jclick(pg, '#parentDone'); await pg.evaluate("document.getElementById('doorRoom').click()"); await jclick(pg, '#jar'); await pg.wait_for_selector('#shop.active')
        check('shop reflects edits; no emoji anywhere on the shop or grown-ups treat list', 'Library visit' in await pg.text_content('#shopCards') and not re.search('[\U0001F000-\U0001FAFF\u2600-\u27BF\u2B50]', (await pg.inner_text('#shop')) + (await pg.evaluate("document.querySelector('#guTreats').innerText"))))
        print('errors:', errs); await b.close()
asyncio.run(main())
