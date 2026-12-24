// Controls the inline boot screen defined in index.html.

// Long enough for the logo to finish drawing itself, so a fast API never
// produces a half-drawn flash; short enough that nobody waits on purpose.
// Nobody should wait on purpose: the opening is timed to finish in ~1s,
// about as long as the data usually takes anyway.
const MIN_VISIBLE_MS = 1000; // the opening (logo, title) finishes at ~0.95s
const DONE_HOLD_MS = 250; // lets the bar visibly reach 100% before fading
const FADE_MS = 1150; // matches the .boot exit transition in index.html

let dismissPromise = null;

function wait(ms) {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

/**
 * Finishes the progress bar, fades the boot screen out and removes it.
 * Resolves once the fade is under way, so callers can start their own
 * entrance animations only when they will actually be seen. Safe to call
 * more than once (StrictMode, retries) - every caller gets the same promise.
 */
export function dismissBootScreen() {
  if (dismissPromise) {
    return dismissPromise;
  }

  const node = document.getElementById("boot");
  if (!node) {
    dismissPromise = Promise.resolve();
    return dismissPromise;
  }

  const startedAt = window.__bootStartedAt || Date.now();
  const remaining = Math.max(0, MIN_VISIBLE_MS - (Date.now() - startedAt));

  dismissPromise = wait(remaining)
    .then(() => {
      clearInterval(window.__bootTimer);
      node.classList.add("is-done");
      return wait(DONE_HOLD_MS);
    })
    .then(() => {
      node.classList.add("is-leaving");
      // Resolve partway through the fade, not after it: the page starts
      // arriving while the loader is still dissolving, so the hand-off
      // reads as one continuous motion with no empty beat in between.
      setTimeout(() => node.remove(), FADE_MS);
      return wait(FADE_MS * 0.35);
    });

  return dismissPromise;
}
