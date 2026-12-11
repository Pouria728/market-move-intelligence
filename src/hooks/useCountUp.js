import { useEffect, useRef, useState } from "react";

// ease-out-quint: covers most of the distance early, then spends a long,
// readable tail settling on the final digits - the part people actually watch.
const easeOutQuint = (t) => 1 - (1 - t) ** 5;

const prefersReducedMotion = () =>
  typeof window !== "undefined" &&
  window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;

/**
 * Animates a number from its previous value to `target` whenever `target`
 * changes - including the first time, where it counts up from 0.
 *
 * `start` holds the animation until the number can actually be seen (the
 * boot screen is gone and the card is on screen); before that the value
 * stays at 0. `delay` staggers several numbers in the same card so they
 * arrive one after another instead of all at once.
 */
export default function useCountUp(target, { duration = 2200, delay = 0, start = true } = {}) {
  const [value, setValue] = useState(0);
  // Mirrors the last value actually painted, written only from inside a
  // running tick - never eagerly in the effect body. React 18 StrictMode
  // runs this effect, cleans it up, then runs it again on mount (dev only);
  // writing the "from" ref eagerly meant the discarded first run poisoned it
  // and the second run skipped the animation outright.
  const valueRef = useRef(null);

  useEffect(() => {
    if (!start || !Number.isFinite(target)) {
      return undefined;
    }

    const from = valueRef.current === null ? 0 : valueRef.current;

    if (from === target || prefersReducedMotion()) {
      valueRef.current = target;
      setValue(target);
      return undefined;
    }

    let frame;
    let startedAt = null;

    function tick(now) {
      if (startedAt === null) {
        startedAt = now;
      }
      const t = Math.min(1, (now - startedAt) / duration);
      const next = from + (target - from) * easeOutQuint(t);
      valueRef.current = next;
      setValue(next);
      if (t < 1) {
        frame = requestAnimationFrame(tick);
      } else {
        valueRef.current = target;
      }
    }

    const timer = setTimeout(() => {
      frame = requestAnimationFrame(tick);
    }, delay);

    return () => {
      clearTimeout(timer);
      cancelAnimationFrame(frame);
    };
  }, [target, duration, delay, start]);

  return value;
}
