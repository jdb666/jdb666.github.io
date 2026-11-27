/* The email address is assembled here so that it never appears whole in the HTML. */
(function () {
  "use strict";
  document.querySelectorAll("a.email[data-u][data-d]").forEach(function (a) {
    var address = a.getAttribute("data-u") + "@" + a.getAttribute("data-d");
    a.href = "mailto:" + address;
    a.textContent = address;
  });
})();
