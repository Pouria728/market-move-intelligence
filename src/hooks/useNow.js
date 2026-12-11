import { useEffect, useState } from "react";

// The current time, refreshed every `intervalMs`, so "x min ago" labels keep
// counting while the page stays open.
export default function useNow(intervalMs = 60 * 1000) {
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    const id = setInterval(() => setNow(Date.now()), intervalMs);
    return () => clearInterval(id);
  }, [intervalMs]);
  return now;
}
