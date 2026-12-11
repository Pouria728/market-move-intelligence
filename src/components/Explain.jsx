import React, { useEffect, useState } from "react";
import { getGlossary } from "../api/dashboardApi";
import Tooltip from "./Tooltip";

// <Explain text="..."/> renders a piece of text with every glossary term in
// it (backend glossary.py - SEC, ETF, CPI, liquidation, Blackwell...) quietly
// underlined; hovering shows a plain explanation. The glossary is loaded once
// per page and shared by every <Explain>. Each term is explained once per
// block of text, so a paragraph doesn't turn into a sea of underlines.
//
// Spellings with capitals (acronyms, names) match only exactly - "SEC" never
// matches "second" - lower-case spellings match any case.

let glossary = null; // { exact: RegExp|null, loose: RegExp|null, byKey: Map }
let loading = null;
const listeners = new Set();

function escape(text) {
  return text.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
}

function compile(terms) {
  const byKey = new Map();
  const exact = [];
  const loose = [];
  terms.forEach((entry, index) => {
    entry.match.forEach((spelling) => {
      const isExact = /[A-Z]/.test(spelling);
      const key = isExact ? spelling : spelling.toLowerCase();
      if (!byKey.has(key)) {
        byKey.set(key, { ...entry, id: index });
        (isExact ? exact : loose).push(spelling);
      }
    });
  });
  // Longest spellings first, so "Treasury yield" wins over "yield".
  const build = (list, flags) =>
    list.length
      ? new RegExp(
          `(?<![A-Za-z0-9])(${list
            .sort((a, b) => b.length - a.length)
            .map(escape)
            .join("|")})(?![A-Za-z0-9])`,
          flags
        )
      : null;
  return { exact: build(exact, "g"), loose: build(loose, "gi"), byKey };
}

function load() {
  if (!loading) {
    loading = getGlossary()
      .then((payload) => {
        glossary = compile(payload?.terms || []);
        listeners.forEach((notify) => notify());
      })
      .catch((error) => {
        console.error("Glossary API error:", error);
        loading = null;
      });
  }
  return loading;
}

function findTerms(text) {
  const hits = [];
  [glossary.exact, glossary.loose].forEach((re) => {
    if (!re) return;
    re.lastIndex = 0;
    let m;
    while ((m = re.exec(text)) !== null) {
      const spelling = m[1];
      const entry =
        glossary.byKey.get(spelling) || glossary.byKey.get(spelling.toLowerCase());
      if (entry) {
        hits.push({ start: m.index, end: m.index + spelling.length, entry });
      }
    }
  });
  // Earliest first; on a tie, the longer spelling.
  hits.sort((a, b) => a.start - b.start || b.end - a.end);
  const chosen = [];
  const seen = new Set();
  let cursor = 0;
  hits.forEach((hit) => {
    if (hit.start < cursor || seen.has(hit.entry.id)) return;
    chosen.push(hit);
    seen.add(hit.entry.id);
    cursor = hit.end;
  });
  return chosen;
}

export function useGlossaryReady() {
  const [, setTick] = useState(0);
  useEffect(() => {
    if (glossary) return undefined;
    const notify = () => setTick((n) => n + 1);
    listeners.add(notify);
    load();
    return () => listeners.delete(notify);
  }, []);
  return glossary !== null;
}

export default function Explain({ text }) {
  const ready = useGlossaryReady();
  if (typeof text !== "string" || !text || !ready) {
    return text ?? null;
  }
  const hits = findTerms(text);
  if (!hits.length) {
    return text;
  }
  const parts = [];
  let cursor = 0;
  hits.forEach((hit, i) => {
    if (hit.start > cursor) parts.push(text.slice(cursor, hit.start));
    parts.push(
      <Tooltip
        key={i}
        text={
          <>
            <strong className="glossary-bubble__term">{hit.entry.term}</strong>
            {hit.entry.explain}
          </>
        }
      >
        <span className="glossary-term">{text.slice(hit.start, hit.end)}</span>
      </Tooltip>
    );
    cursor = hit.end;
  });
  if (cursor < text.length) parts.push(text.slice(cursor));
  return <>{parts}</>;
}
