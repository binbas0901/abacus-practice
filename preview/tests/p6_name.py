import asyncio, re, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _helpers import pass_gate
from playwright.async_api import async_playwright
def check(label, ok, extra=''): print(('PASS ' if ok else 'FAIL ')+label+(('  '+str(extra)) if extra else ''))
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--no-sandbox'])
        ctx = await b.new_context(viewport={'width':1180,'height':820}, accept_downloads=True); pg = await ctx.new_page(); errs=[]; pg.on('pageerror', lambda e: errs.append(str(e)))
        await pg.add_init_script(open(__import__('os').path.join(__import__('os').path.dirname(__import__('os').path.abspath(__file__)),'seed_init.js')).read())
        await pg.goto('http://localhost:%s/index.html' % __import__('os').environ.get('PORT','8765')); await pg.wait_for_timeout(1000)
        bub = await pg.text_content('#homeJuni')
        check('existing device without a name: Juni asks for it', "don't know your name" in bub, bub)
        await pg.screenshot(path='/tmp/nm_home.png')
        await pg.evaluate("document.querySelector('#homeSky .toy-moon').click()"); await pg.wait_for_selector('#nameAsk.active'); await pg.wait_for_timeout(300); await pg.screenshot(path='/tmp/nm_ask.png')
        await pg.fill('#nameAskIn','Mia'); await pg.click('#nameAskOk'); await pg.wait_for_timeout(500)
        st=json.loads(await pg.evaluate("window.__legacy('settings')")); pr=json.loads(await pg.evaluate("window.__legacy('progress')"))
        check('name saved, progress untouched, Juni greets her', st.get('name')=='Mia' and pr['current']=='bf_add_a' and 'Mia' in await pg.text_content('#homeJuni'), f"{st.get('name')} | {pr['current']} | {await pg.text_content('#homeJuni')}")
        await pg.evaluate("document.querySelector('#homeSky .toy-moon').click()"); await pg.wait_for_timeout(600)
        check('once named, tapping the moon no longer opens the name box', await pg.locator('#nameAsk.active').count()==0)
        # grown-ups area (redesigned into sections): the name carries in, backup works, the skill picker changes the current skill
        await pass_gate(pg); await pg.wait_for_selector('#parent.active'); await pg.wait_for_timeout(800)
        await pg.screenshot(path='/tmp/nm_check.png')
        check('grown-ups: the saved name shows in the Child’s-name field', (await pg.input_value('#sName')) == 'Mia', await pg.input_value('#sName'))
        # backup: prepare -> save downloads a file -> lastBackup recorded
        await pg.click('#bkMake'); await pg.wait_for_function("document.querySelector('#bkSave').style.display===''", timeout=20000)
        async with pg.expect_download() as dl: await pg.click('#bkSave')
        await dl.value; await pg.wait_for_timeout(500)
        st2 = json.loads(await pg.evaluate("window.__legacy('settings')"))
        check('backup: a backup downloads and is recorded (lastBackup set)', bool(st2.get('lastBackup')), st2.get('lastBackup'))
        # skill picker: changing it updates the current skill
        await pg.select_option('#sNode', 'two_digit'); await pg.wait_for_timeout(500)
        pr2 = json.loads(await pg.evaluate("window.__legacy('progress')"))
        check('skill picker: changing it updates the current skill', pr2['current'] == 'two_digit', pr2['current'])
        print('errors:', errs); await b.close()
asyncio.run(main())
