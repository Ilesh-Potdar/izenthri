// setup.js: small helpers for the setup pages. Every page still works without JavaScript.
//
// 1. Hobby tags: typing "Guitar" + Enter (or a comma) turns it into a tag.
// 2. Goal suggestions: tapping a suggestion fills the goal box.
// 3. Free-time grid: quick-pick buttons tick many blocks at once.

// ---------- 1. Hobby tags ----------
const tagBox = document.getElementById("tag-box");
const tagInput = document.getElementById("tag-input");

if (tagBox && tagInput) {
  const max = Number(tagBox.dataset.max) || 3;
  const tags = [];

  function render() {
    tagBox.querySelectorAll(".tag").forEach(t => t.remove());
    tags.forEach((name, i) => {
      const tag = document.createElement("span");
      tag.className = "tag";
      tag.textContent = name;
      const remove = document.createElement("button");
      remove.type = "button";
      remove.textContent = "×";
      remove.setAttribute("aria-label", "Remove " + name);
      remove.onclick = () => { tags.splice(i, 1); render(); };
      tag.appendChild(remove);
      tagBox.insertBefore(tag, tagInput);
    });
    tagInput.placeholder = tags.length ? (tags.length < max ? "Add another…" : "") : "e.g. Guitar, Running";
    tagInput.disabled = tags.length >= max;
  }

  function add(text) {
    // Split "guitar and running" into separate hobbies, like the server does
    text.split(/,|;|\/|\+|&|\band\b/i).forEach(part => {
      const name = part.trim().replace(/\s+/g, " ");
      if (name.length < 2 || tags.length >= max) return;
      const nice = name.charAt(0).toUpperCase() + name.slice(1);
      if (!tags.some(t => t.toLowerCase() === nice.toLowerCase())) tags.push(nice);
    });
    tagInput.value = "";
    render();
  }

  tagInput.addEventListener("keydown", e => {
    if ((e.key === "Enter" || e.key === ",") && tagInput.value.trim()) {
      e.preventDefault();
      add(tagInput.value);
    } else if (e.key === "Enter") {
      e.preventDefault();
      if (tags.length) document.getElementById("hobby-form").requestSubmit();
    } else if (e.key === "Backspace" && !tagInput.value && tags.length) {
      tags.pop();
      render();
    }
  });
  tagBox.addEventListener("click", () => tagInput.focus());
  document.querySelectorAll("[data-idea]").forEach(btn => btn.addEventListener("click", () => add(btn.dataset.idea)));

  // On submit, send every tag (plus anything still typed) as one comma-separated text
  document.getElementById("hobby-form").addEventListener("submit", () => {
    tagInput.disabled = false;
    tagInput.value = tags.concat(tagInput.value.trim() ? [tagInput.value.trim()] : []).join(", ");
  });
}

// ---------- 2. Goal suggestions ----------
document.querySelectorAll("[data-goal-for]").forEach(btn => {
  btn.addEventListener("click", () => {
    const box = document.getElementById(btn.dataset.goalFor);
    box.value = btn.textContent.trim();
    box.focus();
  });
});

// ---------- 3. Free-time quick picks ----------
const PICKS = {
  "weekday-evening": cell => cell.dataset.day < 5 && cell.dataset.block === "evening",
  "weekend-morning": cell => cell.dataset.day >= 5 && cell.dataset.block === "morning",
  "all-evening": cell => cell.dataset.block === "evening",
};
document.querySelectorAll("[data-pick]").forEach(btn => {
  btn.addEventListener("click", () => {
    const cells = document.querySelectorAll(".cell input");
    if (btn.dataset.pick === "clear") {
      cells.forEach(c => { c.checked = false; });
      return;
    }
    cells.forEach(c => { if (PICKS[btn.dataset.pick](c)) c.checked = true; });
  });
});
