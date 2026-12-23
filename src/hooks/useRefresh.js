import { createContext, useContext } from "react";

// A number that goes up whenever the page should fetch fresh data (every
// few minutes, on coming back to the tab, or on the Refresh button - see
// App.jsx). Every component that fetches its own data lists it in its
// effect's dependencies; on a refresh it keeps showing what it has until
// the new data arrives, so nothing flashes or jumps.
export const RefreshContext = createContext(0);

export function useRefreshKey() {
  return useContext(RefreshContext);
}
