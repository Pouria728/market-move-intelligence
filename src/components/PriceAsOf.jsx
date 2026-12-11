import React from "react";
import Tooltip from "./Tooltip";
import useNow from "../hooks/useNow";
import { priceFreshness } from "../utils/freshness";

// "as of 9:17 PM" under a price, turning into "as of 5:27 PM · 4 hours ago"
// in a warning colour once prices have stopped updating.
export default function PriceAsOf({ time, market = null }) {
  const now = useNow(60 * 1000);
  const info = priceFreshness(time, now, market);
  if (!info) return null;
  return (
    <Tooltip text={info.title}>
      <span className={`price-asof${info.isOld ? " price-asof--old" : ""}${info.isClosed ? " price-asof--closed" : ""}`}>{info.label}</span>
    </Tooltip>
  );
}
