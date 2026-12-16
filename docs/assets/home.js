// Vayu home page: one deferred script (it replaces nav.js, tour.js, copy.js, version.js and channel.js there).
// The dock and its gliding lens come from the portfolio (theyashsawarkar.dev, src/app.js), the rest is this page's.
(function () {
  const $ = (s, r = document) => r.querySelector(s), $$ = (s, r = document) => [...r.querySelectorAll(s)];

  /* ── the entrance: split the verse into words, wait for the fonts (at most 1.2 s), then let it all rise ── */
  let wi = 0;
  $$(".verse .l1, .verse .l2").forEach((l) => {
    l.innerHTML = l.textContent.split(/(\s+)/).map((w) => (/^\s+$/.test(w) ? w : `<span class="w" style="--i:${wi++}">${w}</span>`)).join("");
  });
  const enter = () => requestAnimationFrame(() => requestAnimationFrame(() => document.documentElement.classList.add("ready")));
  Promise.race([document.fonts ? document.fonts.ready : Promise.resolve(), new Promise((r) => setTimeout(r, 1200))]).then(enter);
  const still = matchMedia("(prefers-reduced-motion: reduce)").matches;

  /* ── the gliding lens: tinted glass that travels to the item you point at (critically damped spring) ── */
  function glide(host, items) {
    if (!host || !items.length || !matchMedia("(hover:hover) and (pointer:fine)").matches || still) return;
    const lens = document.createElement("span"); lens.className = "glide-lens"; lens.setAttribute("aria-hidden", "true"); host.append(lens);
    const W = 2 * Math.PI;
    const at = (el) => { const h = host.getBoundingClientRect(), r = el.getBoundingClientRect();
      return { x: r.left - h.left - host.clientLeft, y: r.top - h.top - host.clientTop, w: r.width, h: r.height }; };
    let cur = null, raf = 0, last = 0, idle = 0, live = false, p = null, v = { x: 0, y: 0, w: 0, h: 0 };
    const step = (now) => {
      let dt = Math.min(0.25, (now - (last || now)) / 1000); last = now;
      if (cur) { const g = at(cur);
        while (dt > 0) { const s = Math.min(1 / 120, dt); dt -= s;
          for (const k of ["x", "y", "w", "h"]) { v[k] += (W * W * (g[k] - p[k]) - 2 * W * v[k]) * s; p[k] += v[k] * s; } } }
      const sx = Math.min(22, Math.abs(v.x) * 0.045), sy = Math.min(22, Math.abs(v.y) * 0.045);
      lens.style.transform = `translate(${(p.x - sx / 2).toFixed(2)}px,${(p.y - sy / 2).toFixed(2)}px)`;
      lens.style.width = (p.w + sx).toFixed(2) + "px"; lens.style.height = (p.h + sy).toFixed(2) + "px";
      const rest = !cur || Object.values(v).every((x) => Math.abs(x) < 0.5);
      raf = live || !rest ? requestAnimationFrame(step) : 0;
    };
    const pick = (el) => {
      clearTimeout(idle);
      if (!cur) { p = at(el); v = { x: 0, y: 0, w: 0, h: 0 }; }
      cur = el; live = true; host.classList.add("gliding");
      if (!raf) { last = 0; raf = requestAnimationFrame(step); }
      items.forEach((i) => i.classList.toggle("hot", i === el));
    };
    host.addEventListener("pointermove", (e) => { const el = items.find((i) => i.contains(e.target)); if (el && (el !== cur || !host.classList.contains("gliding"))) pick(el); });
    host.addEventListener("pointerleave", () => { host.classList.remove("gliding"); items.forEach((i) => i.classList.remove("hot")); idle = setTimeout(() => { live = false; cur = null; }, 1100); });
  }

  /* ── the dock: names open to exactly their width; the section on screen gets the near-white pill ── */
  const dock = $("nav.dock");
  if (dock) {
    $$(".tabs a .lb", dock).forEach((lb) => lb.style.setProperty("--lw", Math.ceil(lb.scrollWidth) + 1 + "px"));
    glide(dock, [$(".home", dock), ...$$(".tabs a", dock)]);
    const tabs = $$(".tabs a[href^='#']", dock), secs = tabs.map((a) => $(a.getAttribute("href"))).filter(Boolean);
    const spy = () => { const y = innerHeight * 0.4; let on = null;
      for (const s of secs) if (s.getBoundingClientRect().top < y) on = s;
      tabs.forEach((a) => { const hit = on && a.getAttribute("href") === "#" + on.id; a.classList.toggle("on", !!hit); hit ? a.setAttribute("aria-current", "true") : a.removeAttribute("aria-current"); }); };
    addEventListener("scroll", spy, { passive: true }); spy();
  }

  /* ── the desktop recording: a 70 s tour, recorded in a private headless sway on demo data (no real mail, names or
     networks). Nothing loads until you press play or the box comes into view (preload none, then the source is set);
     AV1 for Chromium and Firefox, H.264 for Safari. Our own controls: play, the chapters as marks on the track, the
     time, full screen. It stops when it scrolls out of view. ── */
  // the tour's chapters, length and files come from the page (<script type="application/json" id="tour-data">), so every
  // site built on this page brings its own recording
  const TD = (() => { try { return JSON.parse($("#tour-data").textContent); } catch { return null; } })();
  const CH = TD ? TD.chapters : [{ t: 0, name: "", keys: [] }];
  const LEN = TD ? TD.len : 0;
  const fmt = (s) => `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, "0")}`;
  const kb = (ks) => ks.map((k) => `<kbd>${k}</kbd>`).join("");
  const play = '<svg width="14" height="14" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="M8 5.5v13a1 1 0 0 0 1.5.86l10.6-6.5a1 1 0 0 0 0-1.72L9.5 4.64A1 1 0 0 0 8 5.5Z"/></svg>';
  const pause = '<svg width="14" height="14" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><rect x="6" y="5" width="4" height="14" rx="1.5"/><rect x="14" y="5" width="4" height="14" rx="1.5"/></svg>';
  const grow = '<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M4 9V5.5A1.5 1.5 0 0 1 5.5 4H9M15 4h3.5A1.5 1.5 0 0 1 20 5.5V9M20 15v3.5a1.5 1.5 0 0 1-1.5 1.5H15M9 20H5.5A1.5 1.5 0 0 1 4 18.5V15"/></svg>';
  const shrink = '<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M9 4v3.5A1.5 1.5 0 0 1 7.5 9H4M20 9h-3.5A1.5 1.5 0 0 1 15 7.5V4M15 20v-3.5a1.5 1.5 0 0 1 1.5-1.5H20M4 15h3.5A1.5 1.5 0 0 1 9 16.5V20"/></svg>';
  const soundOn = '<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M11 5 6 9H3v6h3l5 4V5Z"/><path d="M15.5 8.5a5 5 0 0 1 0 7M18.5 5.5a9 9 0 0 1 0 13"/></svg>';
  const soundOff = '<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M11 5 6 9H3v6h3l5 4V5Z"/><path d="m16 9 5 6M21 9l-5 6"/></svg>';
  const bigPlay = play.replace('width="14" height="14"', 'width="28" height="28"');
  const replay = '<svg width="30" height="30" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M3.5 12a8.5 8.5 0 1 0 2.6-6.1"/><path d="M3.5 4v4.5H8"/></svg>';
  const fsEl = () => document.fullscreenElement || document.webkitFullscreenElement;
  $$(".video").forEach((box) => { if (!TD) return;
    box.insertAdjacentHTML("beforeend", `
      <video muted playsinline preload="none" poster="${TD.poster}" aria-label="${TD.label}"></video>
      <img class="cover" src="${TD.poster}" alt="" aria-hidden="true">
      <button class="play" type="button" aria-label="Play the tour">${bigPlay}</button>
      <div class="now" aria-live="polite"></div>
      <div class="ctrl-zone" aria-hidden="true"></div>
      <div class="ctrl"><button type="button" class="pp" aria-label="Play">${play}</button>
        <div class="track" role="slider" aria-label="Position in the tour" aria-valuemin="0" aria-valuemax="${LEN}" tabindex="0"><div class="fill"></div>${CH.slice(1).map((c) => `<span class="mk" style="left:${(c.t / LEN) * 100}%" title="${c.name}"></span>`).join("")}</div>
        <span class="time">0:00 / ${fmt(LEN)}</span>
        <button type="button" class="snd" aria-label="Turn the sound off">${soundOn}</button>
        <button type="button" class="fs" aria-label="Watch full screen">${grow}</button></div>`);
    const v = $("video", box), pp = $(".pp", box), track = $(".track", box), fs = $(".fs", box);
    let loaded = false;
    const load = () => { if (loaded) return; loaded = true;
      v.innerHTML = `<source src="${TD.webm}" type="video/webm; codecs=&quot;av01.0.08M.10, opus&quot;"><source src="${TD.mp4}" type="video/mp4">`;
      v.preload = "auto"; v.load(); };
    const dur = () => (isFinite(v.duration) && v.duration) || LEN;
    const show = () => {
      const t = v.currentTime, i = CH.findLastIndex((c) => c.t <= t + 0.05);
      $(".fill", box).style.width = (t / dur()) * 100 + "%"; track.setAttribute("aria-valuenow", Math.floor(t));
      $(".time", box).textContent = `${fmt(t)} / ${fmt(dur())}`;
      $(".now", box).innerHTML = `${CH[i].name} ${kb(CH[i].keys)}`;
    };
    const set = (on) => { box.classList.toggle("playing", on); pp.innerHTML = on ? pause : play; pp.setAttribute("aria-label", on ? "Pause" : "Play"); };
    const go = (on = v.paused) => { load(); if (on) v.play().catch(() => {}); else v.pause(); };
    // the thumbnail covers the video before it is played and again once it has ended, the big button then saying "watch again"
    const big = $(".play", box);
    const cover = (on, ended = false) => { box.classList.toggle("cover", on); box.classList.toggle("ended", ended);
      big.innerHTML = ended ? replay : bigPlay; big.setAttribute("aria-label", ended ? "Watch the tour again" : "Play the tour"); };
    box.classList.add("cover");
    v.addEventListener("play", () => { set(true); cover(false); }); v.addEventListener("pause", () => set(false));
    v.addEventListener("ended", () => { set(false); cover(true, true); });
    v.addEventListener("timeupdate", show); v.addEventListener("loadedmetadata", show);
    // the music: on when you press play (a click is what lets a browser play sound), with its own switch
    const snd = $(".snd", box);
    const setSound = (on) => { v.muted = !on; snd.innerHTML = on ? soundOn : soundOff; snd.setAttribute("aria-label", on ? "Turn the sound off" : "Turn the sound on"); };
    snd.onclick = () => setSound(v.muted);
    big.onclick = () => { setSound(true); if (v.ended) v.currentTime = 0; go(true); }; pp.onclick = () => go();
    // a chapter's name shows for a few seconds when it starts, then steps back
    let lastCh = -1, quiet = 0;
    v.addEventListener("timeupdate", () => { const i = CH.findLastIndex((c) => c.t <= v.currentTime + 0.05);
      if (i !== lastCh) { lastCh = i; box.classList.remove("quiet"); clearTimeout(quiet); quiet = setTimeout(() => box.classList.add("quiet"), 2600); } });
    // on a touch screen there is no hover: a tap shows the controls for a few seconds
    let tapHide = 0;
    box.addEventListener("touchstart", () => { box.classList.add("show-ctrl"); clearTimeout(tapHide); tapHide = setTimeout(() => box.classList.remove("show-ctrl"), 3000); }, { passive: true });
    v.addEventListener("click", () => go());
    const seek = (t) => { load(); const to = () => { v.currentTime = Math.max(0, Math.min(dur(), t)); show(); };
      v.readyState ? to() : v.addEventListener("loadedmetadata", to, { once: true }); };
    track.onclick = (e) => { const r = track.getBoundingClientRect(); seek(((e.clientX - r.left) / r.width) * dur()); };
    track.onkeydown = (e) => { if (e.key === "ArrowRight") seek(v.currentTime + 5); else if (e.key === "ArrowLeft") seek(v.currentTime - 5); else return; e.preventDefault(); };
    // full screen: the whole box with our controls; iOS Safari only lets a <video> go full screen, so it uses the video's own
    const toggleFs = () => { if (fsEl()) return (document.exitFullscreen || document.webkitExitFullscreen).call(document);
      if (box.requestFullscreen || box.webkitRequestFullscreen) (box.requestFullscreen || box.webkitRequestFullscreen).call(box);
      else if (v.webkitEnterFullscreen) { load(); v.webkitEnterFullscreen(); } };
    fs.onclick = toggleFs;
    box.addEventListener("dblclick", (e) => { if (!e.target.closest(".ctrl")) toggleFs(); });
    const onFs = () => { const on = fsEl() === box; fs.innerHTML = on ? shrink : grow; fs.setAttribute("aria-label", on ? "Leave full screen" : "Watch full screen"); };
    document.addEventListener("fullscreenchange", onFs); document.addEventListener("webkitfullscreenchange", onFs);
    // fetch it when it comes near the screen; stop it when it scrolls away
    // the recording downloads in the background once the page itself has finished loading (and the browser is idle),
    // so it never competes with the page; it stops playing when it scrolls away
    const later = () => (window.requestIdleCallback ? requestIdleCallback(load, { timeout: 3000 }) : setTimeout(load, 600));
    document.readyState === "complete" ? later() : addEventListener("load", later, { once: true });
    new IntersectionObserver(([e]) => { if (!e.isIntersecting && !v.paused && fsEl() !== box) v.pause(); }).observe(box);
    show();
  });

  /* ── a reading page's contents: the section you're in gets the near-white pill ── */
  const tocLinks = $$(".doc .toc a");
  if (tocLinks.length) {
    const heads = tocLinks.map((a) => document.getElementById(decodeURIComponent(a.hash.slice(1)))).filter(Boolean);
    const spyToc = () => { let on = heads[0]; for (const h of heads) if (h.getBoundingClientRect().top < innerHeight * 0.3) on = h;
      tocLinks.forEach((a) => a.classList.toggle("on", a.hash.slice(1) === on.id)); };
    addEventListener("scroll", spyToc, { passive: true }); spyToc();
  }

  /* ── copy ── */
  $$(".copy").forEach((b) => (b.onclick = () => {
    const text = b.previousElementSibling.textContent;
    const done = () => { b.textContent = "Copied"; b.classList.add("done"); setTimeout(() => { b.textContent = "Copy"; b.classList.remove("done"); }, 1600); };
    navigator.clipboard ? navigator.clipboard.writeText(text).then(done, () => {}) : done();
  }));

  /* ── Stable or Nightly: two cards you choose between (a radio group: click, or the arrow keys), the command follows,
     and each card shows its channel's real version from GitHub's tags ── */
  const chan = $(".chan");
  if (chan) {
    const cards = $$(".ch", chan), code = $("#install-cmd"), snip = code.closest(".snippet");
    const choose = (card, focus) => {
      cards.forEach((c) => { const on = c === card; c.setAttribute("aria-checked", on); c.tabIndex = on ? 0 : -1; if (on && focus) c.focus(); });
      snip.classList.add("fade");
      setTimeout(() => { code.textContent = card.dataset.cmd; snip.classList.remove("fade"); }, 160);
    };
    cards.forEach((c, i) => { c.onclick = () => choose(c);
      c.onkeydown = (e) => { const n = { ArrowRight: 1, ArrowDown: 1, ArrowLeft: -1, ArrowUp: -1 }[e.key]; if (!n) return;
        e.preventDefault(); choose(cards[(i + n + cards.length) % cards.length], true); }; });
    // each card's version from GitHub's tags: "stable" the newest vX.Y.Z, "nightly" the newest vX.Y.Z-nightly
    const cmp = (a, b) => a[0] - b[0] || a[1] - b[1] || a[2] - b[2];
    if (chan.dataset.repo) fetch(`https://api.github.com/repos/${chan.dataset.repo}/tags?per_page=100`).then((r) => (r.ok ? r.json() : [])).then((tags) => {
      const best = { stable: null, nightly: null };
      for (const { name = "" } of tags) {
        const m = /^v(\d+)\.(\d+)\.(\d+)(-nightly)?$/.exec(name); if (!m) continue;
        const k = m[4] ? "nightly" : "stable", p = m.slice(1, 4).map(Number);
        if (!best[k] || cmp(p, best[k].p) > 0) best[k] = { name: name.replace("-nightly", ""), p };
      }
      $$("[data-ver]", chan).forEach((el) => { const b = best[el.dataset.ver]; if (b) el.textContent = b.name; });
    }).catch(() => {});   // offline or rate-limited: show no number rather than a wrong one
  }

  /* ── the Changelog tile shows the newest entry, read from CHANGELOG.md, so it is never out of date ── */
  const latest = $("#latest-change");
  if (latest) fetch("CHANGELOG.md").then((r) => (r.ok ? r.text() : "")).then((md) => {
    const m = /^## (\d{4})-(\d{2})-(\d{2}) \((.+)\)\s*$/m.exec(md); if (!m) return;
    const d = new Date(+m[1], +m[2] - 1, +m[3]);
    $("time", latest).dateTime = `${m[1]}-${m[2]}-${m[3]}`;
    $("time", latest).textContent = d.toLocaleDateString("en-GB", { day: "numeric", month: "short" });
    const t = m[4].replace(/`/g, ""); $("span", latest).textContent = t.charAt(0).toUpperCase() + t.slice(1);
    latest.hidden = false;
  }).catch(() => {});
  /* ── the breeze: a quiet grid of dots behind the whole page (fixed, so the content scrolls over it); every ~18 s a
     breeze crosses it, brightening and lifting the dots it passes. One canvas, no library, at most 30 frames a second,
     only while the tab is open; with reduced motion it's one still grid. The text always wins: in "quiet" (default)
     the dots under text dim to a third, in "halo" the text has a dark glow (CSS), "full" does neither. ── */
  const cv = $("canvas.breeze");
  if (cv) {
    const mode = (new URLSearchParams(location.search).get("bg") || "quiet").toLowerCase();
    document.documentElement.classList.add("bg-" + mode);
    const c = cv.getContext("2d"), dockEl = $("nav.dock");
    let w = 0, h = 0, step = 22, raf = 0, last = 0, drawn = 0, t = 0, text = [], solid = [];
    // no dot is ever drawn behind a pane, a button, the recording or the dock (in page space; the dock in screen space)
    const SOLID = ".glass, .btn, .video, .fl, .snippet, .copy, .prose pre, .prose table, .prose blockquote, .prose img", GAP = 6;
    const TEXT = ".brand, .verse > span, .gloss, .pitch .lead, .pitch .more, .head h2, .head p, .signoff .sig, .signoff .note, .signoff .small";
    const PAD = 14, FADE = 40, UNDER = 0.33;
    // where the text is, in page coordinates (the text scrolls; the grid stays on screen)
    const measure = () => { const sy = scrollY, sx = scrollX;
      solid = $$(SOLID).map((el) => { const r = el.getBoundingClientRect(); return [r.left + sx - GAP, r.top + sy - GAP, r.right + sx + GAP, r.bottom + sy + GAP]; });
      if (mode !== "quiet") return;
      text = $$(TEXT).map((el) => { const r = el.getBoundingClientRect(); return [r.left + sx - PAD, r.top + sy - PAD, r.right + sx + PAD, r.bottom + sy + PAD]; }); };
    const under = (x, y) => { let k = 1;
      for (const [l, tp, r, b] of text) { if (y < tp - FADE || y > b + FADE) continue;
        const d = Math.hypot(Math.max(l - x, 0, x - r), Math.max(tp - y, 0, y - b));
        if (d < FADE) k = Math.min(k, UNDER + (1 - UNDER) * (d / FADE)); }
      return k; };
    const draw = () => {
      c.clearRect(0, 0, w, h);
      const sy = scrollY, front = still ? -1e9 : ((t * 0.09) % 1.6 - 0.3) * w;
      const base = mode === "full" ? 0.085 : 0.06, lift = mode === "full" ? 0.42 : 0.3;
      const dk = dockEl ? dockEl.getBoundingClientRect() : null;
      const hidden = (x, y) => { if (dk && x > dk.left - GAP && x < dk.right + GAP && y - sy > dk.top - GAP && y - sy < dk.bottom + GAP) return true;
        for (const [l, tp, r, b] of solid) if (x > l && x < r && y > tp && y < b) return true; return false; };
      for (let y = step / 2; y < h; y += step) for (let x = step / 2; x < w; x += step) {
        const d = (x - front - Math.sin((y / h) * 4 + t * 0.3) * 0.08 * w) / (0.18 * w), g = Math.exp(-d * d);
        if (hidden(x, y + sy)) continue;
        const k = mode === "quiet" ? under(x, y + sy) : 1;
        c.fillStyle = `rgba(244,244,242,${((base + lift * g) * k).toFixed(3)})`;
        c.beginPath(); c.arc(x + g * step * 0.35, y - g * step * 0.12, 0.9 + g * 1.3, 0, 6.2832); c.fill();
      }
    };
    const size = () => { const dpr = Math.min(2, devicePixelRatio || 1); w = innerWidth; h = innerHeight;
      cv.width = Math.round(w * dpr); cv.height = Math.round(h * dpr); c.setTransform(dpr, 0, 0, dpr, 0, 0);
      step = Math.max(18, Math.min(26, w / 60)); measure(); draw(); };
    const frame = (now) => { const dt = Math.min(0.05, (now - (last || now)) / 1000); last = now; t += dt;
      if (now - drawn > 32) { drawn = now; draw(); }                 // ~30 fps is plenty for a breeze
      raf = !document.hidden ? requestAnimationFrame(frame) : 0; };
    const run = () => { if (!still && !raf && !document.hidden) { last = 0; raf = requestAnimationFrame(frame); } };
    addEventListener("resize", size);
    if (still) addEventListener("scroll", () => draw(), { passive: true });
    document.addEventListener("visibilitychange", run);
    if (document.fonts) document.fonts.ready.then(() => { measure(); draw(); });
    addEventListener("load", measure);
    size(); run();
  }
})();
