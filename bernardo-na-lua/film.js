// THE FILM: every frame is a pure function of t, timed by score.js.
(function () {
  const { U, G, Ch, Shots, Studio } = globalThis, S = globalThis.SCORE;
  const { clamp, lerp, ease } = U, { T, ev, BEAT } = S;
  const W = G.W, H = G.H, INK = '#2A2320', SUIT = '#26345E';
  const HERO = { outfit: 'suit', robe: SUIT, shirt: SUIT, collar: '#FBFAF5', noTie: true, skin: '#EDBC98', hair: '#2A1C17', hairStyle: 'short', facialHair: 'bigode', glasses: 'wayfarer', shoes: '#15131A', build: 'broad' };
  globalThis.CAST = { hero: HERO };
  const beat = (t) => Math.abs(Math.sin(Math.PI * S.clock.beatPos(t)));
  const talking = (who, t) => S.lines.some((l) => l.who === who && l.blips.some((b) => t >= b.t && t < b.t + 0.075));
  const hero = (ctx, o, t, twitch = 0) => Ch.person(ctx, { seed: 300, mouth: talking('hero', t) ? 'open' : 'smirk', ...o, style: { ...HERO, twitch, ...(o.style || {}) } });

  function say(ctx, t, who, cx, cy, tx, ty, size = 62) {
    const l = S.lines.find((q) => q.who === who && t >= q.t && t < q.end); if (!l) return;
    const k = ease.outBack(clamp((t - l.t) / 0.22), 2), lh = size * 1.18;
    const w = Math.max(...l.text.map((s) => G.measure(ctx, s, size))) + 90, h = l.text.length * lh + 56;
    ctx.save(); ctx.translate(cx, cy); ctx.scale(k, k);
    const ax = tx - cx, ay = ty - cy, sg = ay > 0 ? 1 : -1;
    const bx = clamp(ax * 0.35, -w / 2 + 80, w / 2 - 80);
    G.poly(ctx, [[bx - 30, sg * (h / 2 - 8)], [ax, ay], [bx + 30, sg * (h / 2 - 8)]], { fill: '#FFFFFF', lw: 5, seed: 41 });
    G.rrect(ctx, -w / 2, -h / 2, w, h, 40, { fill: '#FFFFFF', lw: 6, seed: 42 });
    ctx.fillStyle = '#FFFFFF'; ctx.fillRect(bx - 26, sg > 0 ? h / 2 - 18 : -h / 2 + 4, 52, 14);
    l.text.forEach((s, i) => G.text(ctx, s, 0, -h / 2 + 28 + lh * (i + 0.78), { size, align: 'center', color: INK }));
    ctx.restore();
  }
  function title(ctx, str, y, size, color, t, t0, rot = 0) {
    const k = ease.outBack(clamp((t - t0) / 0.25), 2.4); if (t < t0) return;
    ctx.save(); ctx.translate(490, y); ctx.rotate(rot); ctx.scale(k, k);
    G.text(ctx, str, 0, 0, { size, align: 'center', fam: 'Bungee', weight: 400, color, stroke: INK, strokeW: size * 0.13 }); ctx.restore();
  }

  // ---------- the Moon ----------
  function earth(ctx, x, y, r, disco = 0, t = 0) {
    G.ellipse(ctx, x, y, r, r, { fill: '#3E86C8', lw: 5, seed: 60 });
    ctx.save(); ctx.beginPath(); ctx.arc(x, y, r - 3, 0, 7); ctx.clip();
    const p = (a) => a.map(([u, v]) => [x + u * r, y + v * r]);
    G.poly(ctx, p([[-0.1, -0.75], [0.35, -0.8], [0.5, -0.45], [0.2, -0.3], [0, -0.4]]), { fill: '#79B36B', lw: 3, seed: 61, step: 14 });
    G.poly(ctx, p([[-0.05, -0.2], [0.4, -0.15], [0.6, 0.15], [0.35, 0.65], [0.15, 0.6], [0.1, 0.2], [-0.15, 0.05]]), { fill: '#79B36B', lw: 3, seed: 62, step: 14 });
    G.poly(ctx, p([[-1, -0.3], [-0.6, -0.1], [-0.5, 0.3], [-0.75, 0.7], [-1, 0.5]]), { fill: '#79B36B', lw: 3, seed: 63, step: 14 });
    if (disco) {
      for (let k = -4; k <= 4; k++) { ctx.strokeStyle = 'rgba(255,255,255,0.6)'; ctx.lineWidth = 3; ctx.beginPath(); ctx.moveTo(x - r, y + k * r / 4.5); ctx.lineTo(x + r, y + k * r / 4.5); ctx.stroke(); const q = Math.abs(Math.sin(((k + 4 + (t * 1.2) % 1) / 9) * Math.PI - Math.PI / 2)) * r; ctx.beginPath(); ctx.ellipse(x, y, q, r, 0, 0, 7); ctx.stroke(); }
    } else { ctx.fillStyle = 'rgba(10,12,40,0.35)'; ctx.beginPath(); ctx.arc(x, y, r, 0, 7); ctx.arc(x - r * 0.35, y - r * 0.2, r * 1.05, 0, 7, true); ctx.fill('evenodd'); }
    ctx.restore();
  }
  function moon(ctx, t, { gy = 1230, ex = 800, ey = 400, er = 120, disco = 0, noEarth = false } = {}) {
    const g = ctx.createLinearGradient(0, 0, 0, gy); g.addColorStop(0, '#0E1230'); g.addColorStop(1, '#2A2E5C');
    ctx.fillStyle = g; ctx.fillRect(-300, -300, W + 600, H + 600);
    for (let i = 0; i < 90; i++) { const r = 1.5 + G.rnd(i, 3) * 3; ctx.fillStyle = `rgba(255,250,225,${0.45 + 0.4 * Math.sin(t * 2 + i)})`; ctx.beginPath(); ctx.arc(-100 + G.rnd(i, 1) * (W + 200), -80 + G.rnd(i, 2) * (gy + 60), r, 0, 7); ctx.fill(); }
    if (!noEarth) earth(ctx, ex, ey, er, disco, t);
    const pts = [[-300, H + 300], [-300, gy + 30]]; for (let i = 0; i <= 14; i++) pts.push([-100 + i * 92, gy + Math.sin(i * 1.7) * 26 - (i % 5 === 2 ? 34 : 0)]); pts.push([W + 300, gy + 20], [W + 300, H + 300]);
    G.poly(ctx, pts, { fill: '#C9C5BD', lw: 6, seed: 70, step: 40, hatch: { color: 'rgba(60,55,80,0.13)', gap: 14 } });
    [[150, 100, 110], [880, 150, 90], [560, 330, 150], [130, 480, 120], [930, 560, 140]].forEach(([x, y, r], i) => {
      G.ellipse(ctx, x, gy + y, r, r * 0.3, { fill: '#A5A19B', lw: 4, seed: 80 + i }); ctx.fillStyle = 'rgba(70,65,85,0.25)'; ctx.beginPath(); ctx.ellipse(x, gy + y - r * 0.05, r * 0.8, r * 0.18, 0, 0, 7); ctx.fill();
    });
  }
  function dust(ctx, x, y, a, seed, n = 14, sp = 420) {
    if (a < 0 || a > 1.6) return;
    ctx.save(); ctx.globalAlpha = clamp(1 - a / 1.6);
    for (let i = 0; i < n; i++) { const d = i % 2 ? 1 : -1, k = ease.outCubic(clamp(a / 1.4)); const r = 24 + G.rnd(i, seed) * 40 + a * 26; G.ellipse(ctx, x + d * (60 + G.rnd(i, seed + 1) * sp) * k, y - G.rnd(i, seed + 2) * 110 * k, r, r * 0.7, { fill: '#E4E0D6', lw: 3, seed: seed + i }); }
    ctx.restore();
  }
  // a generic lander; origin at the feet
  function lander(ctx, x, y, s, flame, t) {
    ctx.save(); ctx.translate(x, y); ctx.scale(s, s);
    if (flame) { const f = 90 + 40 * Math.sin(t * 40); G.poly(ctx, [[-50, -95], [50, -95], [0, f]], { fill: '#F2A33A', lw: 4, seed: 101, step: 16 }); G.poly(ctx, [[-25, -95], [25, -95], [0, f * 0.45]], { fill: '#FFF0B0', lw: 0, seed: 102, step: 12 }); }
    for (const d of [-1, 1]) { G.limb(ctx, [[d * 110, -190], [d * 180, -90], [d * 215, -10]], { color: '#D9A441', lw: 16, seed: 103 + d }); G.line(ctx, [[d * 90, -110], [d * 200, -50]], { lw: 8, color: INK, seed: 106 + d }); G.ellipse(ctx, d * 218, -4, 44, 13, { fill: '#B9B6B0', lw: 4, seed: 109 + d }); }
    G.poly(ctx, [[-45, -120], [45, -120], [62, -78], [-62, -78]], { fill: '#6A6672', lw: 4, seed: 112 });
    G.rrect(ctx, -150, -245, 300, 130, 14, { fill: '#E2AF48', lw: 5, seed: 113, hatch: { color: 'rgba(120,70,0,0.3)', gap: 10 } });
    G.poly(ctx, [[-120, -245], [-150, -330], [-105, -430], [105, -430], [150, -330], [120, -245]], { fill: '#D8D7DA', lw: 5, seed: 114, step: 26, hatch: { color: 'rgba(40,40,70,0.13)', gap: 10 } });
    for (const d of [-1, 1]) G.poly(ctx, [[d * 38, -395], [d * 95, -380], [d * 70, -335]], { fill: '#2B3355', lw: 4, seed: 115 + d, step: 14 });
    G.rrect(ctx, -38, -318, 76, 74, 8, { fill: '#4A4756', lw: 4, seed: 118 });
    G.line(ctx, [[60, -430], [85, -500]], { lw: 5, seed: 119 }); G.ellipse(ctx, 88, -508, 34, 14, { fill: '#F0EFEA', lw: 4, seed: 120 });
    for (const d of [-1, 1]) G.line(ctx, [[d * 24, -240], [d * 24, -14]], { lw: 7, seed: 121 + d });
    for (let k = 0; k < 6; k++) G.line(ctx, [[-24, -40 - k * 36], [24, -40 - k * 36]], { lw: 5, seed: 124 + k });
    ctx.restore();
  }
  // a made-up astronaut; origin at the feet
  function astro(ctx, { x, y, s = 1, rot = 0, L = [-120, -150], R = [120, -150], eyes = 'normal', look = 0, lift = 0, sx = 1, prop = null }) {
    ctx.save(); ctx.translate(x, y); ctx.scale(s * sx, s); ctx.rotate(rot);
    const w = '#F3F1EC', h = { color: 'rgba(60,60,110,0.13)', gap: 9 };
    ctx.fillStyle = 'rgba(20,10,30,0.25)'; ctx.beginPath(); ctx.ellipse(0, 4, 120, 16, 0, 0, 7); ctx.fill();
    G.rrect(ctx, -98, -345, 196, 190, 24, { fill: '#C9C8CE', lw: 5, seed: 130 });
    for (const d of [-1, 1]) { const f = -12 - (d * lift > 0 ? Math.abs(lift) : 0); G.limb(ctx, [[d * 42, -140], [d * 50, -80], [d * 52, f - 10]], { color: w, lw: 62, seed: 131 + d }); G.rrect(ctx, d * 54 - 44, f - 22, 88, 38, 14, { fill: '#8D8B98', lw: 5, seed: 134 + d }); }
    G.rrect(ctx, -88, -325, 176, 205, 46, { fill: w, lw: 5, seed: 137, hatch: h });
    G.rrect(ctx, -46, -255, 92, 64, 10, { fill: '#B9B8C2', lw: 4, seed: 138 });
    ['#E0503E', '#F2B84B', '#4FA36B'].forEach((c, i) => G.ellipse(ctx, -26 + i * 26, -236, 8, 8, { fill: c, lw: 2.5, seed: 139 + i }));
    G.ellipse(ctx, 0, -400, 98, 96, { fill: w, lw: 5.5, seed: 143, hatch: h });
    G.ellipse(ctx, look * 8, -396, 76, 66, { fill: '#6B4A2A', lw: 5, stroke: '#C98F2E', seed: 144 });
    for (const d of [-1, 1]) {
      const ex = d * 27 + look * 16, wide = eyes === 'wide';
      if (eyes === 'flat') { G.ellipse(ctx, ex, -394, 19, 18, { fill: '#FFF', lw: 3, seed: 146 + d }); G.poly(ctx, [[ex - 22, -416], [ex + 22, -416], [ex + 22, -396], [ex - 22, -396]], { fill: '#A8793F', lw: 3, seed: 156 + d }); } else G.ellipse(ctx, ex, -396, wide ? 23 : 17, wide ? 28 : 20, { fill: '#FFF', lw: 3, seed: 146 + d });
      ctx.fillStyle = INK; ctx.beginPath(); ctx.arc(ex + look * 6, eyes === 'flat' ? -387 : -394, wide ? 6 : 8, 0, 7); ctx.fill();
    }
    G.line(ctx, [[-52, -430], [-36, -446]], { lw: 7, color: 'rgba(255,255,255,0.7)', seed: 149 });
    if (prop) prop(ctx);
    for (const [d, P] of [[-1, L], [1, R]]) { const Sh = [d * 78, -285], E = [(Sh[0] + P[0]) / 2 + d * 30, (Sh[1] + P[1]) / 2 + 20]; G.limb(ctx, [Sh, E, P], { color: w, lw: 50, seed: 150 + d }); G.ellipse(ctx, P[0], P[1], 31, 30, { fill: '#8D8B98', lw: 4.5, seed: 153 + d }); }
    ctx.restore();
  }
  function chair(ctx, x, y, s) { // a white folding garden chair; origin = seat centre
    ctx.save(); ctx.translate(x, y); ctx.scale(s, s); const o = { color: '#F7F4EC', lw: 15 };
    for (const d of [-1, 1]) { G.limb(ctx, [[d * 105, -235], [d * 102, -100], [d * 98, 20]], { ...o, seed: 160 + d }); G.limb(ctx, [[d * 98, 20], [d * 20, 90], [-d * 88, 165]], { ...o, seed: 163 + d }); }
    for (const yy of [-225, -60]) G.limb(ctx, [[-105, yy], [105, yy]], { ...o, seed: 166 - yy });
    for (let k = -2; k <= 2; k++) G.limb(ctx, [[k * 36, -222], [k * 36, -62]], { ...o, lw: 11, seed: 170 + k });
    G.rrect(ctx, -112, 6, 224, 24, 6, { fill: '#F7F4EC', lw: 4, seed: 175 }); ctx.restore();
  }
  function shoeprint(ctx, x, y, r, s) { ctx.save(); ctx.translate(x, y); ctx.rotate(r); ctx.scale(s, s); G.ellipse(ctx, 0, -50, 44, 76, { fill: '#8F8B88', lw: 4, seed: 180 }); G.rrect(ctx, -32, 48, 64, 56, 22, { fill: '#8F8B88', lw: 4, seed: 181 }); ctx.restore(); }

  // ---------- shots ----------
  function descent(ctx, t) {
    const u = clamp(t / ev.land), landed = t >= ev.land, a = t - ev.land;
    moon(ctx, t, { ex: 150, ey: 620, er: 100 });
    const y = landed ? 1330 : lerp(1010, 1330, ease.inOutQuad(u));
    lander(ctx, 500, y, 1.2, !landed, t);
    if (!landed && u > 0.55) dust(ctx, 500, 1350, (u - 0.55) * 1.6, 200, 10);
    if (landed) dust(ctx, 500, 1350, a, 210, 20, 560);
    if (!landed) { title(ctx, 'LUA', 330, 170, '#F2B84B', t, 0.05); ctx.save(); ctx.globalAlpha = clamp((t - 0.5) * 3); G.text(ctx, '20 de julho de 1969', 490, 420, { size: 62, align: 'center', color: '#FFF', stroke: INK, strokeW: 8 }); ctx.restore(); }
    if (t >= T(2, 1)) { // down the ladder, a rung per beat
      const k = clamp((t - T(2, 1)) / (4 * BEAT)), st = Math.min(3, Math.floor(k * 4)), kk = clamp((st + ease.outCubic((k * 4) % 1)) / 4);
      astro(ctx, { x: 500, y: lerp(1070, 1310, k >= 1 ? 1 : kk), s: 0.72, L: t > T(3) ? [-150, -330] : [-60, -330], R: [60, -330 + Math.sin(t * 9) * 12], eyes: 'normal' });
      say(ctx, t, 'astro', 490, 560, 500, 830, 70);
    }
  }
  function boot(ctx, t) {
    const hit = t >= ev.scratch, u = clamp((t - ev.boot) / (ev.scratch - ev.boot - 0.05));
    ctx.fillStyle = '#C9C5BD'; ctx.fillRect(-200, -200, W + 400, H + 400);
    G.hatch(ctx, [0, 0, W, H], { color: 'rgba(60,55,80,0.12)', gap: 16, seed: 5 });
    [[120, 1500, 90], [930, 420, 100], [180, 360, 60]].forEach(([x, y, r], i) => G.ellipse(ctx, x, y, r, r * 0.5, { fill: '#A5A19B', lw: 4, seed: 190 + i }));
    if (hit) { // the shoe prints of someone who got here first
      ctx.fillStyle = '#F2B84B'; ctx.fillRect(-200, -200, W + 400, H + 400);
      G.rays(ctx, 540, 1000, { n: 26, r0: 200, r1: 1700, color: '#FFE3A0', lw: 26, seed: 3 });
      G.ellipse(ctx, 540, 1000, 460, 560, { fill: '#C9C5BD', lw: 8, seed: 194 });
      for (let k = 0; k < 3; k++) { shoeprint(ctx, 600 + k * 95, 1330 - k * 250, 0.3, 0.95); shoeprint(ctx, 440 + k * 95, 1240 - k * 250, 0.3, 0.95); }
    }
    const y = hit ? 700 : lerp(140, 900, ease.inOutQuad(u));
    ctx.save(); ctx.translate(hit ? 300 : 520, y); if (hit) ctx.rotate(0.12 + 0.02 * Math.sin(t * 34));
    if (!hit) { ctx.fillStyle = 'rgba(30,20,40,0.25)'; ctx.beginPath(); ctx.ellipse(20, 1010 - y + 190, 120 + 100 * u, 40 + 20 * u, 0, 0, 7); ctx.fill(); }
    const s = hit ? 0.75 : 1; ctx.scale(s, s);
    G.limb(ctx, [[-20, -1200], [-10, -500], [0, 0]], { color: '#F3F1EC', lw: 230, seed: 195 });
    G.rrect(ctx, -135, -60, 270, 70, 26, { fill: '#B9B8C2', lw: 7, seed: 196 });
    G.poly(ctx, [[-125, 5], [125, 5], [150, 90], [290, 130], [300, 210], [-135, 210]], { fill: '#E4E2DC', lw: 7, seed: 197, step: 30, hatch: { color: 'rgba(60,60,110,0.15)', gap: 11 } });
    for (let k = 0; k < 8; k++) G.rrect(ctx, -138 + k * 55, 206, 48, 34, 6, { fill: '#6A6672', lw: 5, seed: 198 + k }); ctx.restore();
    if (t >= T(5, 1.5)) title(ctx, '?', 420, 260, '#FFFFFF', t, T(5, 1.5), -0.12);
    if (t >= T(5, 2.5)) { ctx.save(); ctx.translate(190, 0); title(ctx, '!', 420, 260, '#E0503E', t, T(5, 2.5), 0.1); ctx.restore(); }
    if (!hit) { ctx.fillStyle = '#0B0B14'; const b = 200 * clamp(u * 6); ctx.fillRect(-200, -200, W + 400, 200 + b); ctx.fillRect(-200, H - b, W + 400, 400); }
  }
  function reveal(ctx, t) {
    moon(ctx, t, { ex: 790, ey: 760, er: 150 });
    chair(ctx, 480, 1330, 1.55);
    hero(ctx, { x: 480, y: 1340, s: 1.55, pose: 'sit', knee: [0, 0.5 * beat(t)], handR: t > T(6, 1) ? [128, -238 + Math.sin(t * 12) * 12] : [62, -6], handL: [-70, -6], headRot: 0.05 * Math.sin(t * 3), brows: 'up' }, t);
    dust(ctx, 480, 1590, t - ev.reveal, 220, 12, 380);
    say(ctx, t, 'hero', 490, 460, 470, 780, 76);
  }
  function breathe(ctx, t) {
    if (t < ev.bigode) {
      moon(ctx, t, { ex: 160, ey: 760, er: 90 });
      lander(ctx, 880, 1200, 0.7, false, t);
      hero(ctx, { x: 270, y: 1460, s: 1.25, pose: 'stand', crossArms: true, look: 0.5, brows: 'up' }, t);
      const j = Math.sin(t * 22) * 10;
      astro(ctx, { x: 710, y: 1470, s: 1.2, L: [-120, -440 + j], R: [120, -440 - j], eyes: 'wide', look: -0.6 });
      say(ctx, t, 'astro', 520, 500, 700, 830, 74);
    } else {
      const g = ctx.createLinearGradient(0, 0, 0, H); g.addColorStop(0, '#F2B84B'); g.addColorStop(1, '#E07A3F'); ctx.fillStyle = g; ctx.fillRect(-200, -200, W + 400, H + 400);
      G.rays(ctx, 500, 1020, { n: 30, r0: 320, r1: 1700, color: '#FFE3A0', lw: 20, seed: 7, spin: t * 0.3 });
      const tw = 11 * Math.max(0, Math.sin(t * 14));
      hero(ctx, { x: 500, y: 2790, s: 4.4, pose: 'stand', brows: 'up', handR: [50, -350 + Math.sin(t * 14) * 5], look: 0 }, t, tw);
      for (const d of [-1, 1]) for (let k = 0; k < 3; k++) { const p = (t * 1.3 + k / 3) % 1; ctx.save(); ctx.globalAlpha = 1 - p; G.line(ctx, [[500 + d * (470 - 120 * p), 1190 - 60 + k * 60], [500 + d * (390 - 120 * p), 1180 - 40 + k * 40]], { color: '#FFFFFF', lw: 11, seed: 230 + k + d }); ctx.restore(); }
      say(ctx, t, 'hero', 490, 480, 480, 660, 100);
    }
  }
  function dumbbell(ctx, x, y, r) {
    ctx.save(); ctx.translate(x, y); ctx.rotate(r); G.rrect(ctx, -230, -15, 460, 30, 10, { fill: '#B9B8C2', lw: 5, seed: 240 });
    for (const d of [-1, 1]) { G.rrect(ctx, d * 180 - 42, -105, 84, 210, 22, { fill: '#33313C', lw: 6, seed: 241 + d, hatch: { color: 'rgba(255,255,255,0.1)', gap: 9 } }); G.rrect(ctx, d * 250 - 30, -90, 60, 180, 18, { fill: '#4A4756', lw: 6, seed: 244 + d }); }
    G.rrect(ctx, -115, -50, 230, 112, 16, { fill: '#F2B84B', lw: 5, seed: 247 }); G.text(ctx, '500 kg', 0, 22, { size: 62, align: 'center', color: INK }); ctx.restore();
  }
  function gym(ctx, t) {
    moon(ctx, t, { ex: 840, ey: 640, er: 80 });
    const last = S.lifts.filter((q) => q <= t).pop() || ev.gym, a = (t - last) / (2 * BEAT), up = Math.sin(Math.PI * clamp(a)) ** 0.7;
    const hx = 400, hy = 1490, s = 1.4, hand = [138, lerp(-425, -455, up)];
    const px = hx + hand[0] * s, py = hy + hand[1] * s;
    dumbbell(ctx, px, py - 95 - 130 * up, 0.12 * Math.sin(t * 5));
    hero(ctx, { x: hx, y: hy, s, pose: 'stand', handR: hand, handL: [-112, -190], brows: 'up' }, t);
    astro(ctx, { x: 810, y: 1560, s: 0.85, L: [-60, -300], R: [60, -300], eyes: 'wide', look: -0.4 });
    say(ctx, t, 'hero', 400, 330, 255, 790, 62);
  }
  function flag(ctx, x, y, t, s = 1) { // the moustache flag
    ctx.save(); ctx.translate(x, y); ctx.scale(s, s); G.limb(ctx, [[0, 0], [0, -300], [0, -640]], { color: '#D9D7D2', lw: 14, seed: 250 });
    const p = []; for (let i = 0; i <= 10; i++) p.push([6 + i * 34, -635 + Math.sin(i * 0.7 + t * 4) * 9]); for (let i = 10; i >= 0; i--) p.push([6 + i * 34, -405 + Math.sin(i * 0.7 + t * 4) * 9]);
    G.poly(ctx, p, { fill: '#F2B84B', lw: 5, seed: 251, step: 24 });
    for (const d of [-1, 1]) G.poly(ctx, [[176 + d * 10, -582], [176 + d * 92, -588], [176 + d * 80, -530], [176 + d * 26, -526]], { fill: INK, lw: 5, seed: 252 + d }); G.line(ctx, [[160, -572], [192, -572]], { lw: 11, seed: 255 });
    G.poly(ctx, [[90, -455], [115, -485], [150, -500], [176, -488], [202, -500], [237, -485], [262, -455], [215, -462], [176, -470], [137, -462]], { fill: '#2A1C17', lw: 4, seed: 256, step: 12 }); ctx.restore();
  }
  function flagShot(ctx, t) {
    moon(ctx, t, { ex: 170, ey: 700, er: 85 });
    flag(ctx, 500, 1440, t, 1.05);
    hero(ctx, { x: 240, y: 1490, s: 1.2, pose: 'stand', handR: [205, -250], handL: [-108, -190], look: 0.5, brows: 'up' }, t);
    const k = ease.outCubic(clamp((t - ev.flag) / (2 * BEAT))), sad = t > T(12, 2);
    const w = k < 1 ? Math.sin(t * 14) * 24 : 0, x = lerp(1280, 800, k), droop = ease.outBounce(clamp((t - T(13, 2.5)) / 0.7));
    astro(ctx, { x, y: 1540 - Math.abs(w) * 0.6, s: 1.02, lift: w, L: [-70, -190], R: [105, -150], eyes: sad ? 'flat' : 'normal', look: sad ? -0.5 : -0.3,
      prop: (c) => { c.save(); c.translate(-70, -190); c.rotate(-0.12 - 0.75 * droop); G.limb(c, [[0, 170], [0, 0], [0, -330]], { color: '#D9D7D2', lw: 12, seed: 260 }); G.poly(c, [[5, -325], [-150, -325], [-150, -220], [5, -220]], { fill: '#FFFFFF', lw: 5, seed: 261, step: 22 }); G.text(c, 'NÓS!', -72, -255, { size: 52, align: 'center', color: '#3E6FB0' }); c.restore(); } });
    say(ctx, t, 'hero', 490, 420, 250, 880, 68);
  }
  function dance(ctx, t) {
    const q = S.clock.beatPos(t), col = ['#E8718D', '#F2B84B', '#58B7C9', '#8D6BC9'];
    moon(ctx, t, { noEarth: true });
    for (let i = 0; i < 8; i++) { const a = t * 0.5 + i * Math.PI / 4; ctx.save(); ctx.globalAlpha = 0.26; ctx.fillStyle = col[(i + Math.floor(q)) % 4]; ctx.beginPath(); ctx.moveTo(490, 680); ctx.lineTo(490 + Math.cos(a) * 1900, 680 + Math.sin(a) * 1900); ctx.lineTo(490 + Math.cos(a + 0.28) * 1900, 680 + Math.sin(a + 0.28) * 1900); ctx.fill(); ctx.restore(); }
    G.line(ctx, [[490, -50], [490, 560]], { lw: 5, color: '#D9D7D2', seed: 270 }); earth(ctx, 490, 680, 125, 1, t);
    const u = clamp((t - ev.dance) / (8 * BEAT)), x = lerp(790, 270, u);
    for (let k = 1; k < 4; k++) { ctx.save(); ctx.globalAlpha = 0.5 - k * 0.12; G.ellipse(ctx, x + k * 75, 1488, 34, 12, { fill: '#F0EDE4', lw: 3, seed: 272 + k }); ctx.restore(); }
    const pump = Math.sin(Math.PI * q);
    astro(ctx, { x: lerp(270, 800, ease.inOutQuad(u)), y: 1400 - beat(t) * 26, s: 0.95, rot: 0.1 * pump, lift: 34 * pump, L: [-140, pump > 0 ? -450 : -230], R: [140, pump > 0 ? -230 : -450], eyes: 'normal', look: pump * 0.4 });
    hero(ctx, { x, y: 1500, s: 1.3, rot: 0.11, pose: 'walk', walk: q / 2, handL: [-120, -210 - 40 * pump], handR: [52, -470 + Math.max(0, pump) * 14], look: 0.6, brows: 'up', mouth: 'grin' }, t);
    G.confetti(ctx, t, ev.dance, { n: 70, seed: 4 });
    title(ctx, 'O PRIMEIRO', 330, 84, '#FFFFFF', t, T(14, 0.5), -0.04); title(ctx, 'MOONWALK', 440, 122, '#F2B84B', t, T(14, 1), -0.04);
  }
  function paper(ctx, t) {
    const a = t - ev.photo;
    ctx.fillStyle = '#3E6FB0'; ctx.fillRect(-200, -200, W + 400, H + 400);
    G.rays(ctx, 540, 900, { n: 30, r0: 100, r1: 1700, color: '#5C8CCB', lw: 34, seed: 9, spin: a * 0.2 });
    const k = ease.outCubic(clamp(a / 0.75));
    ctx.save(); ctx.translate(510, 860); ctx.rotate(-0.05 + (1 - k) * -9); ctx.scale(lerp(0.15, 1, k), lerp(0.15, 1, k));
    G.rrect(ctx, -420, -610, 840, 1220, 6, { fill: '#F4EEDC', lw: 7, seed: 280 });
    G.text(ctx, 'O DIÁRIO DA LUA', 0, -515, { size: 76, align: 'center', fam: 'Bungee', weight: 400, color: INK });
    G.line(ctx, [[-385, -485], [385, -485]], { lw: 6, seed: 281 }); G.text(ctx, '21 de julho de 1969 · edição única', 0, -437, { size: 38, align: 'center', color: '#5A5048' }); G.line(ctx, [[-385, -415], [385, -415]], { lw: 3, seed: 282 });
    G.text(ctx, 'HOMEM CHEGA', 0, -315, { size: 98, align: 'center', fam: 'Bungee', weight: 400, color: INK }); G.text(ctx, 'À LUA', 0, -210, { size: 98, align: 'center', fam: 'Bungee', weight: 400, color: INK });
    ctx.save(); ctx.beginPath(); ctx.rect(-370, -165, 740, 510); ctx.clip(); ctx.translate(-370, -165); ctx.save(); ctx.scale(0.685, 0.685); ctx.translate(0, -780); moon(ctx, ev.photo, { ex: 540, ey: 930, er: 85 });
    flag(ctx, 500, 1420, ev.photo, 0.75); hero(ctx, { x: 290, y: 1490, s: 1.2, pose: 'stand', gesture: 'thumbsUp', brows: 'up', mouth: 'grin' }, 0); astro(ctx, { x: 820, y: 1490, s: 1.08, eyes: 'flat', look: -0.4 }); ctx.restore();
    ctx.fillStyle = 'rgba(150,120,70,0.16)'; ctx.fillRect(0, 0, 740, 510); ctx.restore(); G.rrect(ctx, -370, -165, 740, 510, 2, { lw: 6, seed: 283 });
    for (let c = 0; c < 2; c++) for (let r = 0; r < 3; r++) G.line(ctx, [[-370 + c * 385, 510 + r * 30], [-15 + c * 385 - (r === 2 ? 90 : 0), 510 + r * 30]], { lw: 5, color: '#B5AB97', seed: 284 + r + c * 4 });
    const b = clamp((t - T(17)) / 0.14);
    if (b > 0) { ctx.save(); ctx.translate(0, 420); ctx.rotate(-0.05); const z = lerp(2.6, 1, b); ctx.scale(z, z); ctx.globalAlpha = b; G.rrect(ctx, -390, -58, 780, 116, 12, { fill: '#E0503E', lw: 6, seed: 295 }); G.text(ctx, 'Bernardo já lá estava.', 0, 24, { size: 76, align: 'center', color: '#FFFFFF' }); ctx.restore(); }
    ctx.restore();
  }

  const film = Shots.film([
    { at: 0, draw: descent, cam: Shots.shake(24, ev.land, 5) },
    { at: ev.boot, draw: boot, in: 'cut', cam: Shots.shake(30, ev.scratch, 6) },
    { at: ev.reveal, draw: reveal, in: 'flash', cam: Shots.push(1, 1.05) },
    { at: ev.ask, draw: breathe, in: 'cut' },
    { at: ev.gym, draw: gym, in: 'whip' },
    { at: ev.flag, draw: flagShot, in: 'cut' },
    { at: ev.dance, draw: dance, in: 'cut' },
    { at: ev.photo, draw: paper, in: 'flash' },
  ]);
  Studio.film({ post: { vignette: 0.22, grain: 0.05, paper: 0.35 }, fadeOut: 0.6, draw(ctx, t) { film(ctx, t); } });
})();
