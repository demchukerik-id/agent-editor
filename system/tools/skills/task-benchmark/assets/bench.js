// Screenshots on the benchmark page.
// Hover a "see screenshot" link: a popup next to the cursor. Click it (or Enter): full screen.
// Marks ({x,y,w,h,label} in pixels of the original image) are drawn as clay boxes, and everything outside them is dimmed,
// so the reader sees at once what to look at.
(function () {
  var NS = "http://www.w3.org/2000/svg";

  function figure(el) {
    var fig = document.createElement("div"), img = new Image(), w = +el.dataset.w, h = +el.dataset.h, marks = [];
    try { marks = JSON.parse(el.dataset.marks || "[]"); } catch (e) {}
    fig.className = "fig"; img.src = (window.IMG || {})[el.dataset.img] || ""; img.alt = el.dataset.cap || "screenshot"; fig.append(img);
    if (marks.length && w && h) {
      var svg = document.createElementNS(NS, "svg"), id = "m" + Math.random().toString(36).slice(2);
      svg.setAttribute("viewBox", "0 0 " + w + " " + h); svg.setAttribute("preserveAspectRatio", "none");
      var fs = Math.max(14, Math.round(w / 55)), defs = '<mask id="' + id + '"><rect width="' + w + '" height="' + h + '" fill="white"/>';
      var body = "";
      marks.forEach(function (m, i) {
        defs += '<rect x="' + m.x + '" y="' + m.y + '" width="' + m.w + '" height="' + m.h + '" rx="6" fill="black"/>';
        body += '<rect class="box" x="' + m.x + '" y="' + m.y + '" width="' + m.w + '" height="' + m.h + '" rx="6"/>';
        if (m.label) {
          // label above the box, else below it, else inside its top edge, so it is never cut off
          var tw = m.label.length * fs * 0.56 + fs, lh = fs * 1.45;
          var ty = m.y > lh + fs * 0.4 ? m.y - lh - fs * 0.25 : m.y + m.h + lh + fs * 0.4 < h ? m.y + m.h + fs * 0.25 : m.y + fs * 0.3;
          var tx = Math.max(0, Math.min(m.x, w - tw));
          body += '<rect class="tag" x="' + tx + '" y="' + ty + '" width="' + tw + '" height="' + lh + '" rx="' + fs * 0.3 + '"/>' +
            '<text x="' + (tx + fs / 2) + '" y="' + (ty + fs * 1.05) + '" font-size="' + fs + '"></text>';
        }
      });
      svg.innerHTML = "<defs>" + defs + '</mask></defs><rect class="dim" width="' + w + '" height="' + h + '" mask="url(#' + id + ')"/>' + body;
      var texts = svg.querySelectorAll("text"), k = 0;
      marks.forEach(function (m) { if (m.label) texts[k++].textContent = m.label; });  // textContent: labels are never HTML
      fig.append(svg);
    }
    return { fig: fig, img: img };
  }

  // hover popup
  var pop = document.createElement("div"), cap = document.createElement("em"), on = null, at = [0, 0];
  pop.id = "pop"; pop.hidden = true; document.body.append(pop);
  function place() {
    var x = at[0], y = at[1], w = pop.offsetWidth, h = pop.offsetHeight;
    pop.style.left = (x + 18 + w <= innerWidth - 8 ? x + 18 : Math.max(8, x - w - 18)) + "px";
    pop.style.top = Math.max(8, Math.min(y - h / 2, innerHeight - h - 8)) + "px";
  }
  function show(el, x, y) {
    on = el; at = [x, y]; var f = figure(el);
    cap.textContent = (el.dataset.cap ? el.dataset.cap + " · " : "") + "click to open full size";
    pop.replaceChildren(f.fig, cap); pop.hidden = false; place(); f.img.onload = place;
  }
  function hide() { on = null; pop.hidden = true; }

  // full-screen viewer
  var lb = document.createElement("div"); lb.id = "lb"; lb.hidden = true;
  lb.innerHTML = '<div class="bar"><span></span><button data-z>actual size</button><button data-x>close ✕</button></div><div class="stage"></div>';
  document.body.append(lb);
  var stage = lb.querySelector(".stage"), title = lb.querySelector(".bar span"), zb = lb.querySelector("[data-z]");
  function open(el) {
    hide(); var f = figure(el); stage.replaceChildren(f.fig); title.textContent = el.dataset.cap || "";
    lb.classList.remove("zoom"); zb.textContent = "actual size"; lb.hidden = false; document.body.style.overflow = "hidden";
  }
  function close() { lb.hidden = true; document.body.style.overflow = ""; }
  // actual size jumps to the first marked box, so a thin detail (a 2 px line) is readable at once
  zb.onclick = function () {
    var z = lb.classList.toggle("zoom"); zb.textContent = z ? "fit to screen" : "actual size";
    var box = z && stage.querySelector(".box"), img = stage.querySelector("img");
    if (box && img) {
      var k = img.clientWidth / img.naturalWidth, bx = +box.getAttribute("x") * k, by = +box.getAttribute("y") * k;
      stage.scrollTo(bx + box.getAttribute("width") * k / 2 - stage.clientWidth / 2, by + box.getAttribute("height") * k / 2 - stage.clientHeight / 2);
    }
  };
  lb.querySelector("[data-x]").onclick = close;
  stage.addEventListener("click", function (e) { if (e.target === stage) close(); });
  addEventListener("keydown", function (e) { if (e.key === "Escape" && !lb.hidden) close(); });

  // an inline picture (the project's hero screenshot) is drawn in place with its marks; it only needs the click
  document.querySelectorAll(".figi[data-img]").forEach(function (el) { el.append(figure(el).fig); });
  document.querySelectorAll(".pic[data-img]").forEach(function (el) {
    if (!el.classList.contains("figi")) el.addEventListener("mouseenter", function (e) { show(el, e.clientX, e.clientY); });
    el.addEventListener("mousemove", function (e) { if (on === el) { at = [e.clientX, e.clientY]; place(); } });
    el.addEventListener("mouseleave", hide);
    el.addEventListener("click", function () { open(el); });
    el.addEventListener("keydown", function (e) { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); open(el); } });
  });
  addEventListener("scroll", hide, { passive: true });
})();

