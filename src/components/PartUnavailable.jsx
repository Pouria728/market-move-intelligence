import React from "react";

export const UNAVAILABLE_TEXT =
  "This part couldn't be loaded just now - the rest of the page is fine. It tries again by itself every few minutes, or press Refresh.";

// Said in place of a part whose data failed to load, instead of the part
// silently disappearing - or worse, claiming there is nothing to show.
// `panel`: a whole section (keeps its title so the reader knows what's
// missing). Otherwise just the sentence, for use inside a bigger block.
export default function PartUnavailable({ title = null, panel = false }) {
  if (!panel) {
    return <p className="part-unavailable">{UNAVAILABLE_TEXT}</p>;
  }
  return (
    <section className="panel part-unavailable-panel" role="status">
      {title ? <p className="detail-section__index">{title}</p> : null}
      <p className="part-unavailable">{UNAVAILABLE_TEXT}</p>
    </section>
  );
}
