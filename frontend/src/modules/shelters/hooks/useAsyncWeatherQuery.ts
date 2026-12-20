import { useCallback, useEffect, useRef, useState } from "react";
import axios from "axios";
import type { AsyncState } from "../types";
import {
  normalizeShelterApiError,
  type ShelterApiError,
} from "../services/shelterService";

export interface UseAsyncWeatherQueryResult<T> {
  state: AsyncState<T, ShelterApiError>;
  data: T | null;
  error: ShelterApiError | null;
  isIdle: boolean;
  isLoading: boolean;
  isSuccess: boolean;
  isError: boolean;
  retry: () => void;
}

function isAbortLikeError(error: unknown): boolean {
  if (axios.isCancel(error)) return true;
  if (error instanceof DOMException && error.name === "AbortError") return true;
  if (typeof error === "object" && error !== null && "name" in error) {
    const name = (error as { name?: unknown }).name;
    return name === "AbortError" || name === "CanceledError";
  }
  return false;
}

/**
 * Shared internal async query hook providing:
 * - `idle | loading | success | error` state machine
 * - `AbortController` cancellation on dependency change or unmount
 * - monotonic request ID guard preventing stale responses from overwriting newer ones
 * - explicit `enabled` gate (prevents automatic unauthenticated requests)
 * - safe `retry()` trigger without unhandled promise rejections
 */
export function useAsyncWeatherQuery<T>(
  enabled: boolean,
  fetcher: (signal: AbortSignal) => Promise<T>,
  depsKey: string
): UseAsyncWeatherQueryResult<T> {
  const [state, setState] = useState<AsyncState<T, ShelterApiError>>({
    status: "idle",
    data: null,
    error: null,
  });
  const [retryTick, setRetryTick] = useState(0);
  const requestIdRef = useRef(0);
  const dataDepsKeyRef = useRef<string | null>(null);
  const fetcherRef = useRef(fetcher);
  fetcherRef.current = fetcher;

  const retry = useCallback(() => {
    setRetryTick((tick) => tick + 1);
  }, []);

  useEffect(() => {
    if (!enabled) {
      requestIdRef.current += 1;
      dataDepsKeyRef.current = null;
      setState({ status: "idle", data: null, error: null });
      return;
    }

    const controller = new AbortController();
    const currentRequestId = requestIdRef.current + 1;
    requestIdRef.current = currentRequestId;

    const isSameDepsKey = dataDepsKeyRef.current === depsKey;
    if (!isSameDepsKey) {
      dataDepsKeyRef.current = null;
    }

    setState((prev) => ({
      status: "loading",
      data: isSameDepsKey ? prev.data : null,
      error: null,
    }));

    fetcherRef
      .current(controller.signal)
      .then((result) => {
        if (controller.signal.aborted || requestIdRef.current !== currentRequestId) {
          return;
        }
        dataDepsKeyRef.current = depsKey;
        setState({ status: "success", data: result, error: null });
      })
      .catch((err: unknown) => {
        if (
          controller.signal.aborted ||
          requestIdRef.current !== currentRequestId ||
          isAbortLikeError(err)
        ) {
          return;
        }
        const normalized = normalizeShelterApiError(err);
        setState((prev) => ({
          status: "error",
          data: dataDepsKeyRef.current === depsKey ? prev.data : null,
          error: normalized,
        }));
      });

    return () => {
      controller.abort();
    };
  }, [enabled, depsKey, retryTick]);

  return {
    state,
    data: state.data,
    error: state.error,
    isIdle: state.status === "idle",
    isLoading: state.status === "loading",
    isSuccess: state.status === "success",
    isError: state.status === "error",
    retry,
  };
}
