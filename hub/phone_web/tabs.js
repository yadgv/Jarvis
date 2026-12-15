// Hikari phone app: one bottom tab bar for every page (talk / history / stats / camera).
// Moved off the top on Dec 15 because the header got cramped. Drop <nav id="tabbar"></nav> where it
// should go (or nothing: it's added at the end of <body>) and load this script.
(function () {
  var tabs = [
    ["/", "talk", '<path d="M4 5h16v11H9l-5 4z"/>'],
    ["/history.html", "history", '<circle cx="12" cy="12" r="8"/><path d="M12 8v4l3 2"/>'],
    ["/stats.html", "stats", '<path d="M5 19V11M12 19V5M19 19v-6"/>'],
    ["/camera.html", "camera", '<path d="M4 8h3l2-2h6l2 2h3v11H4z"/><circle cx="12" cy="13" r="3.2"/>']
  ];
  var css = ".tabbar{display:flex;justify-content:space-around;flex-shrink:0;border-top:1px solid #26242b;" +
    "background:rgba(11,11,13,.94);-webkit-backdrop-filter:blur(12px);backdrop-filter:blur(12px);z-index:20;" +
    "padding:6px 0 calc(4px + env(safe-area-inset-bottom))}" +
    "body>.tabbar{position:fixed;left:0;right:0;bottom:0}" +
    ".tabbar a{flex:1;display:flex;flex-direction:column;align-items:center;gap:2px;padding:4px 0;color:#8c8995;" +
    "text-decoration:none;font:10px 'SF Mono',ui-monospace,Menlo,Consolas,monospace;letter-spacing:.04em}" +
    ".tabbar a.on{color:#ecebf0}.tabbar a.on svg{stroke:#9b8ac4}.tabbar a:active{transform:scale(.94)}" +
    ".tabbar svg{width:22px;height:22px;fill:none;stroke:currentColor;stroke-width:1.6;stroke-linecap:round;stroke-linejoin:round}";
  var st = document.createElement("style"); st.textContent = css; document.head.appendChild(st);
  var here = location.pathname === "/index.html" ? "/" : location.pathname;
  var nav = document.getElementById("tabbar");
  if (!nav) { nav = document.createElement("nav"); nav.id = "tabbar"; document.body.appendChild(nav); }
  nav.className = "tabbar";
  nav.setAttribute("aria-label", "Pages");
  nav.innerHTML = tabs.map(function (t) {
    var on = t[0] === here;
    return '<a href="' + t[0] + '"' + (on ? ' class="on" aria-current="page"' : "") + '>' +
      '<svg viewBox="0 0 24 24" aria-hidden="true">' + t[2] + "</svg><span>" + t[1] + "</span></a>";
  }).join("");
})();
