// One rule for "is this change up, down or flat?" across the dashboard.
// Anything that would show as 0.00% on screen is flat - never "▲ +0.00%"
// in green (e.g. NVDA over a weekend, when its price doesn't move).
const FLAT_BELOW_PERCENT = 0.005;

export function changeDirection(value) {
  if (value === null || value === undefined || Number.isNaN(value)) {
    return "flat";
  }
  if (value >= FLAT_BELOW_PERCENT) {
    return "up";
  }
  if (value <= -FLAT_BELOW_PERCENT) {
    return "down";
  }
  return "flat";
}

// CSS class for the number's color: green / red / calm ice blue.
export function changeClass(value) {
  const direction = changeDirection(value);
  if (direction === "up") return "positive";
  if (direction === "down") return "negative";
  return "neutral";
}
