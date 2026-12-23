import React, { useEffect, useState } from "react";
import Explain from "./Explain";
import { getAlignment } from "../api/dashboardApi";
import { useRefreshKey } from "../hooks/useRefresh";

/**
 * One line on the card when the news, the crowd's mood and the money point
 * different ways (e.g. "People are fearful, yet buyers have been stronger
 * than usual") plus how that usually comes about - so an apparent
 * contradiction reads as information, not as a broken page. Shows nothing
 * when they agree.
 */
export default function Contradiction({ symbol }) {
  const [alignment, setAlignment] = useState(null);

  const refreshKey = useRefreshKey();

  useEffect(() => {
    let isMounted = true;
    getAlignment(symbol)
      .then((result) => isMounted && setAlignment(result))
      .catch((error) => console.error("Alignment API error:", error));
    return () => {
      isMounted = false;
    };
  }, [symbol, refreshKey]);

  if (alignment?.kind !== "mismatch" || !alignment.why) return null;

  return (
    <div className="contradiction">
      <span className="contradiction__label">Looks contradictory?</span>
      <p className="contradiction__what"><Explain text={alignment.sentence} /></p>
      <p className="contradiction__why"><Explain text={alignment.why} /></p>
    </div>
  );
}
