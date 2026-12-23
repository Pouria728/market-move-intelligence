import { useEffect, useState } from "react";
import { getMacroSnapshot } from "../api/dashboardApi";
import { useRefreshKey } from "./useRefresh";

// Unlike usePriceStats, there's no overview payload to fall back to here -
// macro context isn't part of any per-asset endpoint, so every window
// (including the default 24h) needs its own live fetch.
export default function useMacroSnapshot(hours) {
  const [rows, setRows] = useState([]);
  const [isLoading, setIsLoading] = useState(true);
  const [hasError, setHasError] = useState(false);
  const refreshKey = useRefreshKey();

  useEffect(() => {
    let cancelled = false;
    // A background refresh keeps the rows on screen ("loading" only first time).
    setIsLoading((wasLoading) => wasLoading);

    getMacroSnapshot(hours)
      .then((result) => {
        if (!cancelled) {
          setRows(result);
          setHasError(false);
        }
      })
      .catch(() => {
        if (!cancelled) {
          setHasError(true);
        }
      })
      .finally(() => {
        if (!cancelled) {
          setIsLoading(false);
        }
      });

    return () => {
      cancelled = true;
    };
  }, [hours, refreshKey]);

  return { rows, isLoading, hasError };
}
