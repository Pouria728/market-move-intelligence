import React from "react";
import { DATA_SOURCES } from "../utils/dataSources";

// The credit a data source asks for, right next to its data - e.g.
// "Data: Alternative.me Crypto Fear & Greed Index", linked to the source.
export default function SourceCredit({ source, inline = false }) {
  const entry = DATA_SOURCES[source];
  if (!entry?.credit) return null;
  const Tag = inline ? "span" : "p";
  return (
    <Tag className={`source-credit${inline ? " source-credit--inline" : ""}`}>
      {entry.url ? (
        <a href={entry.url} target="_blank" rel="noopener noreferrer">
          {entry.credit}
        </a>
      ) : (
        entry.credit
      )}
    </Tag>
  );
}
