import React, { useEffect, useState } from "react";
import Explain from "./Explain";
import { getTodayCheck } from "../api/dashboardApi";
import { todayCheckSentences } from "../utils/impactFormat";
import { useRefreshKey } from "../hooks/useRefresh";

/**
 * Card footer: today's main kind of news, checked against what that kind of
 * news has measurably done to this asset before. Replaces the old "AI
 * insight" line, which made general claims nothing on the site had measured.
 * Shows nothing until there is a measured answer.
 */
export default function DataSays({ asset }) {
  const [check, setCheck] = useState(null);

  const refreshKey = useRefreshKey();

  useEffect(() => {
    let isMounted = true;
    getTodayCheck(asset.symbol)
      .then((result) => isMounted && setCheck(result))
      .catch((error) => console.error("Today check API error:", error));
    return () => {
      isMounted = false;
    };
  }, [asset.symbol, refreshKey]);

  const sentences = todayCheckSentences(check, asset.name, { short: true });
  if (!sentences) return null;

  return (
    <footer className="ai-footer data-says">
      <span>What the data says</span>
      <p>
        <Explain text={sentences.join(" ")} />
      </p>
    </footer>
  );
}
