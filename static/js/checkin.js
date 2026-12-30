// checkin.js: shows the check-in ONE question at a time.
//
// - Tapping an answer moves to the next question automatically.
// - Follow-up questions ("How much did you enjoy it?") are skipped if the answer to
//   "Did you do today's session?" was No.
// - It measures the seconds spent on each question. The server uses these times for the
//   "answered too fast" check. (Without JavaScript all questions are shown at once.)

const form = document.getElementById("checkin");

if (form) {
  const screens = Array.from(form.querySelectorAll(".q"));
  const bars = Array.from(form.querySelectorAll(".qprogress i"));
  const questionScreens = screens.filter(s => s.dataset.key);
  let current = 0;
  let shownAt = Date.now();
  let moving = null;                   // the timer that moves to the next question

  // Is this screen needed, given the answers so far?
  function isNeeded(screen) {
    if (!screen.dataset.showIf) return true;
    const picked = form.querySelector(`input[name="${screen.dataset.showIf}"]:checked`);
    return picked !== null && Number(picked.value) >= Number(screen.dataset.showMin);
  }

  function show(index) {
    screens.forEach((s, i) => s.classList.toggle("current", i === index));
    current = index;
    shownAt = Date.now();
    // Progress line: one segment per question
    const position = questionScreens.indexOf(screens[index]);
    const done = questionScreens.filter(q => screens.indexOf(q) < index).length;
    bars.forEach((b, i) => b.classList.toggle("on", i < done));
    const counter = screens[index].querySelector("[data-count]");
    if (counter && position !== -1) counter.textContent = (position + 1) + " / " + questionScreens.length;
    window.scrollTo({ top: 0 });
  }

  function next() {
    let i = current + 1;
    while (i < screens.length && !isNeeded(screens[i])) {
      // Clear answers of skipped follow-up questions so they are not sent
      screens[i].querySelectorAll("input[type=radio]").forEach(r => { r.checked = false; });
      i++;
    }
    show(Math.min(i, screens.length - 1));
  }

  function back() {
    clearTimeout(moving);
    let i = current - 1;
    while (i > 0 && !isNeeded(screens[i])) i--;
    show(Math.max(i, 0));
  }

  screens.forEach(screen => {
    const timer = screen.querySelector("[data-timer]");
    screen.addEventListener("change", () => {
      // Time = seconds since this question appeared. At least 0.1 s, so the speeding check sees it.
      if (timer && !timer.dataset.timed) {
        timer.value = Math.max((Date.now() - shownAt) / 1000, 0.1).toFixed(1);
        timer.dataset.timed = "yes";
      }
      clearTimeout(moving);            // a fast double tap must not skip a question
      moving = setTimeout(next, 260);  // a short pause so the user sees their choice
    });
    screen.querySelectorAll("[data-next]").forEach(b => b.addEventListener("click", next));
    screen.querySelectorAll("[data-back]").forEach(b => b.addEventListener("click", back));
  });

  // Keyboard: 1-9 picks an answer, Backspace goes back
  document.addEventListener("keydown", e => {
    const options = screens[current].querySelectorAll("input[type=radio]");
    const n = Number(e.key);
    if (n >= 1 && n <= options.length && !screens[current].dataset.info) {
      options[n - 1].checked = true;
      options[n - 1].dispatchEvent(new Event("change", { bubbles: true }));
    } else if (e.key === "Backspace" && current > 0) {
      back();
    }
  });

  // Hidden questions don't need to be answered
  form.addEventListener("submit", () => {
    screens.forEach(s => {
      if (!isNeeded(s)) s.querySelectorAll("input[required]").forEach(r => { r.required = false; });
    });
  });

  show(0);
}
