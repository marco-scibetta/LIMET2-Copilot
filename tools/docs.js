(function () {
  "use strict";
  var body = document.body;
  var lang = body.dataset.lang;

  // Copy buttons
  document.querySelectorAll(".code .copy").forEach(function (btn) {
    var label = btn.textContent;
    btn.addEventListener("click", function () {
      var text = btn.parentNode.querySelector("code").textContent;
      var done = function () {
        btn.textContent = btn.dataset.copied;
        setTimeout(function () { btn.textContent = label; }, 1500);
      };
      if (navigator.clipboard && window.isSecureContext) {
        navigator.clipboard.writeText(text).then(done);
      } else {
        var ta = document.createElement("textarea");
        ta.value = text;
        document.body.appendChild(ta);
        ta.select();
        try { document.execCommand("copy"); done(); } catch (e) { /* no clipboard */ }
        document.body.removeChild(ta);
      }
    });
  });

  // OS tabs, kept in sync across groups and remembered
  function selectTab(name) {
    document.querySelectorAll(".tabs").forEach(function (group) {
      var found = group.querySelector('.tab-list [data-tab="' + name + '"]');
      if (!found) return;
      group.querySelectorAll(".tab-list button").forEach(function (b) {
        b.setAttribute("aria-selected", String(b.dataset.tab === name));
      });
      group.querySelectorAll(".tab-panel").forEach(function (p) { p.hidden = p.dataset.tab !== name; });
    });
  }
  document.querySelectorAll(".tab-list button").forEach(function (btn) {
    btn.addEventListener("click", function () {
      selectTab(btn.dataset.tab);
      try { localStorage.setItem("limet-docs-tab", btn.dataset.tab); } catch (e) { /* storage off */ }
    });
  });
  try {
    var saved = localStorage.getItem("limet-docs-tab");
    if (saved) selectTab(saved);
  } catch (e) { /* storage off */ }

  // Language switch keeps the section
  var sw = document.getElementById("lang-switch");
  if (sw) {
    function keepHash() { sw.href = sw.href.split("#")[0] + location.hash; }
    keepHash();
    window.addEventListener("hashchange", keepHash);
  }

  // "Back to the dashboard" only makes sense when served by the dashboard
  var back = document.getElementById("to-dashboard");
  if (location.protocol === "file:" && back) back.hidden = true;

  var printButton = document.getElementById("print");
  if (printButton) printButton.addEventListener("click", function () { window.print(); });

  // Full-text search over the in-page index
  var input = document.getElementById("q");
  var list = document.getElementById("results");
  var index = window.LIMET_INDEX || [];
  function fold(s) { return s.toLowerCase().normalize("NFD").replace(/[\u0300-\u036f]/g, ""); }
  function search(query) {
    var words = fold(query).split(/\s+/).filter(Boolean);
    if (!words.length) return [];
    var hits = [];
    index.forEach(function (e) {
      var head = fold(e.t + " " + e.s);
      var all = head + " " + fold(e.x);
      var score = 0;
      for (var i = 0; i < words.length; i++) {
        if (all.indexOf(words[i]) < 0) return;
        score += head.indexOf(words[i]) >= 0 ? 3 : 1;
      }
      hits.push({ e: e, score: score });
    });
    hits.sort(function (a, b) { return b.score - a.score; });
    return hits.slice(0, 10).map(function (h) { return h.e; });
  }
  function show() {
    var q = input.value.trim();
    list.textContent = "";
    if (!q) { list.hidden = true; return; }
    var found = search(q);
    if (!found.length) {
      var li = document.createElement("li");
      li.textContent = input.dataset.empty;
      li.style.padding = "6px 10px";
      list.appendChild(li);
    }
    found.forEach(function (e) {
      var li = document.createElement("li");
      var a = document.createElement("a");
      a.href = e.p + ".html#" + e.a;
      a.textContent = e.s;
      var small = document.createElement("small");
      small.textContent = e.t;
      a.appendChild(small);
      li.appendChild(a);
      list.appendChild(li);
    });
    list.hidden = false;
  }
  input.addEventListener("input", show);
  input.addEventListener("keydown", function (ev) { if (ev.key === "Escape") { input.value = ""; show(); } });
  document.addEventListener("click", function (ev) {
    if (!ev.target.closest(".search")) list.hidden = true;
  });
  document.documentElement.lang = lang;
})();
