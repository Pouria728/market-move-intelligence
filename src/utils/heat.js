// "Heat" decides how much light an element is allowed to give off.
//
// The page should feel alive, but the light has to be honest: it only burns
// where something important really happened recently. An old or minor
// headline stays calm no matter how nice a glow would look - otherwise the
// glow stops meaning anything and readers learn to ignore it.
//
// Levels: "blaze" (flickering flame) > "warm" (slow breathing) > "calm" (none).

const HOUR = 60 * 60 * 1000;

function levelFromScore(score) {
  if (score >= 4) return "blaze";
  if (score >= 2) return "warm";
  return "calm";
}

export function hoursSince(time) {
  if (!time) return Infinity;
  const stamp = new Date(time).getTime();
  return Number.isFinite(stamp) ? (Date.now() - stamp) / HOUR : Infinity;
}

/** How hot a single headline is: importance + freshness + crowd reaction. */
export function headlineHeat(item) {
  if (!item) return "calm";

  let score = 0;
  if (item.importance === "High") score += 2;
  else if (item.importance === "Medium") score += 1;

  const age = hoursSince(item.time);
  if (age <= 6) score += 2;
  else if (age <= 24) score += 1;

  if (item.volumeLevel === "Very High") score += 1.5;
  else if (item.volumeLevel === "High") score += 1;

  // A day-old headline can be warm at most - a flame means "now".
  if (age > 24) score = Math.min(score, 3);

  return levelFromScore(score);
}

/** How hot the asset's 24h price move is. */
export function moveHeat(changePercent) {
  const size = Math.abs(Number(changePercent) || 0);
  if (size >= 4) return "blaze";
  if (size >= 1.5) return "warm";
  return "calm";
}

const RANK = { calm: 0, warm: 1, blaze: 2 };

export function hottest(...levels) {
  return levels.reduce((best, level) => (RANK[level] > RANK[best] ? level : best), "calm");
}
