// First-time setup for a new child on a new device, led by Juni the teacher (the moon). Juni welcomes the child,
// asks their name, introduces Bixi the classmate (the bead), then a grown-up helps pick the starting point.
// Only when it runs in a browser tab, a reminder to add it to the Home Screen.
//
// Juni and Bixi both speak through the two-speaker Classroom system (classroom.js): each beat shows the right
// speaker's bubble (with the who chip + talking mouth) and plays the recorded clip, staying silent if a clip
// is missing. The recorded lines are keyed in audio/lines-manifest.js (window.LINES_MANIFEST).
(function (root) {
  'use strict';
  const $ = s => document.querySelector(s);
  const $$ = s => Array.from(document.querySelectorAll(s));
  const App = () => root.App;
  const CL = () => root.Classroom;
  const sleep = ms => new Promise(r => setTimeout(r, ms));
  // Cut any voice still playing (both systems) so one screen's line never bleeds onto the next (or back onto a previous one).
  const stopV = () => { try { CL() && CL().Voice.stop(); } catch (e) {} try { root.Fun && root.Fun.BixVoice && root.Fun.BixVoice.stop(); } catch (e) {} };
  // Skills the level check walks through, in teaching order (beads and mental abacus are not checked).
  const CHECK = ['add_direct', 'sub_direct', 'sf_add', 'sf_sub', 'bf_add_a', 'bf_add_b', 'bf_sub_a', 'bf_sub_b', 'combined', 'two_digit'];
  const PER = 3;
  let token = 0, state = { name: '', keepName: false };

  /* ---------------- onboarding audio safety net (v4.53) ----------------
     Each intro beat used to advance on `await juniSay(...)` — i.e. on the audio promise itself. If that promise
     hangs (audio never resolves) or rejects (audio fails/off), the whole first-run chain STALLS (observed at the
     "meet Bixi" beat on a real iPad). beat() makes a spoken step advance on "clip finished OR a safety timeout,
     whichever comes first", and it never rejects, so onboarding always reaches the drill whether audio plays,
     fails, is slow, or is turned off.
     The timeout is a TRUE safety net for a hung/failed clip only — a clip that is actually playing must run to
     completion (some intro lines are long: j_intro_help ~7.7s, j_intro_begin ~6.2s). So the per-beat cap is based
     on the clip's own recorded duration + a buffer when that duration is known (Classroom.Voice sprite data), and
     falls back to a ceiling that EXCEEDS the longest intro clip when it isn't. Either way a playing clip resolves
     (via Voice.play's onended) well before the cap; the cap only fires when audio never resolves. */
  const SAY_BUFFER = 1800;   // voice on: added to a clip's known duration so onended always wins over the cap (covers Voice.play's start offset + its own +400ms net + resume slack)
  const SAY_CEILING = 9500;  // voice on, duration unknown (pack not loaded yet / clip hung): exceeds the longest intro clip (~7.7s) so a real clip is never truncated; a truly hung clip caps here
  const SAY_FLOOR = 700;     // voice on: keep the words on screen a readable minimum even if a clip fails/returns instantly
  const SAY_OFF = 900;       // voice off / before the first tap: a short readable pause instead of waiting on audio that won't play
  const voiceOn = () => { const a = App(), s = a && a.settings; return !!(s && s.bixTalks !== false && a.Speaker && a.Speaker.gestured); };
  // The recorded length of a clip in ms (from the loaded Classroom voice sprite), or 0 if not known yet.
  function clipMs(who, key) {
    try { const V = CL() && CL().Voice; if (V && V.find) { const r = V.find(who, key); if (r && r[1] && typeof r[1][1] === 'number') return Math.round(r[1][1] * 1000); } } catch (e) {}
    return 0;
  }
  // Per-beat safety cap: a known clip's duration + buffer, else a ceiling above the longest intro clip.
  function capFor(who, key) { const ms = clipMs(who, key); return ms ? ms + SAY_BUFFER : SAY_CEILING; }
  // Await a spoken beat safely. p is the juniSay/bixiSay promise; opts.cap is the safety timeout.
  function beat(p, opts = {}) {
    const clip = Promise.resolve(p).catch(() => {});                 // a rejected/failed clip must never break the chain
    if (!voiceOn()) return sleep(opts.off || SAY_OFF);               // muted or no sound yet: fixed readable timing, don't await audio
    const floor = opts.floor != null ? opts.floor : SAY_FLOOR, cap = opts.cap || SAY_CEILING;
    // advance when the clip ends (but not before the readable floor), or at the safety cap — whichever comes first.
    return Promise.race([ Promise.all([clip, sleep(floor)]), sleep(cap) ]);
  }
  // Speak a Juni/Bixi line and await it safely, with the safety cap sized to that clip's own length.
  function jBeat(key, opts = {}) { return beat(juniSay(key, opts), { cap: capFor('juni', key) }); }
  function bBeat(key, opts = {}) { return beat(bixiSay(key, opts), { cap: capFor('bixi', key) }); }
  // Await a non-audio step (e.g. Bixi's roll-in move) without ever hanging the chain.
  function settle(p, cap = SAY_CEILING) { return Promise.race([ Promise.resolve(p).catch(() => {}), sleep(cap) ]); }

  /* ---------------- staging ---------------- */
  const setup = () => $('#setup');
  function step(id) { stopV(); $$('#setup .su-step').forEach(s => s.classList.toggle('on', s.id === id)); setup().dataset.step = id; setup().classList.toggle('toy-scene--calm', id === 'suCheck' || id === 'suPick'); }
  function juniFig() { return $('#juniSetup'); }
  function bixiFig() { return $('#bixSetup'); }
  function juniBub() { return $('#juniBubble'); }
  function bixiBub() { return $('#bixiSetupBubble'); }

  // Say a Juni line: hide Bixi's bubble, show Juni's (her name chip + talking mouth on the moon), play the clip.
  // opts.text overrides the on-screen words (e.g. to keep the child's name) while the generic clip still plays.
  // juniSay/bixiSay never reject: a failed audio clip resolves quietly so no call site (awaited or fire-and-forget)
  // can halt onboarding with an uncaught rejection. Hang protection (a clip that never resolves) is added by beat().
  function juniSay(key, opts = {}) {
    bixiBub().classList.remove('on'); juniFig()._last = key;
    if (!CL()) return Promise.resolve();
    return Promise.resolve(CL().say(key, Object.assign({ who: 'juni', figure: juniFig(), bubble: juniBub() }, opts))).catch(() => {});
  }
  function bixiSay(key, opts = {}) {
    juniBub().classList.remove('on'); bixiFig()._last = key;
    if (!CL()) return Promise.resolve();
    return Promise.resolve(CL().say(key, Object.assign({ who: 'bixi', figure: bixiFig(), bubble: bixiBub() }, opts))).catch(() => {});
  }
  function bixiRest(mood) { if (root.Fun && root.Fun.Mascot) root.Fun.Mascot.rest(bixiFig(), mood, { keep: false, bubble: false }); }
  // Show Juni's bubble with ad-hoc UI words and no clip (nothing recorded says exactly this), so the audio never
  // mismatches the text. Juni's name chip still marks it as hers.
  function juniShow(text, ms) { bixiBub().classList.remove('on'); if (CL()) CL().showBubble(juniBub(), text, 'juni', ms || 0); }

  function stage() {
    if (!$('#setupShelf').innerHTML) $('#setupShelf').innerHTML = root.TOY.prop('rainbow', 150) + root.TOY.prop('plant', 170);
    // Juni is the large central lead here (not the small window moon), so the window slot stays empty.
    $('#setupSky').innerHTML = '';
    juniFig().innerHTML = root.TOY.moon('calm', 260, { phase: 1 });
    wireTaps();
  }
  // Tapping Juni or Bixi replays their last line (children who cannot read yet hear it again).
  function wireTaps() {
    const j = juniFig(); if (j && !j._tap) { j._tap = true; j.addEventListener('click', () => { App().unlock(); if (j._last && CL()) CL().Voice.play('juni', j._last, j); }); }
    const b = bixiFig(); if (b && !b._tap) { b._tap = true; b.addEventListener('click', () => { App().unlock(); if (b._last && CL()) CL().Voice.play('bixi', b._last, b); }); }
  }
  function focusName() { setTimeout(() => root.Typing.focus($('#suNameIn')), 60); }
  const onStep = id => setup().dataset.step === id;

  /* ---------------- new-kit welcome screen (first child-facing moment) ----------------
     Replaces the light-DOM suName step when the kit component is present. Juni greets + asks the name on the
     component's own bubble; the matching voice clip still plays (voice-only — the kit character is a still drawing,
     like on the home). On submit we read the name and hand straight to the existing meetAndBixi flow, untouched. */
  function welcomeEl() { return document.getElementById('suWelcome'); }
  function welcomeShown() { const w = welcomeEl(); return !!(w && !w.hidden); }
  function lineText(key) {
    try { const i = CL() && CL().lineInfo && CL().lineInfo(key); if (i && i.text) return i.text;
      const t = CL() && CL().Voice && CL().Voice.text; if (t && t[key]) return t[key]; } catch (e) {}
    return '';
  }
  // One spoken welcome beat: show Juni's words on the component bubble and play the clip (hang-safe via beat()).
  function welcomeBeat(key) {
    const w = welcomeEl(); if (!w) return Promise.resolve();
    const text = lineText(key); if (text) w.say(text);
    const p = CL() ? Promise.resolve(CL().say(key, { who: 'juni', text, bubble: null })).catch(() => {}) : Promise.resolve();
    return beat(p, { cap: capFor('juni', key) });
  }
  async function welcomeIntro(my) {
    // If the greeting screen already said hello + welcome, don't repeat them here — just ask the name.
    if (!state.greetSpoke) {
      await welcomeBeat('j_intro_hello'); if (my !== token || !welcomeShown()) return;
      await welcomeBeat('j_intro_welcome'); if (my !== token || !welcomeShown()) return;
      await sleep(150);
    }
    await welcomeBeat('j_intro_name'); if (my !== token || !welcomeShown()) return;
    welcomeEl().focusInput();
  }
  function showWelcome(my) {
    const w = welcomeEl(); if (!w) return false;
    stopV();
    w.hidden = false; w.value = '';
    if (!w._wired) { w._wired = true; w.addEventListener('ab-action', e => { if (e.detail && e.detail.action === 'submit') welcomeGo(); }); }
    // Run the spoken intro EXACTLY ONCE (two runs race on the voice sequencer and cancel each other → silence).
    const runIntro = () => { if (my !== token || state.introDone || !welcomeShown()) return; state.introDone = true; welcomeIntro(my); };
    const a0 = App();
    if (a0 && a0.Speaker && a0.Speaker.gestured) {
      setTimeout(runIntro, 80);   // audio already unlocked (returning child): speak the intro now
    } else {
      // iOS blocks audio before the first tap. Show the first line's text right away so the screen isn't empty,
      // then speak the whole intro once on the first finger-lift/click (which also unlocks audio).
      setTimeout(() => { if (my === token && welcomeShown()) { const t = lineText('j_intro_hello'); if (t) w.say(t); } }, 80);
      const onFirst = () => {
        document.removeEventListener('pointerup', onFirst, true);
        document.removeEventListener('click', onFirst, true);
        try { App().unlock(); } catch (e) {}
        setTimeout(runIntro, 50);
      };
      document.addEventListener('pointerup', onFirst, true);
      document.addEventListener('click', onFirst, true);
    }
    return true;
  }
  function welcomeGo() {
    const w = welcomeEl(); if (!w) return;
    const n = w.value;
    if (!n) { w.say('Type your name first!'); w.shake(); w.focusInput(); return; }
    stopV();   // cut the welcome greeting before the meet screen starts talking
    state.name = n; App().Sfx.ok();
    w.hidden = true;
    startMeet(token, n);
  }

  /* ---------------- meet Bixi (kit dialogue) ----------------
     A short cutscene after the name: Juni greets, introduces Bixi, he says hi and asks for help. Both characters are
     on the kit meet screen; only the speaker's bubble shows. Then it hands to the (still-old) quick win. */
  function meetKitEl() { return document.getElementById('suMeetKit'); }
  function startMeet(my, n) { return meetKitEl() ? meetAndBixiKit(my, n) : meetAndBixi(my, n); }
  // One spoken beat on the kit meet screen: caption on the component, voice via Classroom (voice-only; hang-safe).
  // One spoken beat on any kit screen that has say()/bixiSay(): caption on the component, voice via Classroom
  // (voice-only; hang-safe via beat()).
  function kitBeat(el, who, key, text) {
    const t = text || lineText(key);
    if (el) { if (who === 'bixi') el.bixiSay(t); else el.say(t); }
    const p = CL() ? Promise.resolve(CL().say(key, { who, text: t, bubble: null })).catch(() => {}) : Promise.resolve();
    return beat(p, { cap: capFor(who, key) });
  }
  function meetBeat(who, key, text) { return kitBeat(meetKitEl(), who, key, text); }
  async function meetAndBixiKit(my, n) {
    const m = meetKitEl(); if (!m) return meetAndBixi(my, n);
    if (welcomeEl()) welcomeEl().hidden = true;
    m.hidden = false;
    if (m.juni) m.juni.pose = 'wave';
    await meetBeat('juni', 'j_intro_meet', `Lovely to meet you, ${n}!`); if (my !== token) return;
    await sleep(150);
    if (m.juni) m.juni.pose = 'point';
    await meetBeat('juni', 'j_intro_bixi1'); if (my !== token) return;
    if (m.bixi) m.bixi.pose = 'cheer';
    await sleep(120); if (my !== token) return;
    await meetBeat('bixi', 'b_intro_hi'); if (my !== token) return;
    await meetBeat('juni', 'j_intro_bixi2'); if (my !== token) return;
    await meetBeat('juni', 'j_intro_help'); if (my !== token) return;
    await meetBeat('bixi', 'b_intro_help'); if (my !== token) return;
    await sleep(200); if (my !== token) return;
    m.hidden = true;
    startQuickWin(my);
  }

  /* ---------------- greeting (the true first screen) ----------------
     Shown before the grown-up gate: a warm hello that asks for nothing. "Let's go" opens the gate; tapping Juni
     replays her hello. The gate (and everything that collects info or decides) follows. */
  function greetingEl() { return document.getElementById('suGreeting'); }
  function showGreeting(my) {
    const g = greetingEl(); if (!g) return false;
    stopV();
    g.hidden = false;
    g.say("Hi! I'm Juni. Welcome to abacus class!");
    if (!g._wired) {
      g._wired = true;
      g.addEventListener('ab-action', e => {
        const a = e.detail && e.detail.action;
        App().unlock();
        if (a === 'start') { stopV(); g.hidden = true; toGate(token); }
        else if (a === 'hear' && CL()) CL().say(['j_intro_hello', 'j_intro_welcome'], { who: 'juni', bubble: null });
      });
    }
    // Juni speaks her greeting here (the first screen). iOS blocks audio before the first tap, so if audio isn't
    // unlocked yet, speak on the first finger-lift/click (which unlocks it). Fires once per greeting view.
    state.greetSpoke = false;
    const speak = () => { if (my !== token || state.greetSpoke || !greetingEl() || greetingEl().hidden) return; state.greetSpoke = true;
      if (CL()) Promise.resolve(CL().say(['j_intro_hello', 'j_intro_welcome'], { who: 'juni', bubble: null })).catch(() => {}); };
    const a0 = App();
    if (a0 && a0.Speaker && a0.Speaker.gestured) {
      setTimeout(speak, 80);
    } else {
      const onFirst = () => {
        document.removeEventListener('pointerup', onFirst, true);
        document.removeEventListener('click', onFirst, true);
        try { App().unlock(); } catch (e) {}
        setTimeout(speak, 50);
      };
      document.addEventListener('pointerup', onFirst, true);
      document.addEventListener('click', onFirst, true);
    }
    return true;
  }
  // The grown-up gate, then the first setup step. (Was inline in open(); now reached after the greeting.)
  function toGate(my) {
    App().openGate(() => {
      if (my !== token) return;
      App().unlock();
      if (showWelcome(my)) return;   // new-kit welcome screen asks the name (first setup step, behind the gate)
      // Fallback (component absent): the original light-DOM welcome step.
      step('suName');
      juniSay('j_intro_hello');
      const begin = () => { if (my !== token || state.introDone) return; state.introDone = true; intro(my); };
      setTimeout(begin, 80);
    });
  }

  /* ---------------- open ---------------- */
  function open(from) {
    const my = ++token; App().show('setup');
    qwTeardown();   // never carry a quick-win soroban across a re-open (new child / re-run setup)
    stage();
    if (greetingEl()) greetingEl().hidden = true;   // never leave an overlay up across a re-open / re-entry
    if (welcomeEl()) welcomeEl().hidden = true;
    if (meetKitEl()) meetKitEl().hidden = true;
    if (qwKitEl()) qwKitEl().hidden = true;
    if (chooseEl()) chooseEl().hidden = true;
    if (doneEl()) doneEl().hidden = true;
    if (checkKitEl()) checkKitEl().hidden = true;
    juniBub().classList.remove('on'); bixiBub().classList.remove('on');
    setup().classList.remove('cl-bixi-here', 'cl-bixi-side');
    // Re-entry from the Grown-ups page (re-run level check / grown-up chooses): keep the name, skip the whole intro.
    if (from === 'level' || from === 'check') {
      state.name = App().settings.name || ''; state.keepName = true;
      setup().classList.add('cl-bixi-here', 'cl-bixi-side'); bixiRest('happy');
      if (from === 'check') check(); else toLevel();
      return;
    }
    state = { name: '', keepName: false, introDone: false };
    $('#suNameIn').value = '';
    // Flow: a warm greeting (Juni + Bixi) comes first, then the grown-up gate, then setup (name, abacus, level).
    // The greeting asks for nothing; collecting the name and the grown-up decisions stay behind the gate.
    if (showGreeting(my)) return;   // the greeting's "Let's go" opens the gate
    toGate(my);                     // fallback (no greeting component): straight to the gate
  }
  // Juni's spoken welcome, then she asks the name. Audio begins on the first tap (the clips play in order).
  async function intro(my) {
    if (!onStep('suName')) return;   // the first tap landed on a control that already moved us on
    await jBeat('j_intro_hello'); if (my !== token || !onStep('suName')) return;
    await jBeat('j_intro_welcome'); if (my !== token || !onStep('suName')) return;
    await sleep(150);
    await jBeat('j_intro_name'); if (my !== token || !onStep('suName')) return;
    focusName();
  }

  function nameGo() {
    const n = $('#suNameIn').value.trim().replace(/\s+/g, ' ').slice(0, 20);
    if (!n) { juniShow('Type your name first!', 2600); root.Typing.focus($('#suNameIn')); return; }
    $('#suNameIn').blur();
    state.name = n; App().Sfx.ok();
    meetAndBixi(token, n);
  }
  // Juni greets the named child, then introduces Bixi, who rolls in. Then on to the grown-up setup.
  async function meetAndBixi(my, n) {
    step('suMeet');
    await jBeat('j_intro_meet', { text: `Lovely to meet you, ${n}!` }); if (my !== token) return;
    await sleep(150);
    await jBeat('j_intro_bixi1'); if (my !== token) return;
    // Bixi rolls in from the side (classroom roll move; silent under reduced motion, he just appears).
    setup().classList.add('cl-bixi-here'); bixiRest('happy');
    await sleep(120);
    if (CL()) await settle(CL().move(bixiFig(), 'rollback')); if (my !== token) return;
    await bBeat('b_intro_hi'); if (my !== token) return;
    await jBeat('j_intro_bixi2'); if (my !== token) return;
    await jBeat('j_intro_help'); if (my !== token) return;
    await bBeat('b_intro_help'); if (my !== token) return;
    // Bixi settles to the side as the smaller sidekick; Juni stays the lead.
    setup().classList.add('cl-bixi-side');
    await sleep(200); if (my !== token) return;
    quickWin(my);
  }

  /* ---------- quick win: the child's first guaranteed soroban success (v4.54) ----------
     Right after meeting Bixi, BEFORE the grown-up "do you have an abacus?" question, the child does one guaranteed
     thing: slide the single earth bead up to make 1 on the on-screen soroban (the same AbacusInput practice/placement
     use — the only input the app can verify, so it runs for EVERYONE regardless of the later abacus answer). Teach-Bixi
     framing, big snapping targets, no timer, no score, never fails. Audio-robust: the opening hint and the gentle
     re-nudge both go through the v4.53 beat() pattern, so they work with voice on, off, slow, or a hung/failed clip. */
  const QW_IDLE = 6000;            // if the child pauses this long, gently re-nudge + re-voice the hint
  let qwAb = null, qwIdle = null, qwDone = false;
  function qwClearIdle() { if (qwIdle) { clearTimeout(qwIdle); qwIdle = null; } }
  function qwTeardown() { qwClearIdle(); if (qwAb) { try { qwAb.destroy(); } catch (e) {} qwAb = null; } }
  function qwTarget() { return qwAb && qwAb.el.querySelector('.abx-bead[data-kind="e"][data-k="0"]'); }
  // Inject the highlight (a ring + an up-arrow) INTO the target bead's SVG group once, so it rides with the bead's
  // own translate(x,y) (we never animate the bead group's transform — that would clobber its position).
  function qwEnsureHl(b) {
    if (!b || b.querySelector('.qw-hl')) return;
    const NS = 'http://www.w3.org/2000/svg';
    const g = document.createElementNS(NS, 'g'); g.setAttribute('class', 'qw-hl'); g.setAttribute('aria-hidden', 'true');
    const ring = document.createElementNS(NS, 'ellipse');
    ring.setAttribute('class', 'qw-ring'); ring.setAttribute('cx', '0'); ring.setAttribute('cy', '0'); ring.setAttribute('rx', '33'); ring.setAttribute('ry', '20');
    const arr = document.createElementNS(NS, 'path'); arr.setAttribute('class', 'qw-arrow'); arr.setAttribute('d', 'M-11,-30 L0,-45 L11,-30');
    g.appendChild(ring); g.appendChild(arr); b.appendChild(g);
  }
  // (Re)start the pulsing highlight on the exact bead to move: the one earth bead that makes 1 (rod 0, k=0, slide up).
  function qwNudge() { const b = qwTarget(); if (!b) return; qwEnsureHl(b); b.classList.remove('qw-nudge'); void b.getBoundingClientRect(); b.classList.add('qw-nudge'); }
  function qwArmIdle(my) {
    qwClearIdle();
    qwIdle = setTimeout(async () => {
      if (my !== token || qwDone || !onStep('suWin')) return;
      qwNudge();
      await jBeat('j_qw_nudge', { text: 'Give it a try — slide one bead up to make 1.' });
      if (my !== token || qwDone || !onStep('suWin')) return;
      qwArmIdle(my);   // keep gently reminding until they make 1
    }, QW_IDLE);
  }
  async function quickWin(my) {
    qwDone = false; qwTeardown();
    step('suWin');
    const host = $('#suWinHost'); if (host) host.innerHTML = '';
    // A single big rod, readout on so the child sees the "1" appear. Large tap slots + snapping beads come from AbacusInput.
    qwAb = root.AbacusInput.create(host, { rods: 1, showReadout: true, scale: 2,
      onBead() { App().Sfx.tap(); qwClearIdle(); },
      onChange(v) { if (qwDone) return; if (v === 1) qwWin(my); else qwArmIdle(my); } });  // v!==1 (0 or overshoot): never fail, just re-arm the gentle reminder
    qwNudge();   // highlight the target from the start
    // Juni frames it (voiced + the words on her bubble), audio-robust.
    await jBeat('j_qw_make1', { text: `Can you show Bixi how to make 1? Slide one bead up.` });
    if (my !== token || !onStep('suWin') || qwDone) return;
    qwNudge(); qwArmIdle(my);
  }
  async function qwWin(my) {
    if (qwDone || my !== token) return;
    qwDone = true; qwClearIdle();
    const b = qwTarget(); if (b) b.classList.remove('qw-nudge');
    if (qwAb && qwAb.feedback) qwAb.feedback('right');
    // Warm, MODERATE celebration: Juni's specific process line, Bixi cheers alongside (one hop), a small confetti burst.
    App().Sfx.star(); if (root.Fun && root.Fun.confetti) root.Fun.confetti(44);
    await jBeat('j_qw_win', { text: `You did it — you made 1!` }); if (my !== token) return;
    if (root.Fun && root.Fun.Mascot) root.Fun.Mascot.react(bixiFig(), 'cheer', 2000);
    await bBeat('b_qw_cheer', { text: `Yay! You made one bead!` }); if (my !== token) return;
    await sleep(250); if (my !== token) return;
    qwTeardown();
    toAbacus();   // on to the existing grown-up setup (abacus question, then placement) — unchanged
  }

  /* ---------- quick win (kit): the live soroban is slotted into ab-activity-screen ---------- */
  function qwKitEl() { return document.getElementById('suWinKit'); }
  function qwActive() { const s = qwKitEl(); return !!(s && !s.hidden); }
  function startQuickWin(my) {
    if (qwKitEl()) return quickWinKit(my);
    setup().classList.add('cl-bixi-here', 'cl-bixi-side'); bixiRest('happy');   // old scene: ensure Bixi is present
    return quickWin(my);
  }
  function qwArmIdleKit(my) {
    qwClearIdle();
    qwIdle = setTimeout(async () => {
      if (my !== token || qwDone || !qwActive()) return;
      qwNudge();
      await kitBeat(qwKitEl(), 'juni', 'j_qw_nudge', 'Give it a try — slide one bead up to make 1.');
      if (my !== token || qwDone || !qwActive()) return;
      qwArmIdleKit(my);
    }, QW_IDLE);
  }
  async function quickWinKit(my) {
    const s = qwKitEl(); if (!s) return quickWin(my);
    qwDone = false; qwTeardown();
    s.hidden = false; s.bixiSay('');
    const host = document.getElementById('suWinHostKit'); if (host) host.innerHTML = '';
    qwAb = root.AbacusInput.create(host, { rods: 1, showReadout: true, scale: 1.5,
      onBead() { App().Sfx.tap(); qwClearIdle(); },
      onChange(v) { if (qwDone) return; if (v === 1) qwWinKit(my); else qwArmIdleKit(my); } });
    qwNudge();
    await kitBeat(s, 'juni', 'j_qw_make1', 'Can you show Bixi how to make 1? Slide one bead up.');
    if (my !== token || !qwActive() || qwDone) return;
    qwNudge(); qwArmIdleKit(my);
  }
  async function qwWinKit(my) {
    if (qwDone || my !== token) return;
    qwDone = true; qwClearIdle();
    const b = qwTarget(); if (b) b.classList.remove('qw-nudge');
    if (qwAb && qwAb.feedback) qwAb.feedback('right');
    const s = qwKitEl();
    App().Sfx.star(); if (root.Fun && root.Fun.confetti) root.Fun.confetti(44);
    if (s && s.bixi) s.bixi.pose = 'cheer';
    await kitBeat(s, 'juni', 'j_qw_win', 'You did it — you made 1!'); if (my !== token) return;
    await kitBeat(s, 'bixi', 'b_qw_cheer', 'Yay! You made one bead!'); if (my !== token) return;
    await sleep(250); if (my !== token) return;
    qwTeardown(); if (s) s.hidden = true;
    toAbacusKit(my);
  }
  /* ---------- choice screens (kit): abacus? / starting point / pick a skill ---------- */
  function chooseEl() { return document.getElementById('suChooseKit'); }
  function doneEl() { return document.getElementById('suDoneKit'); }
  let _chooseHandler = null;
  function setChooseHandler(fn) {
    _chooseHandler = fn;
    const c = chooseEl();
    if (c && !c._wired) { c._wired = true; c.addEventListener('ab-choose', e => { if (_chooseHandler) _chooseHandler(e.detail.id); }); }
  }
  // Play one or two Juni lines voice-only (the caption is already on the choose screen).
  function chooseVoice(keys) { if (!CL()) return; (function next(i) { if (i >= keys.length) return; Promise.resolve(CL().say(keys[i], { who: 'juni', bubble: null })).then(() => next(i + 1)).catch(() => {}); })(0); }

  function toAbacusKit(my) {
    const c = chooseEl(); if (!c) return toAbacus();
    if (qwKitEl()) qwKitEl().hidden = true;
    c.back = false;
    c.configure({ heading: `${state.name}’s abacus`, layout: 'cards', options: [
      { id: 'yes', label: 'Yes', sub: 'We have one at home' },
      { id: 'no', label: 'No', sub: 'We’ll use the on-screen one' },
      { id: 'unsure', label: 'Not sure', sub: '' } ] });
    c.say('Does a grown-up have an abacus at home?');
    chooseVoice(['j_intro_grownup', 'j_onboard_abacus']);
    setChooseHandler(id => { App().unlock(); App().settings.hasAbacus = id === 'yes' ? true : id === 'no' ? false : null; App().saveSettings(); App().Sfx.tap(); toLevelKit(); });
    c.hidden = false;
  }
  function toLevelKit() {
    const c = chooseEl(); if (!c) return toLevel();
    c.back = false;
    c.configure({ heading: '', layout: 'cards', options: [
      { id: 'new', label: 'I’m new to the abacus', sub: 'Start from the very beginning' },
      { id: 'check', label: 'Find my level', sub: 'A few quick problems' },
      { id: 'pick', label: 'A grown-up will choose', sub: 'Pick the skill your class is on' } ] });
    c.say('Where should we start?');
    chooseVoice(['j_intro_pick']);
    setChooseHandler(id => { App().unlock();
      if (id === 'new') return finishKit('beads', 'new', 'Welcome to the abacus!', []);
      if (id === 'check') { c.hidden = true; return check(); }   // level check still old for now
      return toPickKit();
    });
    c.hidden = false;
  }
  function toPickKit() {
    const c = chooseEl(); if (!c) return toPick();
    const opts = App().nodes().map(n => ({ id: n.id, label: n.title, sub: example(n) }));
    c.back = true;
    c.configure({ heading: '', layout: 'list', options: opts });
    c.say('Grown-up, please pick the skill they’re working on.');
    setChooseHandler(id => { if (id === '__back') return toLevelKit();
      const n = App().nodes().find(x => x.id === id); finishKit(id, 'parent', `We’ll start with ${n ? n.title : 'this one'}.`); });
    c.hidden = false;
  }
  async function finishKit(current, how, headline, masteredIds) {
    const d = doneEl(); if (!d) return finish(current, how, headline, masteredIds);
    const my = ++token;
    App().applySetup({ name: state.name, current, how, mastered: masteredIds });
    if (chooseEl()) chooseEl().hidden = true;
    d.configure({ headline, subtitle: `${state.name}, your first stop is ${App().nodeTitle(current)}. Tap Start each day for a short practice.`, showInstall: inBrowserTab() });
    if (!d._wired) { d._wired = true; d.addEventListener('ab-action', e => { if (e.detail.action === 'start') { stopV(); App().goHome(); } }); }
    d.hidden = false;
    root.Fun.confetti(70); App().Sfx.star();
    if (CL()) Promise.resolve(CL().say('j_intro_begin', { who: 'juni', bubble: null }))
      .then(() => { if (my === token && CL()) CL().say('b_intro_go', { who: 'bixi', bubble: null }); }).catch(() => {});
  }

  /* ---------- is there a real abacus at home? (decides the default answer tool in practice) ---------- */
  async function toAbacus() {
    const my = token;
    $('#suAbacusH').textContent = `${state.name}’s abacus`;
    step('suAbacus');
    await jBeat('j_intro_grownup'); if (my !== token || !onStep('suAbacus')) return;
    await sleep(120);
    juniSay('j_onboard_abacus');
  }
  function abacusAnswer(v) {
    App().settings.hasAbacus = v === 'yes' ? true : v === 'no' ? false : null; App().saveSettings();
    App().Sfx.tap(); toLevel();
  }
  function toLevel() { step('suLevel'); juniSay('j_intro_pick'); }   // Juni speaks on the level step (was silent juniShow)

  /* ---------- grown-up picks the skill ---------- */
  function toPick() {
    const box = $('#suPickList'); box.innerHTML = '';
    const T = root.TOY, fam = n => n.kind === 'flash' ? 'teal' : n.family === 10 ? 'red' : n.family === 5 ? 'mustard' : 'indigo';
    App().nodes().forEach((n, i) => {
      const b = document.createElement('button'); b.type = 'button'; b.className = 'su-skill to-skill'; b.dataset.id = n.id;
      b.innerHTML = `<span class="to-skill-bead c-${fam(n)}">${T.bead(fam(n), 72)}<i>${i + 1}</i></span><span class="to-skill-t"><b>${n.title}</b><small>${example(n)}</small></span>`;
      b.onclick = () => finish(n.id, 'parent', `We'll start with ${n.title}.`);
      box.appendChild(b);
    });
    step('suPick'); juniShow('Grown-up, please pick the skill they’re working on.');   // text only: Juni just voiced this on the level step
  }
  function example(n) {
    if (n.kind === 'numbers') return 'Showing numbers on the abacus';
    if (n.kind === 'flash') return 'Numbers flash; answer in your head';
    if (!n.demos || !n.demos.length) return '';
    const D = n.demos, sign = d => `${d < 0 ? '−' : '+'} ${Math.abs(d)}`;
    // Multiplication nodes keep their demos as [a, b] pairs: a × b.
    if (n.drill && n.drill.op === 'mul') return D.slice(0, 2).map(([a, b]) => `${a} × ${b}`).join(',  ');
    // Row nodes chain their demos (each start is the last total): show them as one row, "9 + 7 − 8 + 6 …".
    const chained = D.length >= 3 && D.every(([t, d], i) => i === 0 || t === D[i - 1][0] + D[i - 1][1]);
    if (chained) return `${D[0][0]} ${D.map(([, d]) => sign(d)).join(' ')}${(n.drill && n.drill.operands > D.length + 1) ? ' …' : ''}`;
    return D.slice(0, 2).map(([t, d]) => `${t} ${sign(d)}`).join(',  ');
  }

  /* ---------- level check ---------- */
  function checkKitEl() { return document.getElementById('suCheckKit'); }
  // Problem terms as HTML (shared): "7 − 3 + 2".
  function termsHtml(p) { return p.terms.map((t, i) => `<span class="term to-term${t < 0 ? ' neg' : ''}">${i === 0 ? '' : `<i>${t < 0 ? '−' : '+'}</i>`}<b>${Math.abs(t)}</b></span>`).join(''); }
  // Old light-DOM level-check UI.
  function oldCheckUI(onScreen) {
    $('#suCheck').classList.toggle('to-check--beads', onScreen);
    step('suCheck');
    const pad = onScreen ? makeBeadsPad($('#suPad'), $('#suAns')) : makePad($('#suPad'), $('#suAns'));
    return {
      voiceIntro() { juniSay(onScreen ? 'j_start_look' : 'j_intro_abacususe'); },
      onStop(cb) { $('#suStop').onclick = cb; },
      setSkill(t) { $('#suLevelName').textContent = t; },
      setDots(li) { $('#suDots').innerHTML = CHECK.map((id, k) => `<i class="${k < li ? 'ok' : k === li ? 'cur' : ''}">${root.TOY.bead(k < li ? 'teal' : 'mustard', k === li ? 46 : 34, { dim: k > li })}</i>`).join(''); },
      setProblem(p) { $('#suProb').innerHTML = termsHtml(p); },
      clearFb() { $('#suFb').textContent = ''; $('#suFb').className = 'to-fb'; },
      ok() { $('#suFb').innerHTML = root.TOY.bead('teal', 58); $('#suFb').className = 'to-fb ok to-pop'; },
      no() { $('#suFb').textContent = 'Next one!'; $('#suFb').className = 'to-fb'; },
      hint(t) { juniShow(t); }, praise(t) { juniShow(t, 1500); },
      ask() { return pad.ask(); }, cancel() { pad.cancel(); },
    };
  }
  // New-kit level-check UI (ab-check-screen + slotted pad/soroban).
  function kitCheckUI(onScreen) {
    const kit = checkKitEl(); kit.hidden = false;
    const host = document.getElementById('suPadKit'); if (host) host.innerHTML = '';
    const pad = onScreen ? makeBeadsPad(host, kit.ansEl, kit.goBtn) : makePad(host, kit.ansEl, kit.goBtn);
    if (!kit._stopWired) { kit._stopWired = true; kit.addEventListener('ab-action', e => { if (e.detail.action === 'stop' && kit._onStop) kit._onStop(); }); }
    return {
      voiceIntro() { if (CL()) Promise.resolve(CL().say(onScreen ? 'j_start_look' : 'j_intro_abacususe', { who: 'juni', bubble: null })).catch(() => {}); },
      onStop(cb) { kit._onStop = cb; },
      setSkill(t) { kit.setSkill(t); kit.setNote(''); },
      setDots(li) { kit.setProgress(li, CHECK.length); },
      setProblem(p) { kit.setProblem(termsHtml(p)); },
      clearFb() { kit.feedback(''); },
      ok() { kit.feedback('ok'); },
      no() { kit.feedback('no'); },
      hint(t) { kit.setNote(t); }, praise(t) { kit.setNote(t, 1500); },
      ask() { return pad.ask(); }, cancel() { pad.cancel(); },
    };
  }
  // The level check: one problem loop; the level decision is identical whichever UI is in use.
  async function check() {
    const my = ++token; const E = root.SorobanEngine, C = root.Curriculum;
    // No abacus at home → the child works each problem on the on-screen soroban; with a physical abacus they type.
    const onScreen = App().settings.hasAbacus === false;
    const kit = checkKitEl();
    const fin = kit ? finishKit : finish;
    const ui = kit ? kitCheckUI(onScreen) : oldCheckUI(onScreen);
    ui.voiceIntro();
    // "Stop here": the check ends now and practice starts at this level (it does not wait for the next answer).
    let stopAt = false, hinted = false; const mastered = [];
    ui.onStop(() => { if (my !== token) return; App().Sfx.tap(); stopAt = true; ui.cancel(); });
    for (let li = 0; li < CHECK.length; li++) {
      const n = C.BY_ID[CHECK[li]];
      ui.setSkill(n.title); ui.setDots(li);
      const cfg = Object.assign({}, n.drill, { operands: 3 });
      let probs; try { probs = E.generateSet2(cfg, PER); } catch (e) { probs = []; }
      let right = 0;
      for (let k = 0; k < probs.length; k++) {
        if (my !== token) return;
        if (stopAt) break;
        const p = probs[k];
        ui.setProblem(p); ui.clearFb();
        const a = await ui.ask(); if (my !== token) return;
        if (stopAt) break;
        if (a === p.answer) { right++; ui.ok(); App().Sfx.ok(); }
        else { ui.no(); App().Sfx.tap();
          if (!hinted) { hinted = true; ui.hint('Too tricky? Tap “Stop here” and we’ll start with this one.'); } }
        await sleep(600);
      }
      if (my !== token) return;
      if (stopAt || right < PER) {
        if (kit) kit.hidden = true;
        if (li === 0) return fin('beads', 'check', "Let's start with the beads!", []);
        return fin(CHECK[li], 'check', `You're ready for ${n.title}!`, ['beads', ...mastered]);
      }
      mastered.push(CHECK[li]);
      if (li < CHECK.length - 1) { ui.praise(['Wow!', 'You know this!', 'Super!', 'Next level!'][li % 4]); }
    }
    if (kit) kit.hidden = true;
    fin('anzan', 'check', 'Amazing! You are ready for mental abacus!', ['beads', ...mastered]);
  }
  // The kit's one keypad (TOY.keypad, calculator order: 7-8-9 / 4-5-6 / 1-2-3, then delete and a wide 0). The round teal Check button sits beside the mat.
  function makePad(el, ansEl, go) {
    go = go || $('#suGo');
    let val = '', waiting = null; const set = v => { val = v; ansEl.textContent = v || ' '; go.disabled = !v; };
    el.innerHTML = '';
    root.TOY.keypad(el, { label: 'Number keys',
      onKey(d) { if (!waiting) return; App().Sfx.tap(); if (val.length < 4) set(val + d); },
      onBackspace() { if (!waiting) return; App().Sfx.tap(); set(val.slice(0, -1)); } });
    go.onclick = () => { if (!waiting || val === '') return; App().Sfx.tap(); const w = waiting; waiting = null; go.disabled = true; w(parseInt(val, 10)); };
    return { ask() { set(''); return new Promise(r => { waiting = r; }); },
      cancel() { if (!waiting) return; const w = waiting; waiting = null; go.disabled = true; w(null); } };
  }
  // The on-screen soroban for a child with no abacus at home: they build each sum on the beads and the answer is
  // read straight off them; the round Check button submits. Same component the real practice uses (AbacusInput).
  function makeBeadsPad(el, ansEl, go) {
    go = go || $('#suGo');
    el.innerHTML = '';
    const host = document.createElement('div'); host.className = 'to-beadhost'; el.appendChild(host);
    let waiting = null;
    const ab = root.AbacusInput.create(host, { rods: 3, showReadout: false, scale: 1,
      onBead() { App().Sfx.tap(); },
      onChange(v) { ansEl.textContent = v; } });
    go.onclick = () => { if (!waiting) return; App().Sfx.tap(); const w = waiting; waiting = null; go.disabled = true; w(ab.value()); };
    return { ask() { ab.clear({ animate: false }); ansEl.textContent = '0'; go.disabled = false; return new Promise(r => { waiting = r; }); },
      cancel() { if (!waiting) return; const w = waiting; waiting = null; go.disabled = true; w(null); } };
  }

  /* ---------- finish ---------- */
  // Home Screen advice only makes sense in a plain browser tab: not when opened from the Home Screen icon, and never inside the App Store app.
  function inBrowserTab() {
    const nav = window.navigator || {}, mm = q => !!(window.matchMedia && window.matchMedia(q).matches);
    if (nav.standalone === true || mm('(display-mode: standalone)') || mm('(display-mode: fullscreen)') || mm('(display-mode: minimal-ui)')) return false;
    if (window.Capacitor || window.cordova || window.__TAURI__ || window.ReactNativeWebView) return false;
    if (window.webkit && window.webkit.messageHandlers && window.webkit.messageHandlers.bix) return false;
    return true;
  }
  async function finish(current, how, headline, masteredIds) {
    const my = ++token;
    App().applySetup({ name: state.name, current, how, mastered: masteredIds });
    $('#suDoneH').textContent = headline;
    $('#suDoneP').textContent = `${state.name}, your first stop is ${App().nodeTitle(current)}. Tap Start each day for a short practice.`;
    $('#suInstall').style.display = inBrowserTab() ? '' : 'none';
    step('suDone'); root.Fun.confetti(70); App().Sfx.star();
    // Juni calls it done, Bixi cheers; then the child taps Start to go in.
    await jBeat('j_intro_begin'); if (my !== token) return;
    bixiSay('b_intro_go');
  }

  function bind() {
    $('#suNameGo').onclick = nameGo;
    $('#suNameIn').addEventListener('keydown', e => { if (e.key === 'Enter') nameGo(); });
    $$('#suLevel [data-lv]').forEach(b => b.onclick = () => {
      App().unlock(); const lv = b.dataset.lv;
      if (lv === 'new') finish('beads', 'new', 'Welcome to the abacus!', []);
      else if (lv === 'check') check();
      else toPick();
    });
    $('#suPickBack').onclick = toLevel;
    $$('#suAbacus [data-abacus]').forEach(b => b.onclick = () => { App().unlock(); abacusAnswer(b.dataset.abacus); });
    // Kit drawings for the choices (no emoji).
    const T = root.TOY, WALNUT = '#7A4A24';
    const art = { yes: T.icon('practice', 84, WALNUT), no: `<span class="to-cross">${T.icon('practice', 84, '#C4A988', { accent: '#E2CDAE' })}${T.icon('close', 50, '#2B3674')}</span>`, unsure: `<span class="to-q">?</span>`,
      new: T.bead('red', 96, { tall: true }), check: T.icon('practice', 84, WALNUT), pick: T.icon('lock', 76, WALNUT) };
    $$('#setup .su-art').forEach(el => { el.innerHTML = art[el.dataset.art] || ''; });
    $$('#setup .su-ic-next').forEach(el => { el.innerHTML = T.icon('play', 34, '#fff'); });
    $('#suPickBack').innerHTML = T.icon('back', 30, 'currentColor');
    $('#suShareIc').innerHTML = `<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="#2B3674" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 15V3.5M7.5 7.5 12 3l4.5 4.5M6 11v8.5h12V11"/></svg>`;
    $('#suGoIc').innerHTML = T.icon('check', 64, '#fff', { stroke: 3.4 });
    $('#suStart').onclick = () => { stopV(); App().goHome(); };
  }
  root.Setup = { open, bind, inBrowserTab };
})(typeof globalThis !== 'undefined' ? globalThis : this);
