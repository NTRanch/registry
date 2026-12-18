(function () {
  "use strict";
  var box = document.getElementById("filters");
  if (!box) return;
  box.hidden = false;
  var input = document.getElementById("q");
  var count = document.getElementById("count");
  var cards = Array.prototype.slice.call(document.querySelectorAll(".card"));
  var groups = Array.prototype.slice.call(document.querySelectorAll("section[data-group]"));
  var chips = Array.prototype.slice.call(box.querySelectorAll(".chip"));
  var on = {};
  function apply() {
    var q = input.value.trim().toLowerCase();
    var shown = 0;
    cards.forEach(function (card) {
      var ok = (!q || card.textContent.toLowerCase().indexOf(q) !== -1) &&
        Object.keys(on).every(function (k) {
          return card.getAttribute("data-" + k).split(" ").indexOf(on[k]) !== -1;
        });
      card.hidden = !ok;
      if (ok) shown += 1;
    });
    groups.forEach(function (g) { g.hidden = !g.querySelector(".card:not([hidden])"); });
    count.textContent = shown + " of " + cards.length + " skills shown";
  }
  input.addEventListener("input", apply);
  chips.forEach(function (chip) {
    var k = chip.getAttribute("data-key"), v = chip.getAttribute("data-value");
    chip.addEventListener("click", function () {
      if (on[k] === v) delete on[k]; else on[k] = v;
      chips.forEach(function (c) {
        c.setAttribute("aria-pressed", String(on[c.getAttribute("data-key")] === c.getAttribute("data-value")));
      });
      apply();
    });
  });
  apply();
})();
