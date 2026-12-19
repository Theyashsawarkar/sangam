/*! Alaṅkāra v0.1.1 · dock · MIT · https://alankara.theyashsawarkar.dev
    A pinned copy: change it in the library (https://github.com/Theyashsawarkar/alankara), release, then `alankara sync`. */
/* Alaṅkāra core: what every component shares. One frame clock, the gliding lens and the page glide.
   Framework-free and dependency-free. It runs as a plain script and inside an ES module alike (strict mode, no
   `this`, no `export`): it fills globalThis.Alankara once, however many components bring it along. */
(function (G) {
  "use strict";
  const A = (G.Alankara = G.Alankara || {});
  if (A.core) return;
  A.core = true;
  A.version = "0.1.1";

  const mq = (q) => typeof matchMedia === "function" && matchMedia(q).matches;
  /* Reduced motion: the reader's setting, or the site's own switch (<html data-ak-motion="reduce">) */
  A.still = () => (typeof document !== "undefined" && document.documentElement.dataset.akMotion === "reduce") || mq("(prefers-reduced-motion: reduce)");

  /* A frame that always comes: the next animation frame, or 40 ms at the latest (some views pause animation frames).
     Anything that must happen (a capsule arriving, a page glide) runs on it, never on requestAnimationFrame alone. */
  A.frame = (fn) => {
    let done = false;
    const go = () => { if (!done) { done = true; fn(performance.now()); } };
    requestAnimationFrame(go); setTimeout(go, 40);
  };

  /* The gliding lens: tinted glass that travels to the item under the pointer, in its colour, and fits it (and its
     name, as it opens). A critically damped spring moves it in fixed 1/120 s steps (the same glide at any frame rate;
     it bends toward a new item instead of restarting) and it stretches a little along its path, like a drop. Items open
     only on real pointer movement (host.js-hot, item.hot): an item sliding under a still pointer changes nothing.
     Only for a fine pointer that can hover, and never with reduced motion. */
  A.glide = function glide(host, items, { pill = (el) => el, colour = () => "#f4f4f2" } = {}) {
    if (!host || !items.length || !mq("(hover:hover) and (pointer:fine)") || A.still()) return null;
    const lens = document.createElement("span"); lens.className = "glide-lens"; lens.setAttribute("aria-hidden", "true"); host.append(lens);   // last, so nth-child colours stay
    const W = 2 * Math.PI;   // settles in about a second
    const at = (el) => { const h = host.getBoundingClientRect(), r = pill(el).getBoundingClientRect();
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
      const settled = !cur || Object.values(v).every((x) => Math.abs(x) < 0.5);
      raf = live || !settled ? requestAnimationFrame(step) : 0;
    };
    host.classList.add("js-hot");
    const pick = (el) => {
      clearTimeout(idle);
      if (!cur) { p = at(el); v = { x: 0, y: 0, w: 0, h: 0 };
        lens.style.transition = "none"; lens.style.setProperty("--lc", colour(el)); void lens.offsetWidth; lens.style.transition = ""; }
      cur = el; live = true; host.classList.add("gliding"); lens.style.setProperty("--lc", colour(el));
      if (!raf) { last = 0; raf = requestAnimationFrame(step); }
      items.forEach((i) => i.classList.toggle("hot", i === el));
    };
    host.addEventListener("pointermove", (e) => { const el = items.find((i) => i.contains(e.target)); if (el && (el !== cur || !host.classList.contains("gliding"))) pick(el); });
    host.addEventListener("pointerleave", () => { host.classList.remove("gliding"); items.forEach((i) => i.classList.remove("hot")); idle = setTimeout(() => { live = false; cur = null; }, 1100); });
    return lens;
  };

  /* Scrolling for you: slow in, slow out, paced by the distance (0.7 to 2.2 s). The reader's own wheel, touch or keys
     take over at once. With reduced motion it jumps. */
  let glideId = 0, gliding = false;
  A.stopGlide = () => { glideId++; gliding = false; };
  A.isGliding = () => gliding;
  if (typeof addEventListener === "function")
    ["wheel", "touchstart", "keydown", "pointerdown"].forEach((t) => addEventListener(t, (e) => {
      if (gliding && !(t === "pointerdown" && e.target.closest && e.target.closest("a,button"))) A.stopGlide(); }, { passive: true }));
  A.glideTo = function glideTo(y, done) {
    A.stopGlide();
    const from = scrollY, to = Math.max(0, Math.min(y, document.documentElement.scrollHeight - innerHeight)), d = to - from;
    if (A.still() || Math.abs(d) < 2) { scrollTo({ top: to, behavior: "instant" }); if (done) done(); return; }
    const dur = Math.min(2200, 700 + Math.sqrt(Math.abs(d)) * 22), t0 = performance.now(), mine = ++glideId;
    const ease = (t) => (t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2);
    gliding = true;
    const step = (now) => {
      if (mine !== glideId) return;
      const t = Math.min(1, (now - t0) / dur);
      scrollTo({ top: from + d * ease(t), behavior: "instant" });
      if (t < 1) A.frame(step); else { gliding = false; if (done) done(); }
    };
    A.frame(step);
  };
})(globalThis);

