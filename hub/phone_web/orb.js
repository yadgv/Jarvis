// The PC Hikari orb (gui.py Orb.frame), drawn on a canvas: a sphere of dots that
// spins, swirls and ripples, silver standing by, green listening, amber thinking,
// blue speaking. Reads the state from data-state on #orbWrap.
(function () {
  var wrap = document.getElementById("orbWrap"), canvas = document.getElementById("orbCanvas");
  if (!wrap || !canvas) return;
  var ctx = canvas.getContext("2d");
  var SILVER = [205, 215, 225], N = 220;
  var STATES = {  // colour, spin, swirl, ripple (same numbers as gui.py)
    idle: [SILVER, 0.2, 0.0, 0.02], listening: [[120, 235, 170], 0.4, 0.0, 0.04],
    thinking: [[240, 185, 90], 1.4, 1.0, 0.05], speaking: [[120, 195, 255], 0.45, 0.0, 0.04],
    off: [[230, 95, 110], 0.03, 0.0, 0.0]
  };
  function mix(a, b, t) { return [a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t]; }
  function css(c, a) { return "rgba(" + (c[0] | 0) + "," + (c[1] | 0) + "," + (c[2] | 0) + "," + (a == null ? 1 : a) + ")"; }
  var pts = [], turns = [], golden = Math.PI * (3 - Math.sqrt(5));
  for (var i = 0; i < N; i++) {
    var y = 1 - 2 * (i + 0.5) / N, ring = Math.sqrt(1 - y * y), th = golden * i;
    pts.push([ring * Math.cos(th), y, ring * Math.sin(th), Math.random() * Math.PI * 2, 0.6 + Math.random() * 0.8]);
    turns.push(0);
  }
  var colour = SILVER, motion = [0.2, 0, 0.02], energy = 0, angle = 0, t0 = performance.now(), last = t0;
  var size = 0, dpr = 1;
  function fit() {
    dpr = window.devicePixelRatio || 1;
    size = canvas.clientWidth;
    canvas.width = canvas.height = Math.round(size * dpr);
  }
  window.addEventListener("resize", fit);
  fit();
  function frame(now) {
    requestAnimationFrame(frame);
    if (document.hidden) return;
    var st = STATES[wrap.getAttribute("data-state")] || STATES.idle;
    var dt = Math.min(0.1, Math.max(0.001, (now - last) / 1000)); last = now;
    var t = (now - t0) / 1000;
    function ease(rate) { return 1 - Math.exp(-rate * dt); }
    colour = mix(colour, st[0], ease(4));
    for (var k = 0; k < 3; k++) motion[k] += (st[k + 1] - motion[k]) * ease(3);
    var spin = motion[0], swirl = motion[1], ripple = motion[2];
    // No live mic level on the phone: a soft pulse while listening or speaking stands in for his voice.
    var state = wrap.getAttribute("data-state");
    var level = state === "speaking" ? 0.35 + 0.25 * Math.sin(t * 9) * Math.sin(t * 2.3)
      : state === "listening" ? 0.2 + 0.15 * Math.sin(t * 6) : 0;
    energy += (level - energy) * ease(level > energy ? 18 : 5);
    var step = spin * dt * (1 + energy);
    angle += step;
    var w = canvas.width, cx = w / 2, cy = w / 2, r = w * 0.26;
    var breathe = 1 + 0.02 * Math.sin(t * 1.3) + 0.1 * energy;
    ctx.clearRect(0, 0, w, w);
    var busy = state === "listening" || state === "thinking" || state === "speaking";
    // glow rings
    for (var g = 0; g < 2; g++) {
      var gr = r * breathe * (1.12 + 0.1 * g + 0.22 * energy + 0.015 * Math.sin(t * 2 + g));
      ctx.beginPath(); ctx.arc(cx, cy, gr, 0, Math.PI * 2);
      ctx.strokeStyle = css(mix([40, 46, 54], colour, (0.1 + 0.55 * energy) / (1 + g)));
      ctx.lineWidth = (g ? 1 : 2) * dpr; ctx.stroke();
    }
    // the thin ring: a 300 degree arc that turns while busy, closed when standing by
    var rr = r * 1.42, start = -(90 - angle * 180 / Math.PI * 1.5) * Math.PI / 180;
    ctx.beginPath(); ctx.arc(cx, cy, rr, start, start + (busy ? 300 : 359) * Math.PI / 180);
    ctx.strokeStyle = css(mix([95, 105, 115], colour, busy ? 0.75 : 0.3)); ctx.lineWidth = 1.5 * dpr; ctx.stroke();
    var ct = Math.cos(0.35), stl = Math.sin(0.35), amp = ripple + energy * 0.28;
    var dim = mix(colour, [70, 78, 86], 0.55), white = mix(colour, [255, 255, 255], 0.25);
    var scale = w / 128 / 2.2;  // dot size relative to the PC's 128 px orb
    for (var i2 = 0; i2 < N; i2++) {
      var p = pts[i2];
      turns[i2] += step * (1 + swirl * (p[4] - 1));
      var a = turns[i2] + swirl * p[1] * 1.5 * Math.sin(t * 0.7), ca = Math.cos(a), sa = Math.sin(a);
      var x2 = p[0] * ca - p[2] * sa, z2 = p[0] * sa + p[2] * ca;
      var y2 = p[1] * ct - z2 * stl, z3 = p[1] * stl + z2 * ct;
      var wob = 1 + amp * Math.sin(t * 3 * p[4] + p[3]) + amp * 0.5 * Math.sin(t * 7 + p[1] * 6);
      var depth = (z3 + 1) / 2, persp = 1 / (1.5 - 0.5 * depth);
      var px = cx + x2 * r * breathe * wob * persp, py = cy + y2 * r * breathe * wob * persp;
      var s = (0.5 + 1.2 * depth + 0.6 * energy * depth) * scale * dpr;
      ctx.beginPath(); ctx.arc(px, py, s, 0, Math.PI * 2);
      ctx.fillStyle = css(mix(dim, mix(colour, white, depth), 0.2 + 0.8 * depth)); ctx.fill();
    }
  }
  requestAnimationFrame(frame);
})();
