// Refresh the dashboard in place: fetch the page again and swap in its
// <main>, status badge and title. The server escapes every value, and a
// DOMParser document runs no scripts. Without this file the page reloads
// itself (a <noscript> refresh).
(function () {
  "use strict";
  var EVERY_MS = 5000;

  function copy(event) {
    var button = event.target.closest("button[data-copy]");
    if (!button) return;
    var source = document.getElementById(button.getAttribute("data-copy"));
    var range = document.createRange();
    range.selectNodeContents(source);
    var selection = window.getSelection();
    selection.removeAllRanges();
    selection.addRange(range);
    var done = function () { button.textContent = "Copied"; };
    if (navigator.clipboard && window.isSecureContext) {
      navigator.clipboard.writeText(source.textContent).then(done, function () {});
    } else if (document.execCommand && document.execCommand("copy")) {
      done();
    }
  }

  function reveal() {
    var buttons = document.querySelectorAll("button[data-copy]");
    for (var i = 0; i < buttons.length; i++) buttons[i].hidden = false;
  }

  function lost() {
    var badge = document.getElementById("badge");
    badge.className = "badge down";
    badge.textContent = "Connection lost";
  }

  function refresh() {
    if (document.querySelector(".share code:focus, .share button:focus")) return;
    fetch(location.pathname, { cache: "no-store" }).then(function (response) {
      if (!response.ok) throw new Error(response.status);
      return response.text();
    }).then(function (html) {
      var fresh = new DOMParser().parseFromString(html, "text/html");
      document.querySelector("main").replaceWith(fresh.querySelector("main"));
      document.getElementById("badge").replaceWith(fresh.getElementById("badge"));
      document.title = fresh.title;
      reveal();
    }).catch(lost);
  }

  document.addEventListener("click", copy);
  document.addEventListener("DOMContentLoaded", reveal);
  setInterval(refresh, EVERY_MS);
})();
