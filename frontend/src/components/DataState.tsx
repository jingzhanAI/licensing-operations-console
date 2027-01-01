import type { ReactNode } from "react";
import { ApiError } from "../api/client";

/** Wraps a data region with its error, no-access, loading, and empty states. */
export default function DataState({
  loading,
  error,
  empty,
  emptyHint = "Try another filter or search.",
  children,
}: {
  loading: boolean;
  error?: Error | null;
  empty: boolean;
  emptyHint?: string;
  children: ReactNode;
}) {
  if (error) {
    const forbidden = error instanceof ApiError && error.status === 403;
    return (
      <div className="state state--error" role="alert">
        <p className="state__title">
          {forbidden ? "Your role cannot see this" : "This section could not be loaded"}
        </p>
        <p>{forbidden ? "Ask a supervisor if you need it." : "Reload the page to try again."}</p>
      </div>
    );
  }
  if (empty) {
    return loading ? (
      <p className="state" role="status">
        Loading…
      </p>
    ) : (
      <div className="state">
        <p className="state__title">Nothing here</p>
        <p>{emptyHint}</p>
      </div>
    );
  }
  return <div aria-busy={loading}>{children}</div>;
}
