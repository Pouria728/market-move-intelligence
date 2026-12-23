import React, { useEffect, useState } from "react";
import Tooltip from "./Tooltip";

// Fetches the latest numbers now instead of waiting for the next automatic
// refresh (every 5 minutes). A short wait between presses keeps repeated
// clicks from hammering the server - the data underneath only changes every
// few minutes anyway.
const COOLDOWN_MS = 30 * 1000;

export default function RefreshButton({ onRefresh }) {
  const [coolingUntil, setCoolingUntil] = useState(0);
  const [now, setNow] = useState(Date.now());
  const cooling = now < coolingUntil;

  useEffect(() => {
    if (!cooling) return undefined;
    const id = setInterval(() => setNow(Date.now()), 1000);
    return () => clearInterval(id);
  }, [cooling]);

  function handleClick() {
    if (cooling) return;
    onRefresh();
    const until = Date.now() + COOLDOWN_MS;
    setCoolingUntil(until);
    setNow(Date.now());
  }

  const secondsLeft = Math.ceil((coolingUntil - now) / 1000);
  return (
    <Tooltip
      text={
        cooling
          ? `Just updated. You can refresh again in ${secondsLeft}s - the page also updates itself every 5 minutes.`
          : "Get the latest prices, news and AI summaries now. The page also updates itself every 5 minutes."
      }
    >
      <button
        type="button"
        className={`refresh-button${cooling ? " is-cooling" : ""}`}
        onClick={handleClick}
        disabled={cooling}
        aria-label={cooling ? `Refreshed - available again in ${secondsLeft} seconds` : "Refresh the data"}
      >
        <span className="refresh-button__icon" aria-hidden="true">↻</span>
        <span className="refresh-button__label">{cooling ? `${secondsLeft}s` : "Refresh"}</span>
      </button>
    </Tooltip>
  );
}
