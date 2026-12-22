"use client";

import { useQueryClient } from "@tanstack/react-query";
import { useEffect } from "react";
import { runsApi } from "@/lib/api/runs";
import { labsQuery, modelsQuery } from "./queries";

/**
 * The API's free host sleeps when idle and needs up to a minute to wake. Waking it while the visitor
 * reads the landing page, and asking for the upload page's lists, has them ready on arrival.
 */
export function ApiWarmup() {
  const client = useQueryClient();
  useEffect(() => {
    const start = () => {
      // prefetchQuery never rejects; a failure here is retried by the upload page itself.
      void runsApi
        .wake()
        .then(() => client.prefetchQuery(labsQuery))
        .then(() => client.prefetchQuery(modelsQuery));
    };
    // Defer the wake-up call until after first paint so a sleeping backend never competes with landing hydration.
    if (typeof window.requestIdleCallback === "function") {
      const id = window.requestIdleCallback(start, { timeout: 500 });
      return () => window.cancelIdleCallback(id);
    }
    const id = window.setTimeout(start, 0);
    return () => window.clearTimeout(id);
  }, [client]);
  return null;
}