/* Alaṅkāra dock: the floating bottom navbar (theyashsawarkar.dev's, the reference for every site's dock).
   Needs core.js (the dist file carries it). Markup:

     <nav class="dock" aria-label="Pages">
       <a class="home on" href="/" aria-label="Site, home"><img src="logo.svg" alt="" width="34" height="34"></a>
       <div class="tabs">
         <a href="#tour"><svg class="ic" ...></svg><span class="lb">Tour</span></a> ...
       </div>
     </nav>

   const d = Alankara.dock(nav, { mode: "sections" | "pages", home: ".home", tabs: ".tabs a" });
   d.setCurrent(el)   the capsule travels to el (a tab, or the home link; null: nothing is current)
   d.itemFor(path)    the home link or tab whose href is that path (pages mode: for a router)
   d.refresh()        re-measure the names and the capsule after the tabs changed
*/
(function (G) {
  "use strict";
  const A = (G.Alankara = G.Alankara || {});
  if (A.dock) return;

  A.dock = function dock(nav, opts) {
    if (typeof nav === "string") nav = document.querySelector(nav);
    if (!nav) return null;
    if (nav.__alankaraDock) return nav.__alankaraDock;
    const o = Object.assign({ mode: "sections", home: ".home", tabs: ".tabs a", lens: true, spyAt: 0.4, offset: 32 }, opts || {});
    const $$ = (s, r) => Array.from((r || nav).querySelectorAll(s));
    const still = A.still();
    const homeEl = o.home ? nav.querySelector(o.home) : null;
    if (homeEl) homeEl.classList.add("ak-home");
    const tabsEl = nav.querySelector(".tabs");
    const realTabs = () => $$(o.tabs).filter((a) => !a.closest(".pill-ink"));
    const places = () => (homeEl ? [homeEl] : []).concat(realTabs());
    const measure = () => $$(".lb", tabsEl || nav).forEach((lb) => { if (!lb.closest(".pill-ink")) lb.style.setProperty("--lw", Math.ceil(lb.scrollWidth) + 1 + "px"); });

    // names open to exactly their width, so the whole slow-in, slow-out curve is seen
    measure();
    if (o.lens) A.glide(nav, places());

    /* The near-white capsule sits on the place you're on and travels to the next one, carrying a dark copy of the tab
       row (and of the logo) so whatever passes under it reads dark. Home is a place too: arriving there the capsule
       fades out (3x quicker than it travels) and Home wears its hover look instead; leaving Home it fades in on the
       way. It always travels from where it was; it never pops up somewhere. */
    let pillEl = null, pillInk = null, homeInk = null, at = null, vel = { x: 0, w: 0, o: 0 }, running = 0, last = 0, alive = 0, lastGoal = null;
    const current = () => realTabs().find((a) => a.classList.contains("on")) || (homeEl && homeEl.classList.contains("on") ? homeEl : null);
    const goal = () => {
      const el = current();
      if (!el) return lastGoal ? Object.assign({}, lastGoal, { o: 0 }) : null;
      const h = nav.getBoundingClientRect(), r = el.getBoundingClientRect();
      lastGoal = { x: r.left - h.left - nav.clientLeft, y: r.top - h.top - nav.clientTop, w: r.width, h: r.height, o: el === homeEl ? 0 : 1 };
      return lastGoal;
    };
    const draw = (g) => {
      pillEl.style.transform = `translate(${at.x.toFixed(2)}px,${g.y.toFixed(2)}px)`;
      pillEl.style.width = at.w.toFixed(2) + "px"; pillEl.style.height = g.h + "px";
      const h = nav.getBoundingClientRect();
      if (pillInk) { const t = tabsEl.getBoundingClientRect();
        pillInk.style.transform = `translate(${(t.left - h.left - nav.clientLeft - at.x).toFixed(2)}px,${(t.top - h.top - nav.clientTop - g.y).toFixed(2)}px)`; }
      if (homeInk) { const r = homeEl.getBoundingClientRect();
        homeInk.style.transform = `translate(${(r.left - h.left - nav.clientLeft - at.x).toFixed(2)}px,${(r.top - h.top - nav.clientTop - g.y).toFixed(2)}px)`; }
      pillEl.style.opacity = Math.max(0, Math.min(1, at.o)).toFixed(3);
    };
    const step = (now) => {
      let dt = Math.min(0.25, (now - (last || now)) / 1000); last = now;
      const g = goal(); if (!g) { running = 0; return; }
      if (!at) at = { x: g.x, w: g.w, o: g.o };
      const W = 2 * Math.PI, WO = 3 * W;
      while (dt > 0) { const s = Math.min(1 / 120, dt); dt -= s;
        for (const k of ["x", "w", "o"]) { const w = k === "o" ? WO : W; vel[k] += (w * w * (g[k] - at[k]) - 2 * w * vel[k]) * s; at[k] += vel[k] * s; } }
      const quiet = Math.abs(vel.x) < 0.3 && Math.abs(vel.w) < 0.3 && Math.abs(vel.o) < 0.01 && Math.abs(g.x - at.x) < 0.3 && Math.abs(g.w - at.w) < 0.3 && Math.abs(g.o - at.o) < 0.01;
      if (quiet) { at = { x: g.x, w: g.w, o: g.o }; vel = { x: 0, w: 0, o: 0 }; }   // land exactly: no faint capsule left on Home
      draw(g);
      running = now < alive || !quiet ? (A.frame(step), 1) : 0;
    };
    const kick = (ms) => { if (!pillEl) return; alive = performance.now() + (ms || 1400); if (!running) { last = 0; running = 1; A.frame(step); } };

    if (!still && tabsEl) {
      pillEl = document.createElement("span"); pillEl.className = "dock-pill"; pillEl.setAttribute("aria-hidden", "true");
      pillInk = tabsEl.cloneNode(true); pillInk.className = "tabs pill-ink"; pillInk.removeAttribute("id");
      $$("a", pillInk).forEach((a) => { a.removeAttribute("href"); a.removeAttribute("aria-current"); a.tabIndex = -1; });
      pillEl.append(pillInk);
      const copies = $$("a", pillInk);
      new MutationObserver(() => realTabs().forEach((a, i) => { if (copies[i]) copies[i].className = a.className; }))
        .observe(tabsEl, { subtree: true, attributes: true, attributeFilter: ["class"] });
      if (homeEl) {
        homeInk = homeEl.cloneNode(true); homeInk.classList.remove("on", "hot"); homeInk.classList.add("home-ink");
        ["href", "aria-label", "aria-current"].forEach((k) => homeInk.removeAttribute(k)); homeInk.tabIndex = -1;
        pillEl.append(homeInk);
      }
      // last in the nav, so a site's own nav.querySelector(".tabs"), (".home") or (".brand") still finds the real ones,
      // never the copies inside the capsule (it floats above them by its z-index, wherever it sits)
      nav.append(pillEl); nav.classList.add("js-pill");
      kick(600);
      nav.addEventListener("transitionrun", () => kick());
      addEventListener("resize", () => { at = null; kick(300); });
      if ("ResizeObserver" in G) new ResizeObserver(() => kick(600)).observe(nav);
      if (document.fonts) document.fonts.ready.then(() => { measure(); at = null; kick(300); });
    }

    const mark = (el) => {
      const value = o.mode === "pages" ? "page" : "true";
      places().forEach((t) => { const on = t === el; t.classList.toggle("on", on); on ? t.setAttribute("aria-current", value) : t.removeAttribute("aria-current"); });
    };
    const setCurrent = (el) => { mark(el || null); kick(); };
    const page = (p) => p.replace(/index\.html$/, "");
    const itemFor = (path) => places().find((t) => t.href && page(new URL(t.href, location.href).pathname) === page(path)) || null;

    /* One-page sites: the section on screen is current (the top of the page is Home). A click glides the page there
       and the capsule goes straight to the clicked tab; the scroll spy pauses while the page glides. */
    if (o.mode === "sections") {
      const tabs = realTabs().filter((a) => (a.getAttribute("href") || "").startsWith("#") || (a.hash && page(new URL(a.href, location.href).pathname) === page(location.pathname)));
      const secs = tabs.map((a) => ({ a, s: a.hash.length > 1 && document.getElementById(decodeURIComponent(a.hash.slice(1))) })).filter((x) => x.s);
      const spy = () => {
        if (A.isGliding()) return;   // while the page glides to the tab you chose, the capsule is already there
        const y = innerHeight * o.spyAt; let on = null;
        for (const x of secs) if (x.s.getBoundingClientRect().top < y) on = x.a;
        const want = on || homeEl;
        if (want !== current()) setCurrent(want); else kick();
      };
      if (secs.length) { addEventListener("scroll", spy, { passive: true }); spy(); }   // no sections here (a reading page): the markup says where you are
      $$("a[href*='#']").filter((a) => !a.closest(".dock-pill")).forEach((a) => a.addEventListener("click", (e) => {
        const u = new URL(a.href, location.href);
        if (page(u.pathname) !== page(location.pathname) || u.search !== location.search || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey || e.button) return;
        const t = u.hash.length > 1 && document.getElementById(decodeURIComponent(u.hash.slice(1)));
        if (!t && u.hash !== "#top") return;
        e.preventDefault();
        setCurrent(a === homeEl || !realTabs().includes(a) ? homeEl : a);
        const y = !t || u.hash === "#top" ? 0 : t.getBoundingClientRect().top + scrollY - (parseFloat(getComputedStyle(t).scrollMarginTop) || o.offset);
        A.glideTo(y, () => { history.replaceState(history.state, "", u.hash); spy(); });
      }));
    }

    const api = { el: nav, mode: o.mode, setCurrent, current, itemFor, refresh: () => { measure(); kick(600); } };
    nav.__alankaraDock = api;
    return api;
  };
})(globalThis);
