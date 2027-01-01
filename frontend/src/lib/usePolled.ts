"use client";

import { useCallback, useEffect, useState } from "react";
import { ApiError, problemText } from "./api";

export function usePolled<T>(fetcher: () => Promise<T>, intervalMs = 0) {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [tick, setTick] = useState(0);
  const reload = useCallback(() => setTick((n) => n + 1), []);

  useEffect(() => {
    let alive = true;
    const run = async () => {
      try {
        const next = await fetcher();
        if (alive) {
          setData(next);
          setError(null);
        }
      } catch (e) {
        const status = e instanceof ApiError ? e.status : 0;
        if (!alive || status === 401) return;
        if (status === 404) setData(null);
        setError(problemText(e instanceof Error ? { detail: e.message } : e));
      }
    };
    const first = setTimeout(() => void run(), 0);
    const timer = intervalMs > 0 ? setInterval(() => void run(), intervalMs) : undefined;
    return () => {
      alive = false;
      clearTimeout(first);
      if (timer) clearInterval(timer);
    };
  }, [fetcher, intervalMs, tick]);

  return { data, error, reload, setError };
}
