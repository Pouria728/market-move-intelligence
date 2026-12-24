const STORAGE_PREFIX = "lastVisit_";
const OPT_IN_KEY = "rememberVisits";

// "New since your last visit" needs the time of the last visit, kept on the
// visitor's own device. EU law (ePrivacy art. 5(3)) asks for consent before
// storing anything on a device that the visitor hasn't asked for, so this is
// off until they switch it on (About this site > Privacy). Nothing here is
// ever sent anywhere.

export function remembersVisits() {
  try {
    return localStorage.getItem(OPT_IN_KEY) === "yes";
  } catch {
    return false;
  }
}

export function setRemembersVisits(on) {
  try {
    if (on) {
      localStorage.setItem(OPT_IN_KEY, "yes");
      return;
    }
    // Switching off forgets everything this feature stored.
    Object.keys(localStorage)
      .filter((key) => key === OPT_IN_KEY || key.startsWith(STORAGE_PREFIX))
      .forEach((key) => localStorage.removeItem(key));
  } catch {
    // Storage blocked (private browsing): nothing was stored to begin with.
  }
}

// A missing value means "never opened this asset's full analysis before" -
// callers treat that as "nothing new to flag" rather than "everything is new".
export function getLastVisit(assetId) {
  if (!remembersVisits()) return null;
  try {
    const raw = localStorage.getItem(STORAGE_PREFIX + assetId);
    const parsed = raw ? Number(raw) : null;
    return Number.isFinite(parsed) ? parsed : null;
  } catch {
    return null;
  }
}

export function markVisited(assetId) {
  if (!remembersVisits()) return;
  try {
    localStorage.setItem(STORAGE_PREFIX + assetId, String(Date.now()));
  } catch {
    // Private browsing / blocked storage - the badge just won't persist.
  }
}

export function countNewSince(lastVisit, items) {
  if (lastVisit === null || !items) {
    return 0;
  }

  return items.filter((item) => {
    const eventTime = Date.parse(item.time);
    return Number.isFinite(eventTime) && eventTime > lastVisit;
  }).length;
}
