// The site promises no price predictions. The AI's instructions forbid them
// and its answer format has no field for them; this is the backup, for the
// one that slips through anyway ("momentum will likely push prices higher").
// Such sentences are taken out of every AI text before it is shown.
//
// Left alone on purpose: what already happened ("the stock opened lower") and
// what could matter ("a ban could hurt sales") - neither says where the price
// is going.
//
// The patterns live in one file shared with the backend, which counts how
// often they are needed (backend/app/forecast_check.py).
import { patterns, words } from "../../backend/app/forecast_patterns.json";

const FORECASTS = patterns.map(
  (pattern) => new RegExp(pattern.replace(/\{([A-Z]+)\}/g, (_, name) => words[name]), "i")
);

export function isPriceForecast(sentence) {
  return FORECASTS.some((pattern) => pattern.test(sentence));
}

// Text without its forecasting sentences ("" when nothing else is left).
export function withoutForecasts(text) {
  if (typeof text !== "string" || !text.trim()) {
    return "";
  }
  return text
    .trim()
    .split(/(?<=[.!?])\s+(?=[A-Z"'“])/)
    .filter((sentence) => !isPriceForecast(sentence))
    .join(" ");
}
