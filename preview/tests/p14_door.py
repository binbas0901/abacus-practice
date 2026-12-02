import asyncio, json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _helpers import pass_gate, exit_lesson, lesson_back_size, open_game, exit_game, game_back_size
from playwright.async_api import async_playwright
# Stream C: Practice door (Look / Listen / Flash, My path, Learn it with Bix), lessons, games, grown-ups gate, parent report.
res=[]
def check(label, ok, extra=''): res.append(bool(ok)); print(('PASS ' if ok else 'FAIL ')+label+(('  '+str(extra)) if extra else ''))
HERE=os.path.dirname(os.path.abspath(__file__)); URL='http://localhost:%s/index.html' % os.environ.get('PORT','8765')
SEED=open(os.path.join(HERE,'seed_report.js')).read()
# navigator.share stand-in: records what would be shared
SHARE="(()=>{ window.__shared=[]; navigator.share=(d)=>{ window.__shared.push(d); return Promise.resolve(); }; })()"
async def gate(pg):
    await pass_gate(pg); await pg.wait_for_selector('#parent.active'); await pg.wait_for_timeout(300)
async def door(pg):
    await pg.evaluate("App.show('door')"); await pg.wait_for_selector('#door.active'); await pg.wait_for_timeout(250)
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--no-sandbox'])
        ctx=await b.new_context(viewport={'width':1180,'height':820}); errs=[]; dialogs=[]
        pg=await ctx.new_page(); pg.on('pageerror', lambda e: errs.append(str(e)))
        pg.on('dialog', lambda d: (dialogs.append(d.message), asyncio.ensure_future(d.dismiss())))
        await pg.add_init_script(SEED); await pg.add_init_script(SHARE)
        await pg.goto(URL); await pg.wait_for_timeout(900)

        # ---- the door draws itself when shown ----
        await door(pg)
        blocks=await pg.eval_on_selector_all('#door .door-block','els=>els.map(e=>e.textContent.trim())')
        check('door: Look, Listen, Flash blocks', blocks==['7+8−4Look','Listen','9Flash'] or [x[-6:].strip() for x in blocks]==['Look','Listen','Flash'], blocks)
        check('door: Juni asks how to practise', 'How would you like to practise' in (await pg.text_content('#doorJuni') or ''))
        nodes=await pg.eval_on_selector_all('#doorPath .dp-node','els=>els.map(e=>[e.className.split(" ")[1], e.querySelector(".dp-name").textContent])')
        total=await pg.evaluate("Curriculum.NODES.length")
        check('path rod shows every skill as a bead: 5 learned, the current one, the rest still locked', len(nodes)==total and [n[0] for n in nodes]==['done']*5+['cur']+['locked']*(total-6), nodes)
        check('current skill is Big friends +9…+6 and has the star bead', nodes[5][1].startswith('Big friends') and await pg.locator('#doorPath .dp-node.cur .dp-bead svg').count()>=2)
        flags=await pg.eval_on_selector_all('#doorPath .dp-flag','els=>els.map(e=>e.getAttribute("aria-label"))')
        check('a small flag starts each level', flags==['Level %d'%i for i in range(1,7)], flags)
        vis=await pg.evaluate("(()=>{const p=document.querySelector('#doorPath'), pr=p.getBoundingClientRect(), r=document.querySelector('#doorPath .dp-node.cur .dp-bead').getBoundingClientRect(), l=document.querySelector('#doorLearn').getBoundingClientRect(); return {cur:r.left>=pr.left && r.right<=pr.right, learn:l.left>=0 && l.right<=innerWidth && l.bottom<=innerHeight, scrolls:p.scrollWidth>p.clientWidth+200, page:document.documentElement.scrollWidth<=innerWidth}})()")
        check('the path slides sideways and opens on the current skill (bead and Learn button fully on screen)', vis['cur'] and vis['learn'] and vis['scrolls'] and vis['page'], vis)
        check('Learn it with Bix button under the current skill', await pg.locator('#doorPath .dp-node.cur #doorLearn').count()==1)
        lh=await pg.eval_on_selector('#doorLearn','e=>e.getBoundingClientRect().height')
        check('Learn it with Bix is a child-size target (>= 60px)', lh>=60, lh)
        sp=await pg.evaluate("(()=>{const b=document.querySelector('#bixDoor .bubble'), drawn=p=>{const c=getComputedStyle(b,p); return c.display!=='none' && !['none','normal'].includes(c.content) && c.maskImage!=='none'}; return {say:b.querySelectorAll('.ws-say').length, after:drawn('::after'), before:drawn('::before')}})()")
        check('door bubble: one speaker mark (no CSS pseudo-element icon)', sp['say']<=1 and not sp['after'] and not sp['before'], sp)
        await pg.click('#doorPath .dp-node.locked .dp-bead >> nth=0'); await pg.wait_for_timeout(200)
        check('tapping a locked bead: Juni explains it is locked', 'Not yet' in await pg.text_content('#doorJuni'))
        await pg.click('#doorPath .dp-node.done .dp-bead >> nth=0'); await pg.wait_for_timeout(200)
        check('tapping a learned bead: Juni praises', 'already learned' in await pg.text_content('#doorJuni'))
        # each block starts its drill mode for the current skill
        for sel, m in (('#doorLook','visual'),('#doorListen','listen'),('#doorFlash','flash')):
            await door(pg); await pg.click(sel); await pg.wait_for_selector('#drill.active', timeout=5000)
            d=await pg.evaluate("window.__drill ? window.__drill() : null")
            check(f'{sel} starts the {m} drill', d and d.get('mode')==m, d and d.get('mode'))
            await pg.click('#exitDrill'); await pg.wait_for_timeout(300)
        # Learn it with Bix -> lesson for the current skill -> back to the door
        await door(pg); await pg.click('#doorLearn'); await pg.wait_for_selector('#lesson.active')
        check('Learn it with Bix opens the lesson for the current skill', (await pg.text_content('#lessonTitle')).startswith('Big friends') and await pg.text_content('#capKind')=='New skill')
        check('lesson: the practice soroban (AbacusInput), rods sized to the lesson', await pg.locator('#lessonAbacus .abx .abx-rod').count()==3 and await pg.locator('#lessonAbacus .sb-rod').count()==0)
        check('lesson intro: beads are read-only while Bix talks', await pg.locator('#lessonAbacus.ab-ro').count()==1)
        check('lesson progress is a row of beads, not a bar', await pg.locator('#lessonSteps .ls-dot').count()>=4 and await pg.locator('#lesson .progressbar').count()==0)
        lines=[]; kinds=[]
        for _ in range(6):
            lines.append(await pg.evaluate("(()=>{const t=document.querySelector('#capText'); return Math.round(t.getBoundingClientRect().height/parseFloat(getComputedStyle(t).lineHeight))})()")); kinds.append(await pg.text_content('#capKind'))
            await pg.click('#lessonNext'); await pg.wait_for_timeout(300)
            if (await pg.text_content('#capKind')).startswith('Watch'): break
        check('lesson intro: the explanation is split into pages of at most 3 lines', len(kinds)>=1 and all(k=='New skill' for k in kinds) and max(lines)<=3 and min(lines)>=1, [kinds, lines])
        check('lesson: Next after the intro pages shows a demonstration', (await pg.text_content('#capKind')).startswith('Watch 1 of'), await pg.text_content('#capKind'))
        check('lesson: the back button is a child-size target (kit back >= 48px)', await lesson_back_size(pg) >= 48, await lesson_back_size(pg))
        nd=await pg.evaluate("window.App && Curriculum.BY_ID.bf_add_a.demos.length")
        for _ in range(nd-1): await pg.click('#lessonNext'); await pg.wait_for_timeout(150)
        dots=await pg.eval_on_selector_all('#lessonSteps .ls-dot','els=>els.map(e=>e.className.replace("ls-dot","").trim())')
        check(f'lesson: on "Watch {nd} of {nd}" the first {nd} step beads are filled (done + current)', (await pg.text_content('#capKind'))==f'Watch {nd} of {nd}' and dots[:nd]==['ok']*(nd-1)+['cur'] and all(d=='' for d in dots[nd:]), dots)
        fr=await pg.eval_on_selector_all('#capFriends span','els=>els.map(e=>Math.round(e.getBoundingClientRect().top))')
        check('lesson: friend chips sit on one line', len(fr)==5 and len(set(fr))==1, fr)
        pl=await pg.get_attribute('#lessonPair .toy-pair svg','aria-label') if await pg.locator('#lessonPair .toy-pair svg').count() else ''
        check('lesson: the two friends of the rule stand by the soroban, holding hands (TOY.pair)', bool(re.fullmatch(r'\d and \d make 10', pl or '')), pl)
        await pg.click('#lessonNext'); await pg.wait_for_timeout(300)
        check('lesson: on "Your turn" the beads can be moved', (await pg.text_content('#capKind')).startswith('Your turn') and await pg.locator('#lessonAbacus.ab-ro').count()==0)
        await exit_lesson(pg); await pg.wait_for_timeout(300)
        check('leaving a lesson started at the door returns to the door', await pg.locator('#door.active').count()==1)

        # ---- games hub and each game ----
        await pg.evaluate("App.goPlay()"); await pg.wait_for_selector('#play.active')
        cards=await pg.eval_on_selector_all('.gcard','els=>els.map(e=>e.dataset.game+":"+e.className)')
        check('play hub: three toy boxes (Toy Table kit)', len(cards)==3 and all('toy-box' in c for c in cards) and await pg.locator('.gcard .gc-lid').count()==3, cards)
        cols=await pg.eval_on_selector_all('.gcard','els=>els.map(e=>e.dataset.game+":"+["red","indigo","mustard","teal"].find(c=>e.classList.contains(c)))')
        check('each game has its own kit colour: Friend Pop red, Bead Detective indigo, Bead Builder mustard', cols==['pop:red','reader:indigo','build:mustard'], cols)
        hub=await pg.text_content('#playCards')
        check('hub cards show no times', not re.search(r'\d\s*s\b|second', hub), hub)
        sp=await pg.evaluate("(()=>{const inline=document.querySelector('#bixPlay .bubble'); const c=document.querySelector('#bixPlayCard'); return {inline:!!inline, card:!!c, tail:c?c.classList.contains('toy-say'):null}})()")
        check('Play: Bixi speaks through his tailless reserved card, not a floating bubble', sp['inline']==False and sp['card']==True and sp['tail']==False, sp)
        check('no countdown bar on the game screen', await pg.locator('#game .gbar, #gameBar').count()==0)
        for g, name in (('pop','Friend Pop'),('reader','Bead Detective'),('build','Bead Builder')):
            await pg.evaluate("(g)=>{ window.Games.open(g); }", g); await pg.wait_for_selector('#game.active'); await pg.wait_for_timeout(400)   # don't await Games.open's promise (resolves only when the game ends)
            check(f'{name} opens', name in await pg.text_content('#gameTitle') and await pg.locator('#gameStage > *').count()>0)
            await pg.wait_for_timeout(2200)
            bub=await pg.evaluate("(()=>{const b=document.querySelector('#gameJuni'), t=b.querySelector('.ctext'), r=b.getBoundingClientRect(); return {who:b.dataset.who, on:b.classList.contains('on'), w:r.width, text:(t||b).textContent.trim()}})()")
            heads=await pg.evaluate("[...document.querySelectorAll('#gameStage h1,#gameStage h2,#gameStage .rd-msg,#gameStage .bd-k,#gameStage .pop-hint,#gameTitle')].map(e=>e.textContent.trim())")
            bixup=await pg.locator('#bixGame .bix').count()
            check(f'{name}: Juni leads the instruction (her own bubble, not a heading) while Bixi stays mounted to react', bub['who']=='juni' and bub['on'] and bub['text'] and bub['text'] not in heads and bixup>=1, [bub, heads, bixup])
            bk=await game_back_size(pg)
            check(f'{name}: back button is a child-size target (kit back >= 48px)', bk>=48, bk)
            if g=='pop':
                ins=[]; ovl=[]
                for _ in range(12):
                    r=await pg.evaluate("(()=>{const f=document.querySelector('#popField'), fr=f.getBoundingClientRect(), cs=getComputedStyle(f), bl=parseFloat(cs.borderLeftWidth), bt=parseFloat(cs.borderTopWidth); const inner={l:fr.left+bl,t:fr.top+bt,r:fr.right-bl,b:fr.bottom-bt}; const bs=[...f.querySelectorAll('.bub:not(.popped):not(.out)')].map(b=>b.getBoundingClientRect()); const out=bs.filter(b=>b.left<inner.l-1||b.top<inner.t-1||b.right>inner.r+1||b.bottom>inner.b+1).length; let ov=0; for(let i=0;i<bs.length;i++) for(let j=i+1;j<bs.length;j++){ const a=bs[i], c=bs[j], dx=(a.left+a.width/2)-(c.left+c.width/2), dy=(a.top+a.height/2)-(c.top+c.height/2); if (Math.hypot(dx,dy) < a.width-2) ov++; } return [bs.length,out,ov]})()")
                    ins.append(r[1]); ovl.append(r[2]); await pg.wait_for_timeout(350)
                check('Friend Pop: every bubble stays fully inside the frame', sum(ins)==0, ins)
                check('Friend Pop: bubbles never overlap', sum(ovl)==0, ovl)
                w0=await pg.evaluate("document.querySelector('#gameScore').innerHTML"); await pg.wait_for_timeout(1500)
                check('Friend Pop: nothing runs down while she plays (round = 12 friends to find)', await pg.locator('#gameScore .gdot').count()==12 and w0==await pg.evaluate("document.querySelector('#gameScore').innerHTML"))
            if g=='reader':
                await pg.wait_for_selector('#rdCover.on', timeout=8000)
                keys=await pg.eval_on_selector_all('#rdPad .toy-keypad button','els=>els.map(e=>e.dataset.k)')
                check('Bead Detective uses the kit keypad (TOY.keypad): 7-8-9/4-5-6/1-2-3, delete, wide 0; no local copy', keys==['7','8','9','4','5','6','1','2','3','del','0'] and await pg.locator('#rdPad .g-keys, #rdPad .toy-keypad [data-k=go]').count()==0, keys)
                check('games.js has no keypad of its own', '.keypad(el' in open(os.path.join(HERE,'..','games.js')).read() and 'g-keys' not in open(os.path.join(HERE,'..','games.js')).read())
                check('Bead Detective: round teal Check beside the mat (outside the grid), off until a number is typed', await pg.locator('#rdPad .toy-keypad-wrap > .toy-start.g-check[data-k=go]:disabled').count()==1)
                await pg.click('#rdPad [data-k="5"]')
                check('Bead Detective: Check turns on after typing', await pg.locator('#rdPad .g-check:disabled').count()==0)
                bg=await pg.eval_on_selector('#rdCover','e=>getComputedStyle(e).backgroundImage')
                check('Bead Detective cover: plain wood, no striped strip', 'repeating' not in bg, bg[:60])
                check('Bead Detective: the practice soroban, read-only', await pg.locator('#rdAb.ab-ro .abx').count()==1)
                ghost=await pg.evaluate("(async()=>{const c=document.querySelector('#rdCover'), sp=c.querySelector('span'); c.classList.remove('on'); await new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r))); const o1=+getComputedStyle(sp).opacity; c.classList.add('on'); await new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r))); const o2=+getComputedStyle(sp).opacity, bg=+getComputedStyle(c).opacity; return [o1,o2,bg]})()")
                check('Bead Detective cover: no ghost eye or "?" over the beads while it opens or closes', ghost[0]==0 and ghost[1]<0.05, ghost)
            if g=='build':
                tb=await pg.eval_on_selector_all('#bdSay, #bdClear','els=>els.map(e=>Math.round(e.getBoundingClientRect().height))')
                check('Bead Builder: Again and Clear are child-size targets (>= 60px)', len(tb)==2 and min(tb)>=60, tb)
                check('Bead Builder: the practice soroban, beads big enough to tap (>= 56px slots)', await pg.locator('#bdAb .abx').count()==1 and await pg.evaluate("(()=>{const r=document.querySelector('#bdAb .abx-hit').getBoundingClientRect(); return r.height>=56})()"))
            await exit_game(pg); await pg.wait_for_selector('#play.active')
        # no timers anywhere in the games code (no countdown, best times or seconds)
        src=open(os.path.join(HERE,'..','games.js')).read()
        check('games.js has no countdown / best-time code', not re.search(r'gameSeconds|setBar|Date\.now\(\)\s*-\s*t0|best times?|seconds\b|\bsec\b', src))
        await pg.evaluate("App.gamePops=2"); await pg.evaluate("()=>{ window.Games.open('pop'); }"); await pg.wait_for_selector('#game.active')
        for _ in range(150):
            if await pg.locator('.gresult, #stickerReveal.active').count(): break
            ans=await pg.evaluate("(()=>{const q=document.querySelector('.pq-a'), f=document.querySelector('.pq-f'); return q? (+f.textContent - +q.textContent) : null})()")
            if ans is not None and await pg.locator(f'.bub[data-v="{ans}"]:not(.popped)').count():
                try: await pg.locator(f'.bub[data-v="{ans}"]:not(.popped)').first.dispatch_event('pointerdown')
                except Exception: pass
            await pg.wait_for_timeout(80)
        # games no longer award a collectible sticker; the result card appears directly
        await pg.wait_for_selector('.gresult', timeout=10000)
        txt=await pg.text_content('.gresult')
        # The scrim must cover the play BOARD (the field with the bubbles) so nothing of the game shows through behind
        # the result card. It needn't cover the empty stage padding above the board (no content there).
        sc=await pg.evaluate("(()=>{const s=document.querySelector('#game .gscrim'), r=s&&s.getBoundingClientRect(), f=document.querySelector('#popField'), fr=f&&f.getBoundingClientRect(), st=document.querySelector('#gameStage').getBoundingClientRect(), bg=s&&getComputedStyle(s).backgroundColor; return s? {covers: fr? (r.left<=st.left+1 && r.right>=st.right-1 && r.top<=fr.top+1 && r.bottom>=fr.bottom-1) : (r.left<=st.left && r.top<=st.top && r.right>=st.right && r.bottom>=st.bottom), bg, card: !!s.querySelector('.gresult')} : null})()")
        alpha=float(re.findall(r'[\d.]+', sc['bg'])[-1]) if sc and sc['bg'].count(',')==3 or (sc and '/' in sc['bg']) else 1.0
        check('result card sits on a scrim that covers the board (nothing shows through)', sc and sc['covers'] and sc['card'] and alpha>=0.9, [sc, alpha])
        check('Friend Pop ends after its friends are found, counted not timed', '2 friends found' in txt and not re.search(r'second|\d\s*s\b', txt), txt)
        for _ in range(4):
            if not await pg.locator('#stickerReveal.active').count(): break
            await pg.click('#rvPack', force=True); await pg.wait_for_timeout(400); await pg.click('#rvOk'); await pg.wait_for_timeout(300)
        await pg.evaluate("App.gamePops=null"); await pg.click('.gresult [data-a=done]'); await pg.wait_for_selector('#play.active')
        check('Play hub identity is mustard (ink heading on a wooden plaque, mustard lacquer icon)', await pg.evaluate("(()=>{const h=getComputedStyle(document.querySelector('#play h1.toy-plaque')).color, i=document.querySelector('#playIc'); return [h, i.classList.contains('toy-lac--mustard'), i.querySelectorAll('svg').length]})()")==['rgb(43, 54, 116)', True, 1])
        check('Play hub: the scrim is gone', await pg.locator('#game .gscrim').count()==0)
        # "New!" only for games never played: an older save with best.pop (a timed best round) counts as played
        await pg.evaluate("(()=>{ const b=Fun.data.best; delete b.popTotal; b.pop=9; Games.renderHub(); })()")
        pc=await pg.text_content('.gcard[data-game=pop] .gc-best')
        check('Friend Pop played in an older version (best.pop): no "New!" badge', 'New' not in pc and '9 friends' in pc, pc)
        await pg.evaluate("(()=>{ const b=Fun.data.best; delete b.popTotal; delete b.pop; Games.renderHub(); })()")
        check('a game never played shows "New!"', 'New' in await pg.text_content('.gcard[data-game=pop] .gc-best'))
        await pg.evaluate("()=>{const e=document.getElementById('exitPlay'); if(e) e.click();}"); await pg.wait_for_timeout(300)   # off-screen at this viewport -> JS click

        # ---- gate (shadow-DOM ab-gate-screen #gateKit): non-readers hear/see "get a grown-up"; hold-then-answer barrier ----
        await door(pg); await pg.evaluate("()=>{const e=document.getElementById('doorAll'); if(e) e.click();}"); await pg.wait_for_selector('#gate.active'); await pg.wait_for_timeout(300)
        g0=await pg.evaluate("""()=>{const sr=document.getElementById('gateKit').shadowRoot; const jb=sr.querySelector('.teacher ab-bubble');
          const hold=sr.querySelector('.hold'); const hr=hold?hold.getBoundingClientRect():null; const ask=sr.querySelector('.ask-step');
          return {juni:(jb&&(jb._text||jb.textContent))||'', pic:!!sr.querySelector('ab-bixi'), holdH:hr?hr.height:0, askHidden:ask?ask.hasAttribute('hidden'):null, answer:window.__gateAnswer};}""")
        check('gate: Juni says go get a grown-up, with a picture', 'grown-up' in g0['juni'] and g0['pic'], g0['juni'][:30])
        check('gate opens on the hold step: no question or answer box yet, no answer set', g0['askHidden'] and g0['answer'] is None, g0)
        check('gate hold button is a big target (>= 60px)', g0['holdH']>=60, g0['holdH'])
        # a quick tap does not open the question
        hc=await pg.evaluate("()=>{const r=document.getElementById('gateKit').shadowRoot.querySelector('.hold').getBoundingClientRect(); return [r.x+r.width/2, r.y+r.height/2];}")
        await pg.mouse.click(hc[0], hc[1]); await pg.wait_for_timeout(200)
        q=await pg.evaluate("()=>{const sr=document.getElementById('gateKit').shadowRoot; return {askHidden:sr.querySelector('.ask-step').hasAttribute('hidden'), msg:(sr.querySelector('.msg').textContent||'')};}")
        check('gate: a quick tap does not open the question', q['askHidden'] and 'hold' in q['msg'].lower(), q)
        # holding fills the bar; letting go early starts again (still locked, bar empty)
        await pg.mouse.move(hc[0], hc[1]); await pg.mouse.down(); await pg.wait_for_timeout(1000)
        fillmid=await pg.evaluate("()=>{const f=document.getElementById('gateKit').shadowRoot.querySelector('.fill'); return new DOMMatrixReadOnly(getComputedStyle(f).transform).a;}")
        check('gate: the bar fills while she holds', 0.1<fillmid<0.95, fillmid)
        await pg.mouse.up(); await pg.wait_for_timeout(200)
        early=await pg.evaluate("()=>{const sr=document.getElementById('gateKit').shadowRoot; const f=sr.querySelector('.fill'); return {askHidden:sr.querySelector('.ask-step').hasAttribute('hidden'), fill:new DOMMatrixReadOnly(getComputedStyle(f).transform).a};}")
        check('gate: letting go early starts again (bar empty, still locked)', early['askHidden'] and early['fill']<0.05, early)
        # the full hold reveals the question (sanctioned hold hook)
        await pg.evaluate("window.__gateHold()"); await pg.wait_for_timeout(200)
        gq=await pg.evaluate("""()=>{const sr=document.getElementById('gateKit').shadowRoot; const gw=sr.querySelector('.q .gw'); const digs=[...sr.querySelectorAll('.q .gnum i')].map(e=>e.textContent);
          const ar=sr.querySelector('.ans').getBoundingClientRect(); return {askHidden:sr.querySelector('.ask-step').hasAttribute('hidden'), ansShown:ar.height>0, gw:gw?gw.textContent:'', digs, answer:window.__gateAnswer};}""")
        check('gate: after the full hold the question + answer box appear', (not gq['askHidden']) and gq['ansShown'], gq)
        ords=re.findall(r'first|second|third|fourth|fifth', gq['gw']); want=''.join(gq['digs'][['first','second','third','fourth','fifth'].index(o)] for o in ords)
        check('gate question: pick 3 of 5 digits by ordinal words, in a given order (beyond the curriculum)', len(gq['digs'])==5 and len(ords)==3 and len(set(ords))==3 and str(gq['answer'])==want, [gq['gw'], gq['digs'], gq['answer']])
        check('gate question is not a sum or a number in words', not re.search(r'[+×−]|hundred|plus|times', gq['gw']), gq['gw'])
        check('gate: one back button', await pg.evaluate("()=>document.getElementById('gateKit').shadowRoot.querySelectorAll('[data-a=back]').length")==1)
        # wrong answer stays locked with a new number and a kind message
        await pg.evaluate("()=>{document.getElementById('gateKit').shadowRoot.querySelector('.ans').value='1';}")
        await pg.evaluate("()=>document.getElementById('gateKit').dispatchEvent(new CustomEvent('ab-action',{detail:{action:'submit'}}))"); await pg.wait_for_timeout(200)
        wrong=await pg.evaluate("""()=>{const sr=document.getElementById('gateKit').shadowRoot; return {active:!!document.querySelector('#gate.active'), ansVal:sr.querySelector('.ans').value, msg:(sr.querySelector('.msg').textContent||''), ansShown:sr.querySelector('.ans').getBoundingClientRect().height>0};}""")
        check('gate: wrong answer stays locked with a new number and a kind message', wrong['active'] and wrong['ansVal']=='' and 'new number' in wrong['msg'] and wrong['ansShown'], wrong)
        # Back returns to where it was opened (door)
        await pg.evaluate("()=>document.getElementById('gateKit').dispatchEvent(new CustomEvent('ab-action',{detail:{action:'back'}}))"); await pg.wait_for_timeout(200)
        check('gate: Back returns to where it was opened (door)', await pg.locator('#door.active').count()==1)
        # reopening starts on the hold step again
        await pg.evaluate("()=>{const e=document.getElementById('doorAll'); if(e) e.click();}"); await pg.wait_for_selector('#gate.active'); await pg.wait_for_timeout(200)
        check('gate: opening it again starts with the hold step', await pg.evaluate("()=>{const sr=document.getElementById('gateKit').shadowRoot; return sr.querySelector('.ask-step').hasAttribute('hidden') && sr.querySelector('.hold').getBoundingClientRect().height>0;}"))
        # Open does nothing before the hold
        await pg.evaluate("()=>document.getElementById('gateKit').dispatchEvent(new CustomEvent('ab-action',{detail:{action:'submit'}}))"); await pg.wait_for_timeout(100)
        check('gate: Open does nothing before the hold', await pg.locator('#gate.active').count()==1)
        # pass it (sanctioned hooks) -> grown-ups at the skills list
        await pg.evaluate("window.__gateHold()"); await pg.wait_for_timeout(100)
        await pg.evaluate("a=>{document.getElementById('gateKit').shadowRoot.querySelector('.ans').value=String(a);}", await pg.evaluate("window.__gateAnswer"))
        await pg.evaluate("()=>document.getElementById('gateKit').dispatchEvent(new CustomEvent('ab-action',{detail:{action:'submit'}}))")
        await pg.wait_for_selector('#parent.active'); await pg.wait_for_timeout(500)
        inview=await pg.evaluate("(()=>{const r=document.querySelector('#guSkills').getBoundingClientRect(); return r.top>=-5 && r.top<innerHeight/2})()")
        check('See all skills: opens grown-ups at the skills list', inview)

        # ---- parent report from seeded history ----
        await pg.evaluate("document.querySelector('#parent').scrollTop=0")
        rep=await pg.evaluate("window.__report")
        check("report title: Mia's week", await pg.text_content('#repTitle')=='Mia’s week')
        check('days practised beads: 5 teal of 7', await pg.locator('#repDays .rep-beads .toy-bead').count()==7 and rep['daysPracticed']==5 and await pg.locator('#repDays .rd-day.on').count()==5)
        check('days + minutes line', (await pg.text_content('#repDaysN'))=='5 of 7 days · 47 min', await pg.text_content('#repDaysN'))
        check('mastered this week: Small friends taking away', 'Small friends: taking away' in await pg.text_content('#repMastered'), await pg.text_content('#repMastered'))
        check('working on now: 72% with the 80% mark', '72% right' in await pg.text_content('#repNeed') and await pg.eval_on_selector('#repWorking .rep-bar b','e=>e.style.left')=='80%')
        mm=await pg.eval_on_selector_all('#repMissed .mm-row','els=>els.map(e=>e.textContent)')
        check('missed most: +7 big friend first, 5 times', len(mm)>=1 and mm[0].startswith('+7') and '5 times' in mm[0], mm)
        check('treat waiting card links to the tickets', 'Extra bedtime story' in await pg.text_content('#repAlerts'))
        # share
        await pg.click('#repShare'); await pg.wait_for_timeout(200)
        shared=await pg.evaluate("window.__shared"); expect=await pg.evaluate("ParentBrain.shareText(window.__report,{childName:'Mia'})")
        check('Share report sends ParentBrain.shareText', len(shared)==1 and shared[0]['text']==expect and expect.startswith("Mia's abacus week: practised 5 of 7 days, about 47 min."), shared)
        # fallback: no navigator.share -> copy
        await ctx.grant_permissions(['clipboard-read','clipboard-write'], origin=URL.rsplit('/',1)[0])
        await pg.evaluate("delete navigator.share; navigator.share=undefined"); await pg.click('#repShare'); await pg.wait_for_timeout(300)
        clip=await pg.evaluate("navigator.clipboard.readText()")
        check('without share: report copied + message', clip==expect and 'copied' in await pg.text_content('#repToast'), await pg.text_content('#repToast'))
        # tonight's tip: same all day, never yesterday's again
        tip1=await pg.get_attribute('#repTipTitle','data-tip'); mem=await pg.evaluate("Store.get('parentTips')"); cid=await pg.evaluate("Store.activeId()")
        check('tip shown and remembered for this child', tip1 and mem[cid]['id']==tip1, mem)
        await pg.evaluate("()=>{const e=document.getElementById('parentDone'); if(e) e.click();}"); await gate(pg)
        check('same tip again later the same day', await pg.get_attribute('#repTipTitle','data-tip')==tip1)
        fresh=await pg.evaluate("ParentBrain.tonightsTip({history:Store.get('history'),days:Store.get('days'),progress:Store.get('progress'),settings:App.settings}).id")
        await pg.evaluate(f"(()=>{{ const m=Store.get('parentTips',{{}}); m[Store.activeId()]={{day:'2000-01-01', id:{json.dumps(fresh)}, prev:null}}; Store.set('parentTips', m); }})()")
        await pg.evaluate("()=>{const e=document.getElementById('parentDone'); if(e) e.click();}"); await gate(pg)
        tip2=await pg.get_attribute('#repTipTitle','data-tip')
        check("next day: yesterday's tip is not repeated", tip2 and tip2!=fresh, [fresh, tip2])
        # certificates (stream B) read defensively
        await pg.evaluate("(()=>{ const d=new Date(), k=d.getFullYear()+'-'+String(d.getMonth()+1).padStart(2,'0')+'-'+String(d.getDate()).padStart(2,'0'); Store.set('certificates',[{nodeId:'sf_sub',title:'Small friends: taking away',date:k,accuracy:0.92}]); })()")
        await pg.evaluate("()=>{const e=document.getElementById('parentDone'); if(e) e.click();}"); await gate(pg)
        check('certificate shows under mastered', 'Certificate earned · 92% right' in await pg.text_content('#repMastered'), await pg.text_content('#repMastered'))
        await pg.evaluate("Store.set('certificates', {bogus:true})"); await pg.evaluate("()=>{const e=document.getElementById('parentDone'); if(e) e.click();}"); await gate(pg)
        check('odd certificate data does not break the report', await pg.locator('#repDaysN').count()==1)
        # settings panels keep their controls
        ids=['sNode','sName','nodeTable','kidsList','kidAdd','tpBeads','tpList','sCount','sSfx','sBixTalks','sBixVoice','sVoice','recPanel','sessions','bkMake']
        missing=[i for i in ids if not await pg.locator('#parent #'+i).count()]
        check('settings sit in grouped panels with every control', not missing and await pg.locator('#parent .gu-panel').count()>=8, missing)
        # grown-ups: no web/debug leftovers, no emoji UI, 44px targets, Workshop dialogs
        # (v2.x redesign: the old setup checklist #setupList and the hidden diagnostics log #diagLog/#diagState were removed)
        check("backup copy does not mention Safari's website data", 'Safari' not in await pg.text_content('#guBackup'))
        check('sound check: plain Test sound shown, no web-engine strings', await pg.is_visible('#soundTest') and 'Mozilla' not in await pg.evaluate("document.querySelector('#guSound').innerText"))
        emo=await pg.evaluate(r"(()=>{const t=[...document.querySelectorAll('#parent .gu-panel')].map(p=>p.innerText+' '+[...p.querySelectorAll('option')].map(o=>o.textContent).join(' ')).join(' '); return (t.match(/[\u{1F300}-\u{1FAFF}\u{2B50}\u{2B55}\u{1F7E1}]/gu)||[]).join('')})()")
        tk=await pg.evaluate("[...document.querySelectorAll('#tpTickets .ticket')].map(e=>e.textContent).join('')")
        check('no emoji as grown-up UI icons (treat pictures aside)', all(ch in tk for ch in emo) and await pg.locator('#tpList .tp-bead .toy-bead').count()>=1, emo)
        small=await pg.evaluate("[...document.querySelectorAll('#parent [data-toggle], #parent [data-del], #parent [data-kidrm], #parent [data-give]')].map(b=>Math.round(b.getBoundingClientRect().height)).filter(h=>h>0 && h<44)")
        check('grown-up un-learn / Remove / Given buttons are >= 44px', not small, small)
        tiny=await pg.evaluate("[...document.querySelectorAll('#parent button, #parent select, #parent input:not([type=file]):not([type=range]), #parent .gu-nav a')].filter(e=>e.offsetParent && !e.closest('[hidden]')).map(e=>{const r=e.getBoundingClientRect(); return [e.id||e.className||e.tagName, Math.round(r.width), Math.round(r.height)]}).filter(x=>x[2]<44 || x[1]<44)")
        check('grown-ups: every button, toggle, field and the child switcher / + are >= 44px', not tiny, tiny)
        ver=await pg.text_content('#guVer')
        check('grown-ups show the version (small)', re.search(r'v\d+\.\d+', ver) and await pg.eval_on_selector('#guVer','e=>parseFloat(getComputedStyle(e).fontSize)')<=15, ver)
        await pg.evaluate("()=>{const b=document.querySelector('#tpList [data-del]'); if(b) b.click();}"); await pg.wait_for_selector('.toy-dialog')   # off-screen at this viewport -> JS click
        check('removing a treat asks in a Toy Table dialog (not confirm())', await pg.locator('.toy-dialog [data-r]').count()==2 and not dialogs)
        n0=await pg.locator('#tpList tr').count(); await pg.click('.toy-dialog [data-r="0"]'); await pg.wait_for_timeout(200)
        check('Keep closes the dialog and keeps the treat', await pg.locator('.toy-dialog').count()==0 and await pg.locator('#tpList tr').count()==n0)
        await pg.click('#tpDefaults'); await pg.wait_for_selector('.toy-dialog'); await pg.keyboard.press('Escape'); await pg.wait_for_timeout(150)
        check('Escape cancels a dialog', await pg.locator('.toy-dialog').count()==0)
        # children switcher: switch reloads into that child and comes back to the report
        await pg.evaluate("(()=>{ const id=Store.addChild(); window.__arjun=id; })()")
        arjun=await pg.evaluate("window.__arjun")
        await pg.evaluate(f"localStorage.setItem('abacus.c.{arjun}.prefs', JSON.stringify({{name:'Arjun'}})); localStorage.setItem('abacus.c.{arjun}.progress', JSON.stringify({{current:'add_direct',nodes:{{}}}})); localStorage.setItem('abacus.children', JSON.stringify(Store.children().map(c=>c.id==='{arjun}'?Object.assign(c,{{name:'Arjun'}}):c)))")
        await pg.evaluate("()=>{const e=document.getElementById('parentDone'); if(e) e.click();}"); await pg.reload(); await pg.wait_for_timeout(900)
        if await pg.locator('#who.active').count():
            await pg.evaluate("()=>{const c=[...document.querySelectorAll('#whoList .who-card')].find(x=>x.textContent.includes('Mia')); if(c) c.click();}"); await pg.wait_for_timeout(1200)
        await gate(pg)
        kids=await pg.eval_on_selector_all('#repKids [data-rk]','els=>els.map(e=>e.textContent+":"+e.getAttribute("aria-pressed"))')
        check('children switcher lists both, Mia selected', kids==['Mia:true','Arjun:false'], kids)
        await pg.evaluate("()=>{const b=[...document.querySelectorAll('#repKids [data-rk]')].find(x=>x.textContent.includes('Arjun')); if(b) b.click();}"); await pg.wait_for_selector('#parent.active', timeout=8000); await pg.wait_for_timeout(500)
        check("switching reloads into Arjun's report", await pg.text_content('#repTitle')=='Arjun’s week' and await pg.evaluate("Store.activeId()")==arjun, await pg.text_content('#repTitle'))
        check('Arjun has no practice yet: calm empty report', (await pg.text_content('#repDaysN')).startswith('0 of 7') and 'Nothing new yet' in await pg.text_content('#repMastered'))
        # ---- Levels 4-6: multiplication lessons, skills grouped by level, "34 × 6" in missed most ----
        ctx2=await b.new_context(viewport={'width':1180,'height':820}); pg=await ctx2.new_page(); pg.on('pageerror', lambda e: errs.append(str(e)))
        await pg.add_init_script(SEED.replace("const pr={current:'bf_add_a'","const pr={current:'mul_2x1'"))
        await pg.add_init_script("""(()=>{ const h=JSON.parse(localStorage.getItem('abacus.history')||'[]'); if(h.length&&!h[0].mul){ const m={terms:[34,6],answer:204,given:'184',op:'mul'}; h[0].missed.push(m,m,m,m,m,m); h[0].mul=1; localStorage.setItem('abacus.history',JSON.stringify(h)); } })()""")
        await pg.goto(URL); await pg.wait_for_timeout(900)
        if await pg.evaluate("Curriculum.NODES.length")>12:
            await door(pg)
            check('door path for a Level 6 skill shows its neighbours', (await pg.text_content('#doorPath .dp-node.cur .dp-name')).startswith('Times'), await pg.text_content('#doorPath .dp-node.cur .dp-name'))
            await pg.click('#doorLearn'); await pg.wait_for_selector('#lesson.active')
            steps=[]; lines=[]
            for _ in range(10):
                if (await pg.text_content('#capKind')).startswith('Watch'): break
                lines.append(await pg.evaluate("(()=>{const t=document.querySelector('#capText'); return Math.round(t.getBoundingClientRect().height/parseFloat(getComputedStyle(t).lineHeight))})()"))
                if await pg.locator('#capText ol.method').count(): steps.append(await pg.get_attribute('#capText ol.method','start'))
                await pg.click('#lessonNext'); await pg.wait_for_timeout(300)
            check('multiplication lesson shows the 3-step method, one step per page, each at most 3 lines', sorted(set(steps))==['1','2','3'] and max(lines)<=3, [steps, lines])
            check('multiplication demo reads as a times problem, starting from 0', '×' in await pg.text_content('#capProb') and await pg.get_attribute('#lessonAbacus .abx','aria-label')=='Abacus showing 0', await pg.text_content('#capProb'))
            await exit_lesson(pg); await pg.wait_for_selector('#door.active')
            await pg.evaluate("()=>{const e=document.getElementById('doorAll'); if(e) e.click();}"); await pg.wait_for_selector('#gate.active'); await pg.evaluate('window.__gateHold()'); await pg.wait_for_timeout(100)
            await pg.evaluate("a=>{document.getElementById('gateKit').shadowRoot.querySelector('.ans').value=String(a);}", await pg.evaluate("window.__gateAnswer"))
            await pg.evaluate("()=>document.getElementById('gateKit').dispatchEvent(new CustomEvent('ab-action',{detail:{action:'submit'}}))"); await pg.wait_for_selector('#parent.active'); await pg.wait_for_timeout(400)
            lv=await pg.eval_on_selector_all('#nodeTable tr.lvl-row','els=>els.map(e=>e.textContent)')
            check('See all skills groups the skills by level', lv==['Level %d'%i for i in range(1,7)], lv)
            check('skills table fits the iPad width', await pg.evaluate("(()=>{const w=document.querySelector('#nodeTable').closest('.gu-tablewrap'); return w.scrollWidth<=w.clientWidth+1})()"))
            mm=await pg.eval_on_selector_all('#repMissed .mm-row','els=>els.map(e=>e.textContent)')
            check('missed multiplication is labelled 34 × 6', any(x.startswith('34 × 6') and '6 times' in x for x in mm), mm)
        await ctx2.close()
        check('no page errors and no browser confirm()/alert()', not errs and not dialogs, [errs, dialogs])
        await b.close()
    print(f"\n{sum(res)}/{len(res)} passed")
asyncio.run(main())
