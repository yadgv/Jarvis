// Hikari phone app: one bottom tab bar on every page (talk / history / stats / camera), like a real iPhone app.
// Replaces the old pill switch at the top, which made the header cramped. The talk tab shows a gold dot with
// the Actions count (from /widget) on the other pages; index.html sets it itself via window.hikariTabs.badge(n).
(function () {
  var TABS = [
    ["/", "talk", '<circle cx="12" cy="12" r="7"/><circle cx="12" cy="12" r="2.5"/>'],
    ["/history.html", "history", '<path d="M4 6h16M4 12h16M4 18h10"/>'],
    ["/stats.html", "stats", '<path d="M5 20V11M12 20V4M19 20v-6"/>'],
    ["/camera.html", "camera", '<rect x="3" y="7" width="18" height="13" rx="2"/><circle cx="12" cy="13.5" r="3.5"/><path d="M8.5 7l1.5-3h4l1.5 3"/>']
  ];
  var css = ".tabbar{position:fixed;left:0;right:0;bottom:0;z-index:15;display:flex;justify-content:center;" +
    "background:rgba(11,11,13,.96);border-top:1px solid #26242b;padding:0 0 env(safe-area-inset-bottom);" +
    "-webkit-backdrop-filter:blur(12px);backdrop-filter:blur(12px)}" +
    ".tabbar .in{display:flex;width:100%;max-width:640px}" +
    ".tabbar a{flex:1;display:flex;flex-direction:column;align-items:center;gap:2px;padding:7px 0 6px;color:#8c8995;" +
    "text-decoration:none;font:10px 'SF Mono',ui-monospace,Menlo,Consolas,monospace;letter-spacing:.04em;position:relative}" +
    ".tabbar a.on{color:#ecebf0}.tabbar a.on svg{stroke:#9b8ac4}" +
    ".tabbar svg{width:22px;height:22px;fill:none;stroke:currentColor;stroke-width:1.6;stroke-linecap:round;stroke-linejoin:round}" +
    ".tabbar b{position:absolute;top:3px;left:calc(50% + 6px);min-width:15px;height:15px;border-radius:8px;background:#ffc94d;" +
    "color:#000;font:600 10px/15px 'SF Mono',ui-monospace,monospace;text-align:center;padding:0 3px;display:none}" +
    ".tabbar b.has{display:block}" +
    "body.has-tabs{padding-bottom:calc(64px + env(safe-area-inset-bottom))}";
  var st = document.createElement("style");
  st.textContent = css;
  document.head.appendChild(st);

  var here = location.pathname === "/index.html" ? "/" : location.pathname;
  var nav = document.createElement("nav");
  nav.className = "tabbar";
  nav.setAttribute("aria-label", "Pages");
  var inner = '<div class="in">';
  TABS.forEach(function (t) {
    inner += '<a href="' + t[0] + '"' + (t[0] === here ? ' class="on" aria-current="page"' : "") + ">" +
      '<svg viewBox="0 0 24 24" aria-hidden="true">' + t[2] + "</svg>" + t[1] +
      (t[0] === "/" ? '<b id="tabBadge"></b>' : "") + "</a>";
  });
  nav.innerHTML = inner + "</div>";
  document.body.appendChild(nav);
  document.body.classList.add("has-tabs");

  function badge(n) {
    var b = document.getElementById("tabBadge");
    if (!b) return;
    b.textContent = n > 0 ? String(n) : "";
    b.classList.toggle("has", n > 0);
  }
  window.hikariTabs = { badge: badge };

  if (here !== "/") {  // other pages: one cheap /widget read for the Actions count
    var tok = "";
    try { tok = localStorage.getItem("hikari_phone_token") || ""; } catch (e) {}
    if (tok && window.fetch) {
      fetch("/widget", { headers: { Authorization: "Bearer " + tok } })
        .then(function (r) { return r.ok ? r.json() : {}; })
        .then(function (d) { badge(d.waiting || 0); })
        .catch(function () {});
    }
  }
})();
