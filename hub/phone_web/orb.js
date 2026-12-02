// The PC Hikari orb (gui.py Orb.frame), drawn on a canvas: an Ultron-style
// shell of glowing dots and line fragments around a bright swirling core,
// inside thin broken HUD rings. Deep violet standing by, violet with gold sparks listening,
// magenta thinking (fast swirl, glitches), bright lavender speaking.
// Reads the state from data-state on #orbWrap. Colours match theme.py.
(function () {
  var wrap = document.getElementById("orbWrap"), canvas = document.getElementById("orbCanvas");
  if (!wrap || !canvas) return;
  var ctx = canvas.getContext("2d");
  function hex(h) { return [parseInt(h.substr(1, 2), 16), parseInt(h.substr(3, 2), 16), parseInt(h.substr(5, 2), 16)]; }
  var IDLE = hex("#9400d3"), HOT = hex("#f5e6ff"), GOLD = hex("#ffc94d"), EMBER = [24, 4, 40];
  var DOTS = 120, FRAGS = 44, RIM = 24;
  var STATES = {  // colour, spin, swirl, ripple (same numbers as gui.py)
    idle: [IDLE, 0.2, 0.0, 0.02], listening: [hex("#b44dff"), 0.4, 0.0, 0.04],
    thinking: [hex("#ff3df0"), 1.4, 1.0, 0.05], speaking: [hex("#e0b0ff"), 0.45, 0.0, 0.04],
    off: [hex("#a8203f"), 0.03, 0.0, 0.0]
  };
  function mix(a, b, t) { return [a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t]; }
  function css(c, a) { return "rgba(" + (c[0] | 0) + "," + (c[1] | 0) + "," + (c[2] | 0) + "," + (a == null ? 1 : a) + ")"; }
  var seed = 7;
  function rnd(a, b) { seed = (seed * 16807) % 2147483647; return a + (b - a) * (seed / 2147483647); }
  var pts = [], turns = [], golden = Math.PI * (3 - Math.sqrt(5)), i;
  for (i = 0; i < DOTS; i++) {
    var y = 1 - 2 * (i + 0.5) / DOTS, ring = Math.sqrt(1 - y * y), th = golden * i;
    pts.push([ring * Math.cos(th), y, ring * Math.sin(th), rnd(0, 6.283), rnd(0.6, 1.4)]);
    turns.push(0);
  }
  var frags = [];
  for (i = 0; i < FRAGS; i++) {
    var fy = rnd(-0.95, 0.95), fr = Math.sqrt(1 - fy * fy), ft = rnd(0, 6.283), radial = rnd(0, 1) < 0.3;
    frags.push([fr * Math.cos(ft), fy, fr * Math.sin(ft), radial, radial ? rnd(0.1, 0.22) : rnd(0.12, 0.35), rnd(0, 6.283), rnd(1.5, 4)]);
  }
  var rim = [];
  for (i = 0; i < RIM; i++) rim.push([rnd(0, 360), rnd(5, 24), rnd(0.93, 1.08), rnd(0, 1) < 0.66 ? 1 : -1, rnd(0, 6.283), rnd(1, 3.5), rnd(0, 1) < 0.66 ? 1 : 2]);
  var CORE = [[0.35, 0.55, 1.0], [1.15, 0.42, -1.6], [2.2, 0.3, 2.4]];
  var HUD = [[0, 84, 2], [112, 46, 1], [186, 118, 2]];
  var colour = IDLE, motion = [0.2, 0, 0.02], energy = 0, angle = 0, surge = 0, spark = 0, t0 = performance.now(), last = t0;
  var size = 0, dpr = 1, cx = 0, cy = 0;
  function fit() {
    dpr = window.devicePixelRatio || 1;
    size = canvas.clientWidth;
    canvas.width = canvas.height = Math.round(size * dpr);
  }
  window.addEventListener("resize", fit);
  fit();
  var CT = Math.cos(0.35), ST = Math.sin(0.35);
  function project(x, y, z, a, scale) {  // spin around the vertical axis, tip towards the viewer
    var ca = Math.cos(a), sa = Math.sin(a), x2 = x * ca - z * sa, z2 = x * sa + z * ca;
    var y2 = y * CT - z2 * ST, z3 = y * ST + z2 * CT, depth = (z3 + 1) / 2, p = scale / (1.5 - 0.5 * depth);
    return [cx + x2 * p, cy + y2 * p, depth];
  }
  function arc(r, startDeg, extentDeg) {  // Tk-style arc: degrees, counter-clockwise from 3 o'clock
    var s = -startDeg * Math.PI / 180;
    ctx.beginPath(); ctx.arc(cx, cy, r, s - extentDeg * Math.PI / 180, s);
  }
  function frame(now) {
    requestAnimationFrame(frame);
    if (document.hidden) return;
    var state = wrap.getAttribute("data-state");
    var st = STATES[state] || STATES.idle;
    var dt = Math.min(0.1, Math.max(0.001, (now - last) / 1000)); last = now;
    var t = (now - t0) / 1000;
    function ease(rate) { return 1 - Math.exp(-rate * dt); }
    colour = mix(colour, st[0], ease(4));
    for (var k = 0; k < 3; k++) motion[k] += (st[k + 1] - motion[k]) * ease(3);
    var spin = motion[0], swirl = motion[1], ripple = motion[2];
    // No live mic level on the phone: a soft pulse while listening or speaking stands in for his voice.
    var level = state === "speaking" ? 0.35 + 0.25 * Math.sin(t * 9) * Math.sin(t * 2.3)
      : state === "listening" ? 0.2 + 0.15 * Math.sin(t * 6) : 0;
    energy += (level - energy) * ease(level > energy ? 18 : 5);
    var step = spin * dt * (1 + energy);
    angle += step;
    surge += (Math.pow(Math.max(0, Math.sin(t * (0.9 + 1.6 * swirl))), 8) - surge) * ease(6);
    spark += ((state === "listening" ? 1 : 0) - spark) * ease(4);  // gold sparks while listening
    var w = canvas.width, r = w * 0.28, busy = state === "listening" || state === "thinking" || state === "speaking";
    cx = cy = w / 2;
    var breathe = 1 + 0.02 * Math.sin(t * 1.3) + 0.1 * energy, hot = mix(colour, HOT, 0.55 + 0.35 * Math.max(energy, surge));
    var deg = angle * 180 / Math.PI, j;
    ctx.clearRect(0, 0, w, w);
    ctx.globalCompositeOperation = "lighter";   // overlaps add up and glow
    ctx.lineCap = "round";
    // soft glow behind everything
    var grad = ctx.createRadialGradient(cx, cy, 0, cx, cy, r * 1.3);
    grad.addColorStop(0, css(hot, 0.35 + 0.3 * surge)); grad.addColorStop(0.25, css(colour, 0.12));
    grad.addColorStop(1, css(colour, 0));
    ctx.fillStyle = grad; ctx.fillRect(0, 0, w, w);
    // HUD frame: three broken arcs one way, four ticks the other
    ctx.strokeStyle = css(mix(EMBER, colour, busy ? 0.8 : 0.45));
    for (j = 0; j < 3; j++) { arc(r * 1.42, (HUD[j][0] - deg * 1.5) % 360, HUD[j][1]); ctx.lineWidth = HUD[j][2] * dpr; ctx.stroke(); }
    ctx.strokeStyle = css(mix(EMBER, colour, busy ? 0.6 : 0.3)); ctx.lineWidth = dpr;
    for (j = 0; j < 4; j++) { arc(r * 1.27, (j * 90 + deg * 3) % 360, 14); ctx.stroke(); }
    // the broken glowing rim
    var rimHot = mix(colour, HOT, 0.25 + 0.3 * energy), base = mix(colour, EMBER, 0.5);
    for (j = 0; j < RIM; j++) {
      var m = rim[j], flick = 0.5 + 0.5 * Math.sin(t * m[5] * 1.7 + m[4]);
      arc(r * breathe * m[2] * (1 + ripple * 0.6 * Math.sin(t * m[5] + m[4])), (m[0] + m[3] * deg * 0.8) % 360, m[1] * (0.6 + 0.4 * flick));
      ctx.strokeStyle = css(mix(base, rimHot, flick)); ctx.lineWidth = m[6] * dpr; ctx.stroke();
    }
    // core: gyro rings and the hot centre
    for (j = 0; j < 3; j++) {
      var tilt = CORE[j][0], sz = CORE[j][1], a0 = t * CORE[j][2] * (0.4 + spin) + tilt, ct = Math.cos(tilt), stt = Math.sin(tilt);
      ctx.beginPath();
      for (k = 0; k <= 24; k++) {
        var u = k * Math.PI / 12, x = Math.cos(u) * sz, z = Math.sin(u) * sz;
        var p = project(x, -z * stt, z * ct, a0, r * breathe * (1 + 0.15 * surge));
        if (k) ctx.lineTo(p[0], p[1]); else ctx.moveTo(p[0], p[1]);
      }
      ctx.strokeStyle = css(mix(colour, hot, 0.6), 0.9); ctx.lineWidth = (sz > 0.5 ? 2 : 1.2) * dpr; ctx.stroke();
    }
    var hr = r * (0.2 + 0.05 * energy + 0.06 * surge);
    ctx.beginPath(); ctx.arc(cx, cy, hr, 0, Math.PI * 2); ctx.strokeStyle = css(mix(colour, hot, 0.4), 0.8); ctx.lineWidth = 2 * dpr; ctx.stroke();
    var cr = r * (0.07 + 0.05 * energy + 0.05 * surge + 0.01 * Math.sin(t * 5));
    ctx.beginPath(); ctx.arc(cx, cy, cr, 0, Math.PI * 2); ctx.fillStyle = css(mix(hot, GOLD, spark * (0.35 + 0.35 * Math.sin(t * 4)))); ctx.fill();
    // shell dots
    var amp = ripple + energy * 0.28, dim = mix(colour, EMBER, 0.55), scale = r * breathe, dotScale = w / 128 / 1.6;
    for (i = 0; i < DOTS; i++) {
      var q = pts[i];
      turns[i] += step * (1 + swirl * (q[4] - 1));
      var a = turns[i] + swirl * q[1] * 1.5 * Math.sin(t * 0.7);
      var wob = 1 + amp * Math.sin(t * 3 * q[4] + q[3]) + amp * 0.5 * Math.sin(t * 7 + q[1] * 6);
      var pp = project(q[0], q[1], q[2], a, scale * wob), d = pp[2];
      ctx.beginPath(); ctx.arc(pp[0], pp[1], (0.55 + 1.2 * d + 0.6 * energy * d) * dotScale, 0, Math.PI * 2);
      var dc = mix(dim, mix(colour, HOT, 0.3 * d), 0.2 + 0.8 * d);
      if (spark && i % 7 === 0) dc = mix(dc, GOLD, spark * d * (0.55 + 0.45 * Math.sin(t * 5 + q[3])));
      ctx.fillStyle = css(dc); ctx.fill();
    }
    // shell fragments: flicker, and glitch outwards while he thinks
    var glitch = 0.01 + 0.12 * swirl, fa = angle * 1.2, fhot = mix(colour, HOT, 0.2);
    for (i = 0; i < FRAGS; i++) {
      var f = frags[i], out = 1 + (Math.random() < glitch ? 0.05 + Math.random() * 0.25 : 0);
      var p1 = project(f[0], f[1], f[2], fa, scale * out);
      var p2 = f[3] ? project(f[0], f[1], f[2], fa, scale * out * (1 + f[4])) : project(f[0], f[1], f[2], fa + f[4], scale * out);
      var fl = 0.55 + 0.45 * Math.sin(t * f[6] + f[5]);
      ctx.beginPath(); ctx.moveTo(p1[0], p1[1]); ctx.lineTo(p2[0], p2[1]);
      var fc = mix(dim, fhot, p1[2] * fl);
      if (spark && i % 5 === 0) fc = mix(fc, GOLD, spark * p1[2] * fl);
      ctx.strokeStyle = css(fc); ctx.lineWidth = (p1[2] > 0.75 ? 2 : 1) * dpr; ctx.stroke();
    }
    ctx.globalCompositeOperation = "source-over";
  }
  requestAnimationFrame(frame);
})();
