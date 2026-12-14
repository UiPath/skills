// Genome diagrams: zoom, pan and click-to-highlight. Written once per genome, unchanged, as
// <genome folder>/resources/diagram-interact.js; every diagram's SVG loads it as its last element:
// <script href="../diagram-interact.js"/>. A process map's <svg> carries data-highlight="false": zoom and pan only.
// Opened on its own an SVG zooms on the wheel; inside the diagrams page, Ctrl + wheel zooms and the wheel scrolls the page.
(function () {
  var s = document.documentElement;
  if (s.tagName.toLowerCase() !== "svg") return;
  var highlight = s.getAttribute("data-highlight") !== "false"; // the process map: zoom and pan only
  var vb = s.getAttribute("viewBox");
  if (!vb) { var w = parseFloat(s.getAttribute("width")), h = parseFloat(s.getAttribute("height")); vb = "0 0 " + w + " " + h; s.setAttribute("viewBox", vb); }
  var home = vb.split(/[\s,]+/).map(Number), v = home.slice();
  s.setAttribute("width", "100%"); s.setAttribute("height", "100%");
  s.setAttribute("preserveAspectRatio", "xMidYMid meet");
  s.style.cursor = "grab"; s.style.background = "#0d1117";
  function set() { s.setAttribute("viewBox", v.join(" ")); }
  function toSvg(e) { var p = s.createSVGPoint(); p.x = e.clientX; p.y = e.clientY; return p.matrixTransform(s.getScreenCTM().inverse()); }
  var embedded = false; try { embedded = window.parent !== window; } catch (x) { embedded = true; }
  s.addEventListener("wheel", function (e) {
    if (embedded && !e.ctrlKey) return;
    e.preventDefault();
    var p = toSvg(e), k = Math.pow(1.0015, e.deltaY);
    var nw = Math.min(Math.max(v[2] * k, home[2] / 30), home[2] * 4), r = nw / v[2];
    v = [p.x - (p.x - v[0]) * r, p.y - (p.y - v[1]) * r, nw, v[3] * r]; set();
  }, { passive: false });
  var drag = null, moved = 0, downAt = null;
  s.addEventListener("mousedown", function (e) { drag = toSvg(e); downAt = [e.clientX, e.clientY]; moved = 0; s.style.cursor = "grabbing"; });
  window.addEventListener("mousemove", function (e) {
    if (!drag) return;
    moved = Math.max(moved, Math.abs(e.clientX - downAt[0]) + Math.abs(e.clientY - downAt[1]));
    var p = toSvg(e); v[0] -= p.x - drag.x; v[1] -= p.y - drag.y; set();
  });
  window.addEventListener("mouseup", function (e) {
    var wasClick = drag && moved < 4; drag = null; s.style.cursor = "grab";
    if (wasClick && highlight) pick(e);
  });
  s.addEventListener("dblclick", function () { v = home.slice(); set(); });
  if (!highlight) return;

  var style = document.createElementNS("http://www.w3.org/2000/svg", "style");
  style.textContent = "[data-node],[data-edge]{cursor:pointer;transition:opacity .15s}.hl-dim{opacity:.13}" +
    "[data-edge].hl-on>path:first-child{stroke:#58a6ff!important;stroke-width:2.6px!important}" +
    "[data-node].hl-on>rect,[data-node].hl-on>path{stroke:#58a6ff!important;stroke-width:2.6px!important}";
  s.appendChild(style);
  var edges = [].slice.call(s.querySelectorAll("[data-edge]"));
  var nodes = [].slice.call(s.querySelectorAll("[data-node]"));
  function clear() { edges.concat(nodes).forEach(function (el) { el.classList.remove("hl-on", "hl-dim"); }); }
  function show(nodeSet, edgeSet) {
    nodes.forEach(function (el) { var on = nodeSet[el.getAttribute("data-node")]; el.classList.toggle("hl-on", !!on); el.classList.toggle("hl-dim", !on); });
    edges.forEach(function (el) { var on = edgeSet[el.getAttribute("data-edge")]; el.classList.toggle("hl-on", !!on); el.classList.toggle("hl-dim", !on); });
  }
  var links = {};
  edges.forEach(function (el) { links[el.getAttribute("data-edge")] = [el.getAttribute("data-from"), el.getAttribute("data-to")]; });
  function around(id, chain) {
    var ns = {}, es = {}; ns[id] = 1;
    if (!chain) {
      Object.keys(links).forEach(function (k) { var l = links[k]; if (l[0] === id || l[1] === id) { es[k] = 1; ns[l[0]] = 1; ns[l[1]] = 1; } });
      return [ns, es];
    }
    [0, 1].forEach(function (dir) { // 0: downstream, 1: upstream
      var todo = [id], seen = {}; seen[id] = 1;
      while (todo.length) {
        var cur = todo.pop();
        Object.keys(links).forEach(function (k) {
          var l = links[k], from = l[dir], to = l[1 - dir];
          if (from === cur) { es[k] = 1; ns[to] = 1; if (!seen[to]) { seen[to] = 1; todo.push(to); } }
        });
      }
    });
    return [ns, es];
  }
  function pick(e) {
    var t = e.target, el = t.closest ? t.closest("[data-edge],[data-node]") : null;
    if (!el) { clear(); return; }
    if (el.hasAttribute("data-edge")) {
      var k = el.getAttribute("data-edge"), l = links[k], ns = {}, es = {};
      ns[l[0]] = 1; ns[l[1]] = 1; es[k] = 1; show(ns, es);
    } else {
      var r = around(el.getAttribute("data-node"), e.shiftKey); show(r[0], r[1]);
    }
  }
})();
