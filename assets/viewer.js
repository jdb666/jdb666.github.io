/* Menu + viewer pages (math, sail).
 *
 * Hovering a menu item (after a short pause, so that crossing the menu does not load
 * everything) or focusing it shows its content in the pane on the right:
 *   data-kind="frame"  a page or a PDF of the site, in an iframe (kept once loaded)
 *   data-kind="card"   the content of <template id="data-template">
 *   data-kind="hal"    the live list of publications from the HAL API
 *   data-kind="arxiv"  the live list of preprints from the arXiv API
 * On narrow screens the pane is hidden and the items are ordinary links.
 * The messages follow the language of the page (<html lang="fr"> or "en").
 */
(function () {
  "use strict";

  var pane = document.querySelector(".viewer-pane");
  var items = Array.prototype.slice.call(document.querySelectorAll(".menu-item"));
  if (!pane || !items.length) return;

  var body = pane.querySelector(".pane-body");
  var title = pane.querySelector(".pane-title");
  var open = pane.querySelector(".pane-open");
  var wide = window.matchMedia("(min-width: 52.01rem)");
  var views = new Map();
  var current = null;
  var timer = 0;

  var FR = document.documentElement.lang === "fr";
  var T = FR ? {
    failed: " n’a pas pu être chargée ici.", openList: "Ouvrir la liste", undated: "Sans date", untitled: "Sans titre",
    halLoading: "Chargement de la liste depuis HAL…", halList: "La liste de HAL",
    halCount: function (n) { return n + " documents sur HAL, du plus récent au plus ancien."; },
    arxivLoading: "Chargement de la liste depuis arXiv…", arxivList: "La liste d’arXiv",
    arxivCount: function (n) { return n + " prépublications sur arXiv, de la plus récente à la plus ancienne."; }
  } : {
    failed: " could not be loaded here.", openList: "Open the list", undated: "Undated", untitled: "Untitled",
    halLoading: "Loading the list from HAL…", halList: "The list from HAL",
    halCount: function (n) { return n + " documents on HAL, newest first."; },
    arxivLoading: "Loading the list from arXiv…", arxivList: "The list from arXiv",
    arxivCount: function (n) { return n + " preprints on arXiv, newest first."; }
  };

  function el(tag, cls, text) {
    var e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text != null) e.textContent = text;
    return e;
  }

  function link(href, text, cls) {
    var a = el("a", cls, text);
    a.href = href;
    return a;
  }

  function failed(box, item, what) {
    box.textContent = "";
    box.appendChild(el("p", "pane-note", what + T.failed));
    var p = el("p");
    p.appendChild(link(item.href, item.getAttribute("data-fallback") || T.openList));
    box.appendChild(p);
  }

  function groupByYear(box, entries) {
    var year = null, list = null;
    entries.forEach(function (e) {
      if (e.year !== year) {
        year = e.year;
        box.appendChild(el("h3", "pubs-year", year ? String(year) : T.undated));
        list = el("ol", "pubs");
        box.appendChild(list);
      }
      var li = el("li");
      li.appendChild(link(e.url, e.title, "pub-title"));
      if (e.authors) li.appendChild(el("span", "pub-authors", e.authors));
      if (e.venue) li.appendChild(el("span", "pub-venue", e.venue));
      list.appendChild(li);
    });
  }

  var HAL_TYPES = FR ? {
    ART: "Article de revue", COMM: "Communication", COUV: "Chapitre d’ouvrage", OUV: "Ouvrage",
    DOUV: "Direction d’ouvrage", UNDEFINED: "Prépublication", REPORT: "Rapport", THESE: "Thèse",
    HDR: "Habilitation", POSTER: "Poster", PROCEEDINGS: "Actes", LECTURE: "Cours",
    SOFTWARE: "Logiciel", PATENT: "Brevet", OTHER: "Autre"
  } : {
    ART: "Journal article", COMM: "Conference paper", COUV: "Book chapter", OUV: "Book",
    DOUV: "Edited book", UNDEFINED: "Preprint", REPORT: "Report", THESE: "Thesis",
    HDR: "Habilitation", POSTER: "Poster", PROCEEDINGS: "Proceedings", LECTURE: "Lecture notes",
    SOFTWARE: "Software", PATENT: "Patent", OTHER: "Other"
  };

  function loadHal(box, item) {
    box.appendChild(el("p", "pane-note", T.halLoading));
    var url = "https://api.archives-ouvertes.fr/search/?q=" + encodeURIComponent(item.getAttribute("data-query")) +
      "&fl=title_s,authFullName_s,producedDateY_i,journalTitle_s,uri_s,docType_s" +
      "&sort=producedDateY_i%20desc&rows=500&wt=json";
    fetch(url).then(function (r) {
      if (!r.ok) throw new Error(r.status);
      return r.json();
    }).then(function (data) {
      var docs = (data.response && data.response.docs) || [];
      box.textContent = "";
      box.appendChild(el("p", "pane-note", T.halCount(docs.length)));
      groupByYear(box, docs.map(function (d) {
        return {
          year: d.producedDateY_i,
          title: [].concat(d.title_s || [T.untitled])[0],
          url: d.uri_s,
          authors: (d.authFullName_s || []).join(", "),
          venue: d.journalTitle_s || HAL_TYPES[d.docType_s] || ""
        };
      }));
    }).catch(function () { failed(box, item, T.halList); });
  }

  function loadArxiv(box, item) {
    box.appendChild(el("p", "pane-note", T.arxivLoading));
    var url = "https://export.arxiv.org/api/query?search_query=" + encodeURIComponent(item.getAttribute("data-query")) +
      "&sortBy=submittedDate&sortOrder=descending&max_results=200";
    fetch(url).then(function (r) {
      if (!r.ok) throw new Error(r.status);
      return r.text();
    }).then(function (xml) {
      var doc = new DOMParser().parseFromString(xml, "application/xml");
      var entries = Array.prototype.slice.call(doc.getElementsByTagName("entry"));
      var text = function (node, tag) {
        var n = node.getElementsByTagName(tag)[0];
        return n ? n.textContent.replace(/\s+/g, " ").trim() : "";
      };
      box.textContent = "";
      box.appendChild(el("p", "pane-note", T.arxivCount(entries.length)));
      groupByYear(box, entries.map(function (e) {
        var names = Array.prototype.slice.call(e.getElementsByTagName("author")).map(function (a) { return text(a, "name"); });
        var cat = e.getElementsByTagName("arxiv:primary_category")[0] || e.getElementsByTagNameNS("*", "primary_category")[0];
        return {
          year: parseInt(text(e, "published").slice(0, 4), 10) || null,
          title: text(e, "title"),
          url: text(e, "id"),
          authors: names.join(", "),
          venue: cat ? "arXiv, " + cat.getAttribute("term") : "arXiv"
        };
      }));
    }).catch(function () { failed(box, item, T.arxivList); });
  }

  function view(item) {
    if (views.has(item)) return views.get(item);
    var kind = item.getAttribute("data-kind"), v;
    if (kind === "frame") {
      v = document.createElement("iframe");
      v.src = item.getAttribute("data-src") || item.getAttribute("href");
      v.title = item.getAttribute("data-title") || item.textContent.trim();
      v.setAttribute("allowfullscreen", "");
    } else {
      v = el("div", "pane-scroll");
      if (kind === "card") {
        var tpl = document.getElementById(item.getAttribute("data-template"));
        if (tpl) v.appendChild(tpl.content.cloneNode(true));
      } else if (kind === "hal") {
        loadHal(v, item);
      } else if (kind === "arxiv") {
        loadArxiv(v, item);
      }
    }
    v.hidden = true;
    body.appendChild(v);
    views.set(item, v);
    return v;
  }

  function select(item) {
    clearTimeout(timer);
    if (item === current) return;
    if (current) {
      views.get(current).hidden = true;
      current.classList.remove("is-active");
      current.removeAttribute("aria-current");
    }
    current = item;
    view(item).hidden = false;
    item.classList.add("is-active");
    item.setAttribute("aria-current", "true");
    title.textContent = item.getAttribute("data-title") || item.textContent.trim();
    var target = item.getAttribute("data-open") || item.getAttribute("href");
    open.hidden = !target;
    if (target) open.href = target;
  }

  items.forEach(function (item) {
    item.addEventListener("pointerenter", function (e) {
      if (e.pointerType === "touch" || !wide.matches) return;
      clearTimeout(timer);
      timer = setTimeout(function () { select(item); }, 220);
    });
    item.addEventListener("pointerleave", function () { clearTimeout(timer); });
    item.addEventListener("focus", function () { if (wide.matches) select(item); });
    item.addEventListener("click", function (e) {
      if (!wide.matches) return; // narrow screens: follow the link
      e.preventDefault();
      select(item);
    });
  });

  function start() { if (wide.matches && !current) select(items[0]); }
  start();
  if (wide.addEventListener) wide.addEventListener("change", start);
})();
