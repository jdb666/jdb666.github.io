/* FR | EN switch: remember the language chosen (the home page reads it), and keep the
   section being read: both versions of a document have the same anchors. */
(function () {
  "use strict";
  document.querySelectorAll(".lang-switch a[hreflang]").forEach(function (a) {
    a.addEventListener("click", function () {
      try { localStorage.setItem("lang", a.getAttribute("hreflang")); } catch (e) { /* private mode */ }
      if (location.hash) a.href = a.getAttribute("href").split("#")[0] + location.hash;
    });
  });
})();
