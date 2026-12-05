/* ============================================================
   SHARPUNK - home variant A, "Living lattice"
   The home page's spiral lattice (field.js, data-centre mode) made
   reactive. Same lattice, same spiral, same single canvas and rAF loop.
   What is new:
   - every mark has a little state (an angle offset on a spring, and heat),
     so the field has weight: marks swing, overshoot and settle
   - the pointer combs the marks along its direction of travel, bulges the
     lattice around it and heats it; hot marks take their arm's spark colour
     (three arms: lime, pink, yellow) and cool back to violet behind it
   - a click or tap sends a ring through the lattice
   - leaving the hero winds the spiral tight and pulls the marks inward
   - with no pointer (touch, or the mouse parked elsewhere) a slow light
     wanders around the mark and the logo sends out a soft pulse
   Without data-centre (/web/, /games/) the canvas is fixed to the viewport
   and the marks follow a drifting noise field instead of a spiral; the
   pattern slides with the scroll, everything else is shared.
   Reduced motion, or the nav's pause button (html.still): one still frame.
   ============================================================ */
(function () {
  const cv = document.querySelector('canvas.field');
  if (!cv || !cv.getContext) return;
  const art = cv.dataset.centre ? document.querySelector(cv.dataset.centre) : null;
  const drifts = !art;
  const ctx = cv.getContext('2d');
  const isStill = () => matchMedia('(prefers-reduced-motion: reduce)').matches || document.documentElement.classList.contains('still');

  const VIOLET = [155, 123, 255];
  const SPARKS = [[162, 213, 65], [247, 105, 173], [224, 243, 105]];   /* lime, pink, yellow: one per arm */
  /* [spark, x speed, y speed, x phase, y phase] */
  const BLOBS = [[0, .9, .7, 0, 1.3], [1, .75, 1.05, 2.1, 4.0], [2, 1.1, .8, 4.2, 2.6], [0, .65, .95, 3.4, 5.5], [1, 1.0, .6, 5.3, .4], [2, .8, 1.15, 1.2, 3.3]];
  const GAP    = 18;      /* lattice spacing: small and tight */
  const SWAY   = .38;     /* radians the spiral winds and unwinds by at rest */
  const ARMS   = 3;
  const TIGHT  = 3.0;     /* how fast the arms curl inward */
  const WOBBLE = .05;
  const REACH  = 150;     /* px: how far the pointer is felt */
  const LEAN   = .045;    /* torque: marks fan out around a resting pointer */
  const COMB   = .13;     /* torque: marks align with a moving pointer */
  const BULGE  = 9;       /* px the lattice is pushed off the pointer */
  const KICK   = .16;     /* torque inside a ripple's ring */
  const RING   = 44;      /* px: half-width of a ripple's ring */
  const SPEED  = .62;     /* px per ms a ripple travels */
  const SPRING = .06, DAMP = .86, COOL = .955;   /* per 60fps frame */
  const TAU = Math.PI * 2;

  let w = 0, h = 0, cx = 0, cy = 0, docTop = 0, docLeft = 0, diag = 0;
  let n = 0, off, vel, heat;
  let raf = 0, t = 0, last = 0, busy = true, visible = false;
  /* pointer: raw viewport coords off the event, eased canvas coords, weight */
  let cX = 0, cY = 0, seen = 0;
  let ptX = 0, ptY = 0, toX = 0, toY = 0, ptW = 0, toW = 0, pvx = 0, pvy = 0;
  let ps = 0, pv = 0;                 /* eased scroll progress out of the hero, and its speed */
  let ripples = [], nextPulse = 0, gt = 0;

  const fx = (x, y, k) => Math.sin(x / w * 11 + k) + Math.sin(y / h * 13 - k * .7) + Math.sin((x / w + y / h) * 7 + k * .5);
  const fy = (x, y, k) => Math.cos(x / w * 9 - k * .6) + Math.cos(y / h * 12 + k * .8) + Math.cos((x / w - y / h) * 10 - k * .4);

  function size() {
    const r = cv.getBoundingClientRect();
    if (!r.width || !r.height) return false;
    w = r.width; h = r.height;
    docTop = r.top + scrollY; docLeft = r.left + scrollX;
    const dpr = Math.min(devicePixelRatio || 1, 1.5);   /* dim soft strokes: full retina buys nothing */
    cv.width = Math.round(w * dpr); cv.height = Math.round(h * dpr);
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.lineCap = 'round';
    /* the container, not the rotating logo: its bounding box breathes as it turns */
    if (art) {
      const a = art.getBoundingClientRect();
      cx = a.left - r.left + a.width / 2;
      cy = a.top - r.top + a.height / 2;
    } else { cx = w / 2; cy = h * .35; }
    diag = Math.hypot(Math.max(cx, w - cx), Math.max(cy, h - cy)) + RING * 2;
    const m = Math.ceil(w / GAP) * Math.ceil((h + GAP / 2) / GAP);
    if (m !== n) { n = m; off = new Float32Array(n); vel = new Float32Array(n); heat = new Float32Array(n); }
    return true;
  }

  function ripple(x, y, str, reveal) {
    if (ripples.length > 5) ripples.shift();
    ripples.push({ x, y, t0: performance.now(), str, reveal, max: reveal ? diag : Math.min(diag, 520 + str * 520) });
  }

  /* f: elapsed time in 60fps frames, so the springs behave the same at any refresh rate */
  function draw(now, f) {
    ctx.clearRect(0, 0, w, h);
    const LEN = GAP * .42, R2 = REACH * REACH;
    const sp0 = drifts ? 0 : ps, oy = drifts ? scrollY : 0;
    const wind = Math.sin(t) * SWAY + sp0 * 1.15;          /* leaving the hero turns the rings into spokes */
    const tight = TIGHT + sp0 * 4.5;                        /* and winds the arms tight */
    const spin = t * 1.2 + sp0 * 2.4;
    const lift = 1 + Math.sin(sp0 * Math.PI) * .7;
    const flash = Math.min(1, pv * 14);                    /* scroll speed lights the arms */
    const damp = Math.pow(DAMP, f), cool = Math.pow(COOL, f);
    const speed = Math.hypot(pvx, pvy), sp = Math.min(1, speed / 12), pa = Math.atan2(pvy, pvx);
    const far = Math.max(w, h) * .8;

    /* colour blobs: round gaussian patches drifting on slow Lissajous paths, two per spark colour; where they pass
       each other the colours meld, but each stays a circle */
    const T = now * .00032, BR = Math.max(170, Math.max(w, h) * .19), BI = 1 / (BR * BR);
    const blobs = BLOBS.map(b => [w * (.5 + .46 * Math.sin(T * b[1] + b[3])), h * (.5 + .46 * Math.cos(T * b[2] + b[4])), SPARKS[b[0]]]);

    /* ripples: current radius and strength, dropped once spent */
    ripples = ripples.filter(r => {
      r.rad = (now - r.t0) * SPEED;
      r.s = r.str * Math.max(0, 1 - r.rad / r.max);
      return r.rad < r.max;
    });

    let i = 0, lw = 0, energy = 0;
    for (let y = GAP / 2; y < h + GAP / 2; y += GAP) {
      const edge = drifts ? 1 : Math.min(1, (h - y) / 150 + .12);       /* the lattice thins out toward the next screen */
      for (let x = GAP / 2; x < w; x += GAP, i++) {
        let k, cur0;
        if (drifts) {
          /* ribbons along a noise field sampled in document space, so the pattern scrolls with the page */
          const dy = y + oy, s = fx(x, dy, t * 6);
          const band = Math.sin(s * 1.15 + t * 5) * .5 + .5;
          k = (.07 + .42 * band * band) * lift;
          cur0 = Math.atan2(fy(x, dy, t * 6), s) + fx(x, dy, t * 24) * WOBBLE;
        } else {
          const ax = x - cx, ay = y - cy;
          const r = Math.sqrt(ax * ax + ay * ay) || 1;
          const th = Math.atan2(ay, ax);
          const arm = Math.sin(ARMS * th - tight * Math.log(r) + spin) * .5 + .5;
          const fall = 1 - .55 * Math.min(1, r / far);
          k = (.06 + .46 * arm * arm) * fall * lift * edge;
          cur0 = th + Math.PI / 2 + wind + fx(x, y, t * 4) * WOBBLE;
        }
        let cur = cur0 + off[i];

        let tq = 0, hot = flash * k * 1.4, dx = 0, dy = 0;

        const px = x - ptX, py = y - ptY, pd2 = px * px + py * py;
        if (ptW > .002 && pd2 < R2 * 9) {
          const infl = Math.exp(-pd2 / R2) * ptW;
          const pd = Math.sqrt(pd2) || 1;
          tq += infl * LEAN * Math.sin(2 * (Math.atan2(py, px) - cur));
          tq += infl * sp * COMB * Math.sin(2 * (pa - cur));
          hot = Math.max(hot, infl * (.6 + .5 * sp));
          dx += px / pd * infl * BULGE; dy += py / pd * infl * BULGE;
        }

        let show = 1;
        for (let j = 0; j < ripples.length; j++) {
          const rp = ripples[j];
          const qx = x - rp.x, qy = y - rp.y, qd = Math.sqrt(qx * qx + qy * qy) || 1;
          const u = (qd - rp.rad) / RING;
          if (rp.reveal) show = Math.min(show, Math.max(0, Math.min(1, 1 - u)));
          if (u > 2.4 || u < -2.4) continue;
          const g = Math.exp(-u * u) * rp.s;
          tq += g * KICK * Math.sin(2 * (Math.atan2(qy, qx) - cur));
          hot = Math.max(hot, g);
          dx += qx / qd * g * 13; dy += qy / qd * g * 13;
        }

        /* the spring: torque in, pulled back to rest, lightly underdamped */
        let v = (vel[i] + (tq - SPRING * off[i]) * f) * damp;
        vel[i] = v;
        off[i] += v * f;
        cur = cur0 + off[i];
        const ht = heat[i] = Math.max(heat[i] * cool, hot);
        const e = ht + (v < 0 ? -v : v) * 8;
        if (e > energy) energy = e;

        if (show <= 0) continue;
        k *= show;

        const L = LEN * (1 + ht * .5);
        const ex = Math.cos(cur) * L, ey = Math.sin(cur) * L;
        const X = x + dx, Y = y + dy;
        /* tint from the blobs; heat (pointer, ripples, scroll) pushes a mark further into the colour it sits in */
        let sum = 0, sr = 0, sg = 0, sb = 0, n = .04;         /* a faint lavender floor: heat away from a blob tints light, never dark */
        for (let j = 0; j < blobs.length; j++) {
          const bx = X - blobs[j][0], by = Y - blobs[j][1], d2 = (bx * bx + by * by) * BI;
          if (d2 > 6) continue;
          const g = Math.exp(-d2), c = blobs[j][2];
          sum += g; sr += g * c[0]; sg += g * c[1]; sb += g * c[2];
        }
        sr = (sr + n * 196) / (sum + n); sg = (sg + n * 176) / (sum + n); sb = (sb + n * 255) / (sum + n);
        const patch = Math.min(1, sum * 1.5);
        const m = Math.min(1, patch * .9 + ht * 1.3), q = 1 - m;
        const a = Math.min(.95, k * (1 + ht + patch * .35) + ht * .6 * edge);
        ctx.strokeStyle = `rgba(${VIOLET[0] * q + sr * m | 0},${VIOLET[1] * q + sg * m | 0},${VIOLET[2] * q + sb * m | 0},${a})`;
        const nw = ht > .02 ? 1.2 + ht * .9 : 1.2;
        if (nw !== lw) ctx.lineWidth = lw = nw;
        ctx.beginPath(); ctx.moveTo(X - ex, Y - ey); ctx.lineTo(X + ex, Y + ey); ctx.stroke();
      }
    }
    return energy;
  }

  function frame(now) {
    raf = requestAnimationFrame(frame);
    const dt = now - last;
    /* calm field: 30fps is plenty. Anything moving: every frame. */
    if (!busy && dt < 32) return;
    last = now;
    const f = Math.min(3, dt / 16.667);
    t += Math.min(dt, 50) * .000048;        /* a full wind-and-unwind takes about two minutes */

    /* scroll: how far the hero has left, and how fast */
    const p = drifts ? scrollY / h : Math.max(0, Math.min(1, scrollY / h));
    const np = ps + (p - ps) * Math.min(1, .22 * f);
    pv += (Math.abs(np - ps) / f - pv) * .3;
    ps = np;

    /* pointer in canvas space. No layout read: the canvas sits at a fixed
       place in the document, measured in size(). */
    const x = drifts ? cX : cX - docLeft + scrollX, y = drifts ? cY : cY - docTop + scrollY;
    const real = seen && x >= 0 && y >= 0 && x <= w && y <= h;
    if (real) {
      if (toW !== 1) { toW = 1; if (ptW < .05) { ptX = x; ptY = y; } }
      toX = x; toY = y;
    } else {
      /* nobody is steering: a slow light circles the mark instead */
      gt += dt * .00042;
      toX = cx + Math.cos(gt) * Math.min(w * .44, 430) + Math.cos(gt * 2.3) * 40;
      toY = cy + Math.sin(gt * 1.3) * Math.min(h * .3, 250);
      toW = drifts ? .4 : ps > .5 ? 0 : .55;
    }
    const ease = Math.min(1, (real ? .2 : .05) * f);
    const ox = ptX, oy = ptY;
    ptX += (toX - ptX) * ease; ptY += (toY - ptY) * ease;
    pvx += ((ptX - ox) / f - pvx) * .35; pvy += ((ptY - oy) / f - pvy) * .35;
    ptW += (toW - ptW) * Math.min(1, .07 * f);

    /* the mark's own pulse, only when nothing else is going on */
    if (now > nextPulse) {
      nextPulse = now + 7000;
      if (!drifts && !ripples.length && ps < .2) ripple(cx, cy, .32);
    }

    const energy = draw(now, f);
    busy = ripples.length > 0 || energy > .015 || pv > .0004 || Math.abs(toW - ptW) > .02 || real;
  }

  const start = () => { if (!raf && visible && !document.hidden) { last = performance.now(); busy = true; raf = requestAnimationFrame(frame); } };
  const stop  = () => { if (raf) { cancelAnimationFrame(raf); raf = 0; } };

  function boot() {
    if (!size()) return;
    cv.style.opacity = '';
    addEventListener('stillchange', () => { if (isStill()) { stop(); ripples = []; draw(0, 0); } else start(); });
    if (isStill()) { draw(0, 0); }          /* texture, no motion */
    else ripple(cx, cy, .9, true);          /* the lattice blooms out of the mark: a ring that reveals what it passes */

    nextPulse = performance.now() + 9000;
    new IntersectionObserver(e => { visible = e[0].isIntersecting; visible && !isStill() ? start() : stop(); },
      { rootMargin: '-2px' }).observe(cv.parentElement);   /* -2px: parked exactly above the viewport still counts as touching */
    document.addEventListener('visibilitychange', () => document.hidden || isStill() ? stop() : start());

    /* On the document: the canvas is pointer-events: none so the page stays
       clickable, and events over the content bubble up here anyway. */
    addEventListener('pointermove', e => {
      if (e.pointerType === 'touch') return;      /* no hover to speak of */
      cX = e.clientX; cY = e.clientY; seen = performance.now();
    }, { passive: true });
    document.documentElement.addEventListener('pointerleave', () => { seen = 0; });
    addEventListener('pointerdown', e => {
      if (!raf) return;
      const x = drifts ? e.clientX : e.clientX - docLeft + scrollX, y = drifts ? e.clientY : e.clientY - docTop + scrollY;
      if (x >= 0 && y >= 0 && x <= w && y <= h) ripple(x, y, 1);
    }, { passive: true });
  }

  /* after first paint, like field.js: content first, decoration second */
  cv.style.opacity = '0';
  cv.style.transition = 'opacity .5s ease';
  if (typeof requestIdleCallback === 'function') requestIdleCallback(boot, { timeout: 1500 });
  else addEventListener('load', () => setTimeout(boot, 150), { once: true });

  let rz = 0;
  addEventListener('resize', () => {
    clearTimeout(rz);
    rz = setTimeout(() => { if (size() && isStill()) draw(0, 0); }, 200);
  });
})();
