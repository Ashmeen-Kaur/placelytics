import { DependencyList, useCallback, useEffect, useRef, useState } from "react";

export interface AsyncState<T> { data: T | null; loading: boolean; error: string | null; reload: () => void }

/** Runs an async function whenever deps change; exposes loading/error state and a reload() trigger. */
export function useAsync<T>(fn: () => Promise<T>, deps: DependencyList = []): AsyncState<T> {
  const [data, setData] = useState<T | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [tick, setTick] = useState(0);
  const seq = useRef(0);

  useEffect(() => {
    const id = ++seq.current;
    setLoading(true);
    setError(null);
    fn()
      .then((d) => { if (id === seq.current) setData(d); })
      .catch((e: unknown) => { if (id === seq.current) setError(e instanceof Error ? e.message : "Something went wrong"); })
      .finally(() => { if (id === seq.current) setLoading(false); });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [...deps, tick]);

  const reload = useCallback(() => setTick((t) => t + 1), []);
  return { data, loading, error, reload };
}
