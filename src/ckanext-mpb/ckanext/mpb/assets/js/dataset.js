(function () {
  var toggle = document.querySelector(".dataset-summary-toggle");
  if (!toggle) return;

  var summary = toggle.closest(".dataset-summary");
  var short = summary.querySelector(".dataset-summary-short");
  var full = summary.querySelector(".dataset-summary-full");

  toggle.addEventListener("click", function () {
    var open = toggle.getAttribute("aria-expanded") !== "true";
    toggle.setAttribute("aria-expanded", String(open));
    toggle.textContent = open ? "Ver menos" : "Ver mais";
    full.hidden = !open;
    short.hidden = open;
  });
})();
