// Placement math for the chart tooltip and footnote popups. No DOM, so Node can test it.

// Tooltip x, relative to the chart: just past the bar, pulled back if it would overflow.
function tipLeft(barRight, chartLeft, chartWidth) {
  let x = barRight - chartLeft + 70;
  if (x + 260 > chartWidth) x = Math.max(0, chartWidth - 264);
  return x;
}

// Popup position in the viewport: centered under the reference, flipped above if it won't fit below.
function popPosition(ref, w, h, vw, vh) {
  const x = Math.max(12, Math.min(ref.left - w / 2, vw - w - 12));
  let y = ref.bottom + 8;
  if (y + h > vh - 8) y = Math.max(8, ref.top - h - 8);
  return { x, y };
}

// Index of the section on screen: the last whose top has passed `line` (0 if none has).
function currentSection(tops, line) {
  let cur = 0;
  tops.forEach((t, i) => { if (t <= line) cur = i; });
  return cur;
}

if (typeof module !== 'undefined') module.exports = { tipLeft, popPosition, currentSection };