// Whole-system view. SYS = {layers (top first), nodes {layer, x 0-3, y 0-2}, edges, opportunities}.
// The same data draws a flat 2D map (layers as bands) and a 3D stack (layers as floors, parts as blocks, drag to turn).
(function () {
  if (!window.SYS) return;
  var box = document.getElementById("sysview"), NS = "http://www.w3.org/2000/svg", S = window.SYS;
  var L = S.layers.map(function (l) { return l.id; }), byId = {}, ops = {};
  S.nodes.forEach(function (n) { byId[n.id] = n; });
  S.opportunities.forEach(function (o) { (ops[o.node] = ops[o.node] || []).push(o.id); });
  var tip = document.createElement("div"); tip.className = "systip"; tip.hidden = true; document.body.append(tip);
  function esc(t) { return String(t == null ? "" : t).replace(/[&<>"]/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]; }); }
  function hook(svg) {
    svg.querySelectorAll("[data-node]").forEach(function (g) {
      var n = byId[g.dataset.node];
      g.addEventListener("mousemove", function (e) {
        tip.innerHTML = "<b>" + esc(n.name) + "</b><span>" + esc(n.desc) + "</span><em>" + esc(n.fact) + "</em>" +
          (ops[n.id] ? "<i>Optimizations: " + ops[n.id].join(", ") + "</i>" : "");
        tip.hidden = false;
        tip.style.left = Math.min(e.clientX + 16, innerWidth - tip.offsetWidth - 8) + "px";
        tip.style.top = Math.min(e.clientY + 16, innerHeight - tip.offsetHeight - 8) + "px";
      });
      g.addEventListener("mouseleave", function () { tip.hidden = true; });
      g.addEventListener("click", function () {
        if (moved) return;  // the click that ends a drag is not a click on the part
        var o = ops[n.id] && document.getElementById(ops[n.id][0]); if (o) o.scrollIntoView({ block: "center" });
      });
    });
  }
  function badge(x, y, ids) {
    return ids ? '<g class="ob"><rect x="' + (x - 2) + '" y="' + (y - 11) + '" rx="9" width="' + (ids.join(" ").length * 7 + 14) +
      '" height="18"/><text x="' + (x + 5) + '" y="' + (y + 2) + '">' + ids.join(" ") + "</text></g>" : "";
  }

  function draw2d() {
    var rows = 1 + Math.max.apply(null, S.nodes.map(function (n) { return n.y; }));
    var W = 1000, band = 44 + rows * 50, top = 6, colW = (W - 24) / 4, H = top + band * L.length + 6, out = [], pos = {};
    S.layers.forEach(function (l, i) {
      var y0 = top + i * band;
      out.push('<rect class="band" x="0" y="' + y0 + '" width="' + W + '" height="' + (band - 8) + '" rx="10"/>' +
        '<text class="bandl" x="16" y="' + (y0 + 26) + '">' + esc(l.name) + "</text>");
    });
    S.nodes.forEach(function (n) {
      var i = L.indexOf(n.layer), x = 12 + n.x * colW + 14, y = top + i * band + 40 + n.y * 50, w = colW - 28, h = 34;
      pos[n.id] = { x: x, y: y, w: w, h: h, cx: x + w / 2, cy: y + h / 2 };
    });
    var seen = {};
    S.edges.forEach(function (e) {
      var a = pos[e.from], b = pos[e.to]; if (!a || !b) return;
      var x1 = a.cx, y1 = a.cy, x2 = b.cx, y2 = b.cy;
      if (Math.abs(y2 - y1) > 20) { y1 = y2 > y1 ? a.y + a.h : a.y; y2 = y2 > y1 ? b.y : b.y + b.h; } else { x1 = x2 > x1 ? a.x + a.w : a.x; x2 = x2 > x1 ? b.x : b.x + b.w; }
      var mx = (x1 + x2) / 2, my = (y1 + y2) / 2;
      // right-angle wires only (design rule): down/up to the middle, across, then down/up into the target
      var d = Math.abs(y2 - y1) > 20 ? "M" + x1 + "," + y1 + " V" + my + " H" + x2 + " V" + y2 : "M" + x1 + "," + y1 + " H" + mx + " V" + y2 + " H" + x2;
      out.push('<path class="edge" d="' + d + '" marker-end="url(#arr)"/>' +
        // label beside the arrow's last leg, just before it reaches the target: the space there is clear of other boxes
        // several arrows into one box stack their labels instead of printing on top of each other
        (e.label ? (function () { var k = (seen[e.to] = (seen[e.to] || 0) + 1) - 1, up = y2 > y1;
          return Math.abs(y2 - y1) > 20
            ? '<text class="el" text-anchor="start" x="' + (x2 + 5) + '" y="' + (y2 + (up ? -9 - 12 * k : 15 + 12 * k)) + '">' + esc(e.label) + "</text>"
            : '<text class="el" text-anchor="end" x="' + (x2 + (x2 > x1 ? -6 : 6)) + '" y="' + (y2 - 5 - 12 * k) + '">' + esc(e.label) + "</text>"; })() : ""));
    });
    S.nodes.forEach(function (n) {
      var p = pos[n.id];
      out.push('<g class="node k-' + esc(n.kind) + '" data-node="' + esc(n.id) + '"><rect x="' + p.x + '" y="' + p.y + '" width="' + p.w + '" height="' + p.h +
        '" rx="7"/><text x="' + p.cx + '" y="' + (p.cy + 4) + '">' + esc(n.name) + "</text>" + badge(p.x + p.w - 30, p.y, ops[n.id]) + "</g>");
    });
    box.innerHTML = '<svg viewBox="0 0 ' + W + " " + H + '" class="sys2d"><defs><marker id="arr" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto"><path d="M0,0L10,5L0,10z" class="arrh"/></marker></defs>' + out.join("") + "</svg>";
    hook(box.querySelector("svg"));
  }

  var ang = -0.6, tilt = 0.55;
  function draw3d() {
    var cw = 170, rd = 120, gap = 170, bw = 136, bd = 64, bh = 20, n3 = L.length, bb = [1e9, 1e9, -1e9, -1e9];
    function P(x, y, z) {  // world -> screen; grid centered on the origin, turned by ang, tilted by tilt
      var X = x - 1.5 * cw, Y = y - 1 * rd, c = Math.cos(ang), s = Math.sin(ang);
      var xr = X * c - Y * s, yr = X * s + Y * c;
      var sx = xr, sy = yr * Math.sin(tilt) - z * Math.cos(tilt);
      bb = [Math.min(bb[0], sx), Math.min(bb[1], sy), Math.max(bb[2], sx), Math.max(bb[3], sy)];  // fit the view to what is drawn
      return [sx, sy, yr];
    }
    function poly(pts, cls, extra) { return '<polygon class="' + cls + '" points="' + pts.map(function (p) { return p[0].toFixed(1) + "," + p[1].toFixed(1); }).join(" ") + '"' + (extra || "") + "/>"; }
    var items = [], names = [];
    S.layers.forEach(function (l, i) {
      var z = (n3 - 1 - i) * gap, m = 90;
      var c = [P(-m, -m, z), P(3 * cw + m, -m, z), P(3 * cw + m, 2 * rd + m, z), P(-m, 2 * rd + m, z)];
      var lc = c.reduce(function (a, b) { return b[0] < a[0] ? b : a; });  // the floor's left-most corner holds its name
      items.push({ z: z, d: -1e9, svg: poly(c, "floor") });
      names.push({ y: lc[1], t: l.name });
      S.nodes.filter(function (n) { return n.layer === l.id; }).forEach(function (n) {
        var x0 = n.x * cw - bw / 2, y0 = n.y * rd - bd / 2, x1 = x0 + bw, y1 = y0 + bd;
        var b = [[x0, y0], [x1, y0], [x1, y1], [x0, y1]], sides = [];
        for (var k = 0; k < 4; k++) {
          var p = b[k], q = b[(k + 1) % 4], f = [P(p[0], p[1], z), P(q[0], q[1], z), P(q[0], q[1], z + bh), P(p[0], p[1], z + bh)];
          sides.push({ d: (f[0][2] + f[1][2]) / 2, s: poly(f, "side k-" + esc(n.kind)) });
        }
        sides.sort(function (a, b2) { return a.d - b2.d; });
        var t = b.map(function (p) { return P(p[0], p[1], z + bh); }), ct = P(n.x * cw, n.y * rd, z + bh);
        items.push({ z: z, d: ct[2], id: n.id, svg: '<g class="node3 k-' + esc(n.kind) + '" data-node="' + esc(n.id) + '">' + sides.map(function (x) { return x.s; }).join("") +
          poly(t, "top") + '<text x="' + ct[0].toFixed(1) + '" y="' + (ct[1] + 4).toFixed(1) + '">' + esc(n.name) + "</text>" + badge(ct[0] + 30, ct[1] - 16, ops[n.id]) + "</g>", c: ct });
      });
    });
    var cen = {}; items.forEach(function (it) { if (it.id) cen[it.id] = it.c; });
    var lines = S.edges.map(function (e) { var a = cen[e.from], b = cen[e.to]; return a && b ? '<line class="edge3" x1="' + a[0] + '" y1="' + a[1] + '" x2="' + b[0] + '" y2="' + b[1] + '" marker-end="url(#arr3)"/>' : ""; }).join("");
    items.sort(function (a, b) { return a.z - b.z || a.d - b.d; });
    var pad = 30, lw = 190;  // a column on the left holds the floor names, clear of the blocks
    var labels = names.map(function (n) { return '<text class="bandl" x="' + (bb[0] - 14).toFixed(1) + '" y="' + (n.y + 5).toFixed(1) + '">' + esc(n.t) + "</text>"; }).join("");
    box.innerHTML = '<svg viewBox="' + (bb[0] - pad - lw).toFixed(0) + " " + (bb[1] - pad).toFixed(0) + " " + (bb[2] - bb[0] + 2 * pad + lw).toFixed(0) + " " + (bb[3] - bb[1] + 2 * pad).toFixed(0) +
      '" class="sys3d"><defs><marker id="arr3" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6" markerHeight="6" orient="auto"><path d="M0,0L10,5L0,10z" class="arrh"/></marker></defs>' +
      items.map(function (i) { return i.svg; }).join("") + lines + labels + "</svg>";
    var svg = box.querySelector("svg"); hook(svg);
  }

  // Turning the 3D view. Every move redraws the SVG, so the drag is tracked on the container, which stays.
  var drag = null, moved = false;
  box.addEventListener("pointerdown", function (e) {
    if (view !== "3d") return;
    drag = [e.clientX, e.clientY, ang, tilt]; moved = false;
    try { box.setPointerCapture(e.pointerId); } catch (_) {}
    e.preventDefault();
  });
  box.addEventListener("pointermove", function (e) {
    if (!drag) return;
    var dx = e.clientX - drag[0], dy = e.clientY - drag[1];
    if (Math.abs(dx) + Math.abs(dy) > 3) moved = true;
    ang = drag[2] + dx / 200; tilt = Math.max(0.25, Math.min(1.2, drag[3] + dy / 300)); draw3d(); tip.hidden = true;
  });
  function end() { drag = null; setTimeout(function () { moved = false; }, 0); }
  box.addEventListener("pointerup", end); box.addEventListener("pointercancel", end);
  document.querySelectorAll(".sysbar [data-turn]").forEach(function (b) {
    b.addEventListener("click", function () {
      var t = b.dataset.turn;
      if (t === "reset") { ang = -0.6; tilt = 0.55; } else if (t === "up") tilt = Math.min(1.2, tilt + 0.15);
      else if (t === "down") tilt = Math.max(0.25, tilt - 0.15); else ang += t === "left" ? -0.35 : 0.35;
      draw3d();
    });
  });

  var view = "2d";
  function draw() { tip.hidden = true; (view === "2d" ? draw2d : draw3d)(); }
  document.querySelectorAll(".sysbar [data-view]").forEach(function (b) {
    b.addEventListener("click", function () {
      view = b.dataset.view; document.querySelectorAll(".sysbar [data-view]").forEach(function (x) { x.classList.toggle("on", x === b); });
      document.querySelectorAll(".sysbar .turn").forEach(function (x) { x.hidden = view !== "3d"; }); draw();
    });
  });
  draw();
})();
