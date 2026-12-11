import React from "react";
import { changeDirection } from "../utils/changeDirection";

/**
 * The mark in front of a price change: ▲ up, ▼ down, and for "didn't move"
 * a thin drawn line (a text glyph like ▬ was too thick and heavy).
 */
export default function ChangeSymbol({ value }) {
  const direction = changeDirection(value);
  if (direction === "flat") {
    return <i className="flat-mark" aria-label="unchanged" />;
  }
  // Plain text, not a <span>: `.asset-change span` styles spans as the muted
  // "(24h)" label, which would gray out the arrow.
  return <>{direction === "up" ? "▲" : "▼"}</>;
}
