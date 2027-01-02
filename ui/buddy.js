/* Funke: a small buddy above the input field. Runs only in the browser, no AI calls.
   On/off: switch in the menu or "/buddy" in the input field. To remove it: delete the script tag for buddy.js. */
(function () {
  'use strict';
  var KEY = 'jarvis_buddy';
  var $ = function (id) { return document.getElementById(id); };
  var txt = $('txt'), label = $('mlabel'), log = $('col'), box = document.querySelector('.composer .col');
  if (!txt || !label || !box) return;

  function load() { try { return localStorage.getItem(KEY) !== '0'; } catch (e) { return true; } }
  function save(v) { try { localStorage.setItem(KEY, v ? '1' : '0'); } catch (e) {} }
  var on = load();

  var css = document.createElement('style');
  css.textContent = [
    '.composer .col{position:relative}',
    '#bud{position:absolute;right:28px;bottom:calc(100% - 4px);z-index:5;display:flex;align-items:flex-end;gap:8px;pointer-events:none}',
    '#bud[hidden]{display:none}',
    '#bud-say{max-width:210px;margin-bottom:14px;padding:6px 10px;border:1px solid var(--line-c);border-radius:10px 10px 2px 10px;background:var(--panel2);color:var(--text);font-size:12px;line-height:1.35;opacity:0;transform:translateY(4px);transition:.2s}',
    '#bud-say.show{opacity:1;transform:none}',
    '#bud-fig{pointer-events:auto;cursor:pointer;width:46px;height:52px;padding:0;border:0;background:none;animation:bud-bob 3.2s ease-in-out infinite;-webkit-tap-highlight-color:transparent}',
    '#bud svg{width:46px;height:52px;overflow:visible}',
    '#bud .body{fill:#0B1420;stroke:var(--cyan);stroke-width:1.6}',
    '#bud .eye,#bud .spark{fill:var(--cyan)}',
    '#bud .arc,#bud .shut{fill:none;stroke:var(--cyan);stroke-width:2;stroke-linecap:round;display:none}',
    '#bud .stem{stroke:var(--cyan);stroke-width:1.4}',
    '#bud .eyes{transform-origin:23px 29px;animation:bud-blink 5s infinite}',
    '#bud .zz{fill:var(--dim);font:700 9px var(--mono);display:none}',
    '#bud[data-mood=think] .spark{fill:var(--gold);animation:bud-pulse .7s ease-in-out infinite}',
    '#bud[data-mood=think] .eyes{animation:bud-look 1.6s ease-in-out infinite}',
    '#bud[data-mood=listen] .body{stroke-width:2.6}',
    '#bud[data-mood=happy] #bud-fig{animation:bud-hop .45s ease-out 2}',
    '#bud[data-mood=happy] .eyes,#bud[data-mood=sleep] .eyes{display:none}',
    '#bud[data-mood=happy] .arc,#bud[data-mood=sleep] .shut,#bud[data-mood=sleep] .zz{display:inline}',
    '#bud[data-mood=sleep] .body{opacity:.6}',
    '#bud[data-mood=sad] .body,#bud[data-mood=sad] .stem{stroke:var(--red)}',
    '#bud[data-mood=sad] .eye,#bud[data-mood=sad] .spark{fill:var(--red)}',
    '@keyframes bud-bob{50%{transform:translateY(-4px)}}',
    '@keyframes bud-hop{40%{transform:translateY(-11px)}}',
    '@keyframes bud-blink{0%,93%,100%{transform:scaleY(1)}96%{transform:scaleY(.1)}}',
    '@keyframes bud-look{25%{transform:translateX(-3px)}75%{transform:translateX(3px)}}',
    '@keyframes bud-pulse{50%{opacity:.3}}',
    '@media (max-width:860px){#bud{right:16px}#bud-say{max-width:170px}}',
    '#bud .p{position:absolute;pointer-events:none;font:700 13px var(--mono);color:var(--cyan);left:0;top:0;text-shadow:0 0 6px currentColor}',
    '#bud svg{transform-origin:50% 60%}',
    '#bud .eye{transform-box:fill-box;transform-origin:center;transition:transform .15s}',
    '#bud[data-mood=listen] .eye{transform:scale(1.25)}',
    '#bud[data-mood=sleep] #bud-fig{animation:bud-bob 6s ease-in-out infinite}',
    /* warning from the watchdog (27.12.): the colour stays as long as something is wrong */
    '#bud[data-lage]{--bl:var(--gold)}#bud[data-lage=bad]{--bl:var(--red)}',
    '#bud[data-lage] .body,#bud[data-lage] .stem,#bud[data-lage] .arc,#bud[data-lage] .shut{stroke:var(--bl)}',
    '#bud[data-lage] .eye,#bud[data-lage] .spark{fill:var(--bl)}',
    '#bud[data-lage] #bud-say.lage{border-color:var(--bl)}',
    '#bud-say.lage.show{pointer-events:auto;cursor:pointer}'
  ].join('');
  document.head.appendChild(css);

  var bud = document.createElement('div');
  bud.id = 'bud';
  bud.innerHTML =
    '<div id="bud-say" role="status"></div>' +
    '<button id="bud-fig" type="button" aria-label="Funke streicheln" title="Funke">' +
    '<svg viewBox="0 0 46 52">' +
    '<line class="stem" x1="23" y1="13" x2="23" y2="5"/><circle class="spark" cx="23" cy="4" r="3"/>' +
    '<path class="body" d="M23 12l17 9v17l-17 10L6 38V21z" stroke-linejoin="round"/>' +
    '<g class="eyes"><rect class="eye" x="15" y="25" width="5" height="9" rx="2.5"/><rect class="eye" x="26" y="25" width="5" height="9" rx="2.5"/></g>' +
    '<path class="arc" d="M14 31q3.5-6 7 0M25 31q3.5-6 7 0"/>' +
    '<path class="shut" d="M14 30h7M25 30h7"/>' +
    '<text class="zz" x="38" y="14">z</text>' +
    '</svg></button>';
  box.appendChild(bud);
  var say = $('bud-say');

  var mood = 'idle', back = 0, hush = 0, sleepT = 0;
  function setMood(m, ms) {
    clearTimeout(back);
    mood = m; bud.setAttribute('data-mood', m);
    if (ms) back = setTimeout(function () { setMood('idle'); }, ms);
  }
  var warnBis = 0;
  function speak(t, lage) {
    if (!on || (!lage && Date.now() < warnBis)) return;      // small talk never covers a warning
    clearTimeout(hush);
    var ms = lage ? 12000 : 3800;
    if (lage) warnBis = Date.now() + ms;
    say.classList.toggle('lage', !!lage);
    say.textContent = t; say.classList.add('show');
    hush = setTimeout(function () { say.classList.remove('show'); }, ms);
  }
  function pick(a) { return a[Math.floor(Math.random() * a.length)]; }
  function chance(p) { return Math.random() < p; }
  function night() { var h = new Date().getHours(); return h >= 23 || h < 6; }
  function wake() {
    clearTimeout(sleepT);
    if (mood === 'sleep') setMood('idle');
    sleepT = setTimeout(function () { if (mood === 'idle') setMood('sleep'); }, 300000);
  }

  /* read the state of JARVIS from the status line */
  var busy = false, failed = false, slow = 0;
  new MutationObserver(function () {
    var t = label.textContent || '', c = label.className;
    var thinking = /denkt nach|erkannt|gesendet|nachgeladen/i.test(t);
    var listening = /Sprich jetzt/i.test(t);
    if (listening) { wake(); if (mood !== 'listen') { setMood('listen'); speak(line('zuhoeren')); } return; }
    if (thinking) {
      wake();
      if (!busy) {
        busy = true; failed = false; setMood('think'); speak(line(chance(.3) ? 'gesendet' : 'denkt'));
        clearTimeout(slow); slow = setTimeout(function () { if (busy) speak(line('lange')); }, 14000);
      }
      return;
    }
    if (busy) {
      busy = false; clearTimeout(slow);
      if (failed) return;
      setMood('happy', 2200); particles('✦', 7, 'var(--gold)'); act(pick(['huepfen', 'tanzen', 'drehen']));
      speak(line('fertig'));
    } else if (mood === 'listen') setMood('idle');
  }).observe(label, { childList: true, characterData: true, subtree: true, attributes: true });

  if (log) new MutationObserver(function (list) {
    for (var i = 0; i < list.length; i++)
      for (var j = 0; j < list[i].addedNodes.length; j++) {
        var n = list[i].addedNodes[j];
        if (n.classList && n.classList.contains('err')) {
          failed = true; setMood('sad', 4000); act('wackeln'); speak(line('fehler'));
        }
      }
  }).observe(log, { childList: true });

  var S = {
    morgen: ['Morgen! Erst Kaffee, dann Code.', 'Guten Morgen. Ich bin schon wach. Meistens.', 'Neuer Tag, neue Bugs.'],
    tag: ['Hallo, ich bin Funke.', 'Na, was bauen wir heute?', 'Da bist du ja.', 'Bereit, wenn du es bist.'],
    abend: ['Schönen Abend!', 'Feierabend-Projekt?', 'Abends laufen die besten Ideen.'],
    nacht: ['Noch wach? Ich auch.', 'Nachtschicht, was?', 'Psst. Leise tippen.', 'Morgen früh wirst du mich hassen. Also dich.'],
    denkt: ['Moment, er grübelt.', 'Ich schau zu.', 'Jetzt raucht die Grafikkarte.', 'Zahnräder drehen sich …', 'Er blättert in deinen Notizen.', 'Ich würde mithelfen, aber ich habe keine Hände.'],
    lange: ['Das dauert. Ich summe solange.', 'Er denkt sehr gründlich. Oder er ist eingeschlafen.', 'Gleich. Vielleicht.'],
    fertig: ['Da ist sie.', 'Fertig!', 'Das ging.', 'Passt?', 'Bitte sehr.', 'Lies ruhig, ich warte.', 'Sah anstrengend aus.'],
    fehler: ['Hoppla. Oben steht ein Fehler.', 'Autsch. Das war nichts.', 'Nicht ich. Wirklich nicht.'],
    zuhoeren: ['Ich höre.', 'Sprich ruhig.', 'Ohren auf.'],
    ruhe: ['Ist es still hier.', 'Schon was getrunken?', 'Kurz strecken wäre nicht dumm.', 'Ich zähle Pixel. Bin bei 4312.',
      'Commit nicht vergessen.', 'Hast du heute schon ein Backup?', 'Ich übe Blinzeln.', 'Frag JARVIS doch mal nach deinen Projekten.',
      'Neon Rush wäre auch schön.', 'Ich bin die kleinste Komponente hier. Und die niedlichste.', 'Antipp mich, mir ist langweilig.',
      'Wenn ich Beine hätte, würde ich joggen.', 'Tab oder Leerzeichen? Sag nichts.', '01001000 01101001. Das heisst Hi.'],
    streicheln: ['Hehe.', 'Nochmal!', 'Das kitzelt.', 'Oh. Danke.', 'Ich mag dich auch.', 'Funke-Level gestiegen.', 'Trink mal was.', 'Schon gespeichert?', 'Ich pass auf.', 'Piep.'],
    schwindel: ['Uff. Alles dreht sich.', 'Langsam, ich bin nur sechseckig.', 'Stopp, stopp!'],
    aufwachen: ['Ich habe nicht geschlafen.', 'Bin da!', 'Was habe ich verpasst?'],
    gesendet: ['Ab damit.', 'Unterwegs!', 'Los gehts.']
  };
  var lastSaid = '';
  function line(k) { var v; do { v = pick(S[k]); } while (S[k].length > 1 && v === lastSaid); lastSaid = v; return v; }
  function daytime() { var h = new Date().getHours(); return night() ? 'nacht' : h < 11 ? 'morgen' : h < 18 ? 'tag' : 'abend'; }

  var fig = $('bud-fig'), svg = fig.querySelector('svg'), eyes = svg.querySelectorAll('.eye'), stem = svg.querySelector('.spark');
  function anim(el, frames, ms, n) { if (el.animate) el.animate(frames, { duration: ms, iterations: n || 1, easing: 'ease-in-out' }); }
  function particles(ch, n, color) {
    for (var i = 0; i < n; i++) (function (i) {
      var s = document.createElement('span'); s.className = 'p'; s.textContent = ch;
      if (color) s.style.color = color;
      bud.appendChild(s);
      var x = fig.offsetLeft + 14 + Math.random() * 16, y = fig.offsetTop + 6, dx = (Math.random() - .5) * 46;
      if (!s.animate) { s.remove(); return; }
      var a = s.animate([
        { transform: 'translate(' + x + 'px,' + y + 'px) scale(.6)', opacity: 0 },
        { transform: 'translate(' + (x + dx / 2) + 'px,' + (y - 22) + 'px) scale(1.1)', opacity: 1, offset: .35 },
        { transform: 'translate(' + (x + dx) + 'px,' + (y - 52) + 'px) scale(.8)', opacity: 0 }
      ], { duration: 1100 + Math.random() * 500, delay: i * 110, easing: 'ease-out', fill: 'backwards' });
      a.onfinish = function () { s.remove(); };
    })(i);
  }
  function T(v) { return { transform: v }; }
  var ACTS = {
    umschauen: function () { anim(svg.querySelector('.eyes'), [T('none'), T('translateX(-4px)'), T('translateX(-4px)'), T('translateX(4px)'), T('translateX(4px)'), T('none')], 1800); },
    zwinkern: function () { anim(eyes[1], [T('scaleY(1)'), T('scaleY(.1)'), T('scaleY(.1)'), T('scaleY(1)')], 420); },
    wackeln: function () { anim(svg, [T('none'), T('rotate(-13deg)'), T('rotate(11deg)'), T('rotate(-7deg)'), T('none')], 700); },
    drehen: function () { anim(svg, [T('rotate(0)'), T('rotate(360deg)')], 800); },
    huepfen: function () { anim(svg, [T('none'), T('scale(1.15,.82)'), T('translateY(-22px) scale(.92,1.1)'), T('translateY(0) scale(1.12,.86)'), T('none')], 650); },
    antenne: function () { anim(stem, [T('none'), T('translateX(-5px)'), T('translateX(5px)'), T('translateX(-4px)'), T('none')], 800); particles('✦', 2, 'var(--gold)'); },
    strecken: function () { anim(svg, [T('none'), T('scale(.86,1.24)'), T('scale(.86,1.24)'), T('scale(1.08,.9)'), T('none')], 1300); },
    spazieren: function () { anim(fig, [T('none'), T('translateX(-60px) rotate(-8deg)'), T('translateX(-120px) rotate(8deg)'), T('translateX(-60px) rotate(-8deg)'), T('none')], 2600); },
    tanzen: function () { anim(svg, [T('none'), T('translateY(-7px) rotate(-16deg)'), T('none'), T('translateY(-7px) rotate(16deg)'), T('none')], 620, 3); particles('♪', 3); }
  };
  function act(k) { if (on && ACTS[k]) ACTS[k](); }

  /* on its own: a movement every few seconds, a line now and then */
  (function fidget() {
    setTimeout(function () {
      if (on && !document.hidden && mood === 'idle') act(pick(Object.keys(ACTS)));
      fidget();
    }, 4000 + Math.random() * 6000);
  })();
  (function chatter() {
    setTimeout(function () {
      if (on && !document.hidden && mood === 'idle' && !txt.value) speak(line(night() && chance(.4) ? 'nacht' : 'ruhe'));
      chatter();
    }, 22000 + Math.random() * 28000);
  })();
  setInterval(function () {
    if (!on || document.hidden) return;
    if (mood === 'sleep') particles('z', 1, 'var(--dim)');
    if (mood === 'think') particles('•', 2, 'var(--gold)');
    if (mood === 'listen') particles(')', 2);
  }, 1200);

  var longSaid = false;
  txt.addEventListener('input', function () {
    wake();
    if (txt.value.length > 280 && !longSaid) { longSaid = true; speak('Wird ein langer, was?'); act('strecken'); }
    if (!txt.value) longSaid = false;
  });

  var pets = 0, taps = [];
  fig.addEventListener('click', function () {
    if (lage.stufe !== 'ok') { zumMonitoring(); return; }
    var asleep = mood === 'sleep', now = Date.now();
    wake(); setMood('happy', 1500); pets++;
    taps = taps.filter(function (x) { return now - x < 3000; }); taps.push(now);
    if (taps.length >= 5) { taps = []; act('drehen'); particles('@', 4, 'var(--gold)'); speak(line('schwindel')); return; }
    particles('♥', 4, '#FF6B8A'); act(pick(['huepfen', 'wackeln', 'zwinkern', 'tanzen']));
    speak(asleep ? line('aufwachen') : pets === 1 ? 'Ich bin Funke.' : line('streicheln'));
  });

  /* overall picture from the watchdog: a small file on the server, every minute, no AI call. Every message appears once. */
  var LKEY = 'jarvis_buddy_lage', lage = { stufe: 'ok' }, fehlt = 0;
  function gemeldet() { try { return JSON.parse(localStorage.getItem(LKEY)) || {}; } catch (e) { return {}; } }
  function merke(m) { try { localStorage.setItem(LKEY, JSON.stringify(m)); } catch (e) {} }
  function zumMonitoring() { var b = $('monbtn'); if (b) b.click(); }
  say.addEventListener('click', function () { if (say.classList.contains('lage')) zumMonitoring(); });
  function setLage(stufe) {
    lage.stufe = stufe;
    if (stufe === 'ok') bud.removeAttribute('data-lage'); else bud.setAttribute('data-lage', stufe);
    fig.setAttribute('aria-label', stufe === 'ok' ? 'Funke streicheln' : 'Funke warnt, Monitoring öffnen');
  }
  function melden(d) {
    var alt = gemeldet(), neu = {}, texte = [], P = d.probleme || [];
    P.forEach(function (p) { neu[p.key] = p.seit; if (alt[p.key] !== p.seit) texte.push(p.satz); });
    if (d.pc_seit) {
      neu.pc = d.pc_seit;
      if (alt.pc !== d.pc_seit) texte.push('Der Desktop-PC läuft seit ' + Math.floor((d.t - d.pc_seit) / 3600) + ' Stunden. Noch gebraucht?');
    }
    var gut = Object.keys(alt).some(function (k) { return k !== 'pc' && !(k in neu); }) && !P.length;
    setLage(P.length ? d.stufe : 'ok');
    if (!on || busy || mood === 'listen') return;             // try again later, nothing gets lost
    merke(neu);
    if (texte.length) { wake(); act('wackeln'); speak(texte[0] + (texte.length > 1 ? ' Und ' + (texte.length - 1) + ' weitere.' : ''), true); }
    else if (gut) { wake(); setMood('happy', 2200); act('huepfen'); speak('Alles läuft wieder.', true); }
  }
  function schauen() {
    if (document.hidden) return;
    fetch('vtest/status.json', { cache: 'no-store' }).then(function (r) { if (!r.ok) throw 0; return r.json(); }).then(function (d) {
      fehlt = 0;
      if (Date.now() / 1000 - d.t > 300) d = { t: d.t, stufe: 'bad', probleme: [{ key: 'waechter', seit: d.t, satz: 'Der Wächter meldet sich nicht mehr.' }] };
      melden(d);
    }).catch(function () {
      if (++fehlt === 3) melden({ stufe: 'bad', probleme: [{ key: 'server', seit: 0, satz: 'Ich erreiche den Server nicht.' }] });
    });
  }
  setTimeout(schauen, 6000); setInterval(schauen, 60000);
  document.addEventListener('visibilitychange', function () { if (!document.hidden) setTimeout(schauen, 1500); });

  /* switch in the menu and "/buddy" */
  var sw = document.createElement('button');
  sw.className = 'newbtn'; sw.id = 'budbtn'; sw.type = 'button'; sw.style.marginTop = '8px';
  var after = $('monbtn') || $('kbbtn');
  if (after) after.parentNode.insertBefore(sw, after.nextSibling);
  function apply() {
    bud.hidden = !on;
    sw.textContent = on ? 'Buddy: an' : 'Buddy: aus';
    sw.setAttribute('aria-pressed', on ? 'true' : 'false');
  }
  function toggle() {
    on = !on; save(on); apply();
    if (on) { setMood('happy', 1400); act('huepfen'); particles('✦', 5); speak('Wieder da.'); }
  }
  sw.addEventListener('click', toggle);
  function command(e) {
    if (txt.value.trim().toLowerCase() !== '/buddy') return;
    e.preventDefault(); e.stopPropagation();
    txt.value = ''; txt.dispatchEvent(new Event('input', { bubbles: true }));
    toggle();
  }
  document.addEventListener('keydown', function (e) { if (e.target === txt && e.key === 'Enter' && !e.shiftKey) command(e); }, true);
  document.addEventListener('click', function (e) { if (e.target.closest && e.target.closest('#send')) command(e); }, true);

  apply(); setMood('idle'); wake();
  setTimeout(function () { act('huepfen'); speak(line(daytime())); }, 900);
  window.Funke = { act: act, acts: Object.keys(ACTS) };
})();
