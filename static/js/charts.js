// charts.js: draws the trend chart with Chart.js (loaded from a CDN in the page).
//
// drawTrend(canvasId, data, checkupDates, checkupValues)
//   data: made by trend_data() in app.py:
//         { labels: ["09 Nov", ...], index: [...], average: [...], happiness: [...], ... }
//   checkupDates / checkupValues (optional): the 2-week check-ups, shown as dark dots.
// Days without a (reliable) check-in are null, so the line simply has a gap.

function cssColour(name) {
  // Read a colour from style.css so charts and cards always match
  return getComputedStyle(document.documentElement).getPropertyValue(name).trim();
}

function drawTrend(canvasId, data, checkupDates, checkupValues) {
  const canvas = document.getElementById(canvasId);
  if (!canvas || typeof Chart === "undefined") return;

  const accent = cssColour("--accent");
  const muted = cssColour("--muted");

  // Put each check-up on the right day of the chart
  const checkups = data.labels.map(() => null);
  (checkupDates || []).forEach((iso, i) => {
    const d = new Date(iso + "T00:00:00");
    const label = String(d.getDate()).padStart(2, "0") + " " + d.toLocaleString("en-GB", { month: "short" });
    const at = data.labels.indexOf(label);
    if (at !== -1) checkups[at] = checkupValues[i];
  });

  const gradient = canvas.getContext("2d").createLinearGradient(0, 0, 0, canvas.parentElement.clientHeight);
  gradient.addColorStop(0, accent + "33");
  gradient.addColorStop(1, accent + "00");

  new Chart(canvas, {
    type: "line",
    data: {
      labels: data.labels,
      datasets: [
        { label: "7-day average", data: data.average, borderColor: accent, backgroundColor: gradient, fill: true,
          borderWidth: 2.5, pointRadius: 0, tension: 0.4, spanGaps: true },
        { label: "Daily", data: data.index, borderColor: accent + "66", backgroundColor: accent + "88",
          borderWidth: 1.25, pointRadius: 2.5, pointHoverRadius: 4, spanGaps: true },   // thin line = the ups and downs
        { label: "Check-up", data: checkups, borderColor: cssColour("--gold"), backgroundColor: cssColour("--paper-2"),
          pointRadius: 6, pointBorderWidth: 2.5, pointHoverRadius: 7, showLine: false },
      ],
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      interaction: { mode: "index", intersect: false },
      scales: {
        y: { min: 0, max: 100, ticks: { stepSize: 25, color: muted, font: { size: 11 } }, border: { display: false },
             grid: { color: cssColour("--line") } },
        x: { grid: { display: false }, border: { display: false },
             ticks: { maxTicksLimit: 6, color: muted, font: { size: 11 }, maxRotation: 0 } },
      },
      plugins: {
        legend: { display: false },
        tooltip: {
          backgroundColor: cssColour("--ink"), padding: 10, cornerRadius: 10, displayColors: false,
          filter: item => item.parsed.y !== null,
          callbacks: { label: ctx => ctx.dataset.label + ": " + Math.round(ctx.parsed.y) },
        },
      },
    },
  });
}
