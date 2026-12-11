import React from "react";
import useNow from "../hooks/useNow";
import { summaryFreshness } from "../utils/freshness";

// Says when the AI summary next to it was written, and warns once it is old
// or the price has moved a lot since - so old text never silently contradicts
// the live price on the same card.
export default function AiFreshness({ asset, className = "" }) {
  const now = useNow(60 * 1000);
  const info = summaryFreshness(asset, now);
  if (!info) return null;

  return (
    <div className={`ai-freshness${info.isOld ? " ai-freshness--old" : ""} ${className}`.trim()} role="note">
      <span className="ai-freshness__label">
        <i aria-hidden="true" />
        {info.label}
      </span>
      {info.warning ? <span className="ai-freshness__warning">{info.warning}</span> : null}
    </div>
  );
}
