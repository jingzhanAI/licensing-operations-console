import { QueryClient, QueryObserver } from "@tanstack/react-query";
import { describe, expect, it } from "vitest";
import { ME_KEY, setSessionUser } from "./auth";
import type { User } from "./types";

const ada: User = { userId: 1, username: "ada", fullName: "Ada", role: "supervisor" };

describe("setSessionUser", () => {
  it("notifies an existing current-user subscriber (regression: login screen did not switch)", () => {
    const client = new QueryClient();
    client.setQueryData(ME_KEY, null);
    // Like App: subscribed to the current-user query before signing in.
    const observer = new QueryObserver(client, { queryKey: ME_KEY, enabled: false });
    const seen: unknown[] = [];
    const unsubscribe = observer.subscribe((result) => seen.push(result.data));

    setSessionUser(client, ada);

    expect(seen[seen.length - 1]).toEqual(ada);
    unsubscribe();
  });

  it("drops the previous user's cached data", () => {
    const client = new QueryClient();
    client.setQueryData(["/applications/summary", undefined], [{ status: "SUBMITTED", count: 3 }]);
    setSessionUser(client, null);
    expect(client.getQueryData(["/applications/summary", undefined])).toBeUndefined();
    expect(client.getQueryData(ME_KEY)).toBeNull();
  });
});
