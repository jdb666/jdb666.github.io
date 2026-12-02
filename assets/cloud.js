/* Point clouds moved along optimal transport geodesics.
 *
 * Shapes and the exact discrete optimal transport assignments between them (quadratic
 * cost, uniform weights) are precomputed by tools/make_cloud.py into assets/cloud-data.js.
 * Moving every point in a straight line to its image is the displacement interpolation
 * (the W2 geodesic) between the two point clouds.
 */
(function () {
  "use strict";

  var D = window.CLOUD_DATA;
  var canvases = document.querySelectorAll("canvas[data-cloud]");
  if (!D || !canvases.length || !window.requestAnimationFrame) return;

  var N = D.n;
  var TAU = 2 * Math.PI;
  var reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)");
  var dark = window.matchMedia("(prefers-color-scheme: dark)");

  function u16(b64) {
    var bin = atob(b64), n = bin.length >> 1, out = new Uint16Array(n);
    for (var i = 0; i < n; i++) out[i] = bin.charCodeAt(2 * i) | (bin.charCodeAt(2 * i + 1) << 8);
    return out;
  }

  var shapes = {};
  Object.keys(D.shapes).forEach(function (name) {
    var q = u16(D.shapes[name]), f = new Float32Array(q.length);
    for (var i = 0; i < q.length; i++) f[i] = q[i] / 65535;
    shapes[name] = f;
  });

  // perms["a>b"][i] = index in shape b of the image of point i of shape a
  var perms = {};
  Object.keys(D.perms).forEach(function (key) {
    var ends = key.split(">"), p = u16(D.perms[key]), inv = new Uint16Array(N);
    for (var i = 0; i < N; i++) inv[p[i]] = i;
    perms[key] = p;
    perms[ends[1] + ">" + ends[0]] = inv;
  });

  function easeInOut(t) {
    return t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2;
  }

  function easeOut(t) {
    return 1 - Math.pow(1 - t, 3);
  }

  function Cloud(canvas, initial, burst) {
    var ctx = canvas.getContext("2d");
    var pos = new Float32Array(2 * N);
    var from = new Float32Array(2 * N);
    var to = new Float32Array(2 * N);
    var slot = new Uint16Array(N); // particle p sits on point slot[p] of the target shape
    var target = initial;
    var size = 0, dpr = 1, radius = 1.4, ink = "#000";
    var t0 = 0, duration = 0, ease = easeInOut, raf = 0;

    for (var p = 0; p < N; p++) slot[p] = p;
    to.set(shapes[initial]);
    pos.set(to);

    function draw() {
      if (!size) return;
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      ctx.clearRect(0, 0, size, size);
      ctx.fillStyle = ink;
      ctx.beginPath();
      for (var p = 0; p < N; p++) {
        var x = pos[2 * p] * size, y = pos[2 * p + 1] * size;
        ctx.moveTo(x + radius, y);
        ctx.arc(x, y, radius, 0, TAU);
      }
      ctx.fill();
    }

    function frame(now) {
      var t = Math.min(1, (now - t0) / duration), s = ease(t);
      for (var i = 0; i < 2 * N; i++) pos[i] = from[i] + (to[i] - from[i]) * s;
      draw();
      raf = t < 1 ? requestAnimationFrame(frame) : 0;
    }

    function animate(ms, easing) {
      if (reduceMotion.matches) {
        if (raf) cancelAnimationFrame(raf);
        raf = 0;
        pos.set(to);
        draw();
        return;
      }
      t0 = performance.now();
      duration = ms;
      ease = easing;
      if (!raf) raf = requestAnimationFrame(frame);
    }

    function go(name) {
      if (name === target || !shapes[name]) return;
      var perm = perms[target + ">" + name], T = shapes[name];
      from.set(pos); // start from wherever the points are, even mid-flight
      for (var p = 0; p < N; p++) {
        var j = perm[slot[p]];
        slot[p] = j;
        to[2 * p] = T[2 * j];
        to[2 * p + 1] = T[2 * j + 1];
      }
      target = name;
      animate(1100, easeInOut);
    }

    function resize() {
      var w = canvas.getBoundingClientRect().width;
      if (!w) return;
      size = w;
      dpr = Math.min(window.devicePixelRatio || 1, 3);
      canvas.width = Math.round(w * dpr);
      canvas.height = Math.round(w * dpr);
      radius = Math.max(1.05, w / 290);
      draw();
    }

    function readInk() {
      ink = getComputedStyle(canvas).color || ink;
      draw();
    }

    if (window.ResizeObserver) new ResizeObserver(resize).observe(canvas);
    else window.addEventListener("resize", resize);
    if (dark.addEventListener) dark.addEventListener("change", readInk);
    readInk();
    resize();

    if (burst && !reduceMotion.matches) {
      // Opening: the points start as a Dirac mass at the centre and spread out.
      for (var i = 0; i < 2 * N; i++) from[i] = 0.5;
      pos.set(from);
      draw();
      animate(1500, easeOut);
    }

    return {
      go: go,
      target: function () { return target; }
    };
  }

  canvases.forEach(function (canvas) {
    var rest = canvas.getAttribute("data-cloud");
    var cloud = Cloud(canvas, rest, canvas.hasAttribute("data-burst"));
    var ways = Array.prototype.slice.call(document.querySelectorAll("[data-shape]"));
    if (!canvas.hasAttribute("data-interactive") || !ways.length) return;

    var timer = 0;

    function show(name) {
      clearTimeout(timer);
      cloud.go(name);
      ways.forEach(function (w) {
        w.classList.toggle("is-active", w.getAttribute("data-shape") === name);
      });
    }

    function settle() {
      clearTimeout(timer);
      timer = setTimeout(function () { show(rest); }, 350);
    }

    ways.forEach(function (w) {
      var name = w.getAttribute("data-shape");
      w.addEventListener("pointerenter", function (e) {
        if (e.pointerType !== "touch") show(name);
      });
      w.addEventListener("pointerleave", function (e) {
        if (e.pointerType !== "touch" && document.activeElement !== w) settle();
      });
      w.addEventListener("focus", function () { show(name); });
      w.addEventListener("blur", settle);
    });

    // Clicking (or tapping) the points sends them to the next shape, among the words on the page.
    canvas.addEventListener("click", function () {
      var order = D.order.slice(1).concat(D.order[0]).filter(function (name) {
        return name === rest || ways.some(function (w) { return w.getAttribute("data-shape") === name; });
      });
      show(order[(order.indexOf(cloud.target()) + 1) % order.length]);
    });

    // Coming back with the browser's Back button: return to rest.
    window.addEventListener("pageshow", function (e) {
      if (e.persisted) show(rest);
    });
  });
})();
