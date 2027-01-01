/** Data hooks for the licensing API, built on TanStack Query. */
import {
  type QueryClient,
  useInfiniteQuery,
  useMutation,
  useQuery,
  useQueryClient,
} from "@tanstack/react-query";
import { apiGet, apiPost, type QueryParams } from "./client";
import type {
  Application,
  ApplicationDetail,
  AuditEvent,
  BatchResult,
  License,
  LicenseType,
  NewApplication,
  Notification,
  Page,
  PipelineAging,
  StatusCount,
} from "./types";

export interface ListResult<T> {
  data: T[] | undefined;
  /** True while any request for this data is in flight. */
  isLoading: boolean;
  error: Error | undefined;
  hasMore: boolean;
  fetchMore: () => Promise<void>;
}

function useList<T>(path: string, params: QueryParams = {}): ListResult<T> {
  const query = useInfiniteQuery({
    queryKey: [path, params],
    queryFn: ({ pageParam, signal }) =>
      apiGet<Page<T>>(path, { pageSize: 15, ...params, cursor: pageParam }, signal),
    initialPageParam: undefined as string | undefined,
    getNextPageParam: (lastPage) => lastPage.nextCursor,
  });
  return {
    data: query.data?.pages.flatMap((page) => page.items),
    isLoading: query.isFetching,
    error: query.error ?? undefined,
    hasMore: query.hasNextPage,
    fetchMore: async () => {
      await query.fetchNextPage();
    },
  };
}

function useValue<T>(path: string, enabled = true) {
  return useQuery({
    queryKey: [path],
    queryFn: ({ signal }) => apiGet<T>(path, undefined, signal),
    enabled,
  });
}

export const useLicenseTypes = () => useValue<LicenseType[]>("/license-types");
export const useSummary = () => useValue<StatusCount[]>("/applications/summary");
export const usePipelineAging = (enabled: boolean) =>
  useValue<PipelineAging[]>("/reports/pipeline_aging", enabled);

export const useApplications = (status: string[], q: string) =>
  useList<Application>("/applications", { status, q: q || undefined });
export const useLicenses = (params: { status?: string[]; expiringWithin?: number; q?: string }) =>
  useList<License>("/licenses", { ...params, q: params.q || undefined });
export const useNotifications = () => useList<Notification>("/notifications");
export const useAuditEvents = () => useList<AuditEvent>("/audit-events");

const detailKey = (id: number) => ["/application-detail", id];

export function useApplication(id: number) {
  return useQuery({
    queryKey: detailKey(id),
    queryFn: ({ signal }) => apiGet<ApplicationDetail>(`/applications/${id}`, undefined, signal),
  });
}

/** Everything except the session may have changed after a write. */
function refreshAll(queryClient: QueryClient) {
  return queryClient.invalidateQueries({ predicate: (query) => query.queryKey[0] !== "auth" });
}

/** A write that returns the updated application. */
function useApplicationWrite<V>(write: (values: V) => Promise<ApplicationDetail>) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: write,
    onSuccess: (application) => {
      queryClient.setQueryData(detailKey(application.applicationId), application);
      void refreshAll(queryClient);
    },
  });
}

export function useSubmitApplication() {
  return useApplicationWrite((values: NewApplication) => apiPost("/applications", values));
}

export function useStartRenewal() {
  return useApplicationWrite((licenseId: number) => apiPost(`/licenses/${licenseId}/renewals`));
}

export function useUpdateChecks(id: number) {
  return useApplicationWrite(
    (values: {
      version: number;
      feePaid?: boolean;
      educationHours?: number;
      backgroundCheck?: string;
    }) => apiPost(`/applications/${id}/checks`, values),
  );
}

export function usePerformAction(id: number) {
  return useApplicationWrite((values: { action: string; version: number; comment: string }) =>
    apiPost(`/applications/${id}/actions`, values),
  );
}

export function useRunBatch() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: () => apiPost<BatchResult>("/batch/renewals"),
    onSuccess: () => refreshAll(queryClient),
  });
}
