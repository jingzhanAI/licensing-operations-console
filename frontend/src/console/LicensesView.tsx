import { useDeferredValue, useState } from "react";
import { useLicenses, useRunBatch, useStartRenewal } from "../api/hooks";
import type { User } from "../api/types";
import DataState from "../components/DataState";
import LoadMoreButton from "../components/LoadMoreButton";
import Messages from "../components/Messages";
import SearchField from "../components/SearchField";
import StatusPill from "../components/StatusPill";
import { formatDay } from "../lib/dates";

const FILTERS: Record<string, { label: string; status?: string[]; expiringWithin?: number }> = {
  all: { label: "All licenses" },
  soon: { label: "Expiring within 90 days", expiringWithin: 90 },
  active: { label: "Active", status: ["ACTIVE"] },
  expired: { label: "Expired", status: ["EXPIRED"] },
  suspended: { label: "Suspended", status: ["SUSPENDED"] },
};

export default function LicensesView({
  user,
  onOpen,
}: {
  user: User;
  onOpen: (applicationId: number) => void;
}) {
  const [filter, setFilter] = useState("soon");
  const [search, setSearch] = useState("");
  const { status, expiringWithin } = FILTERS[filter];
  const list = useLicenses({ status, expiringWithin, q: useDeferredValue(search.trim()) });
  const renew = useStartRenewal();
  const batch = useRunBatch();
  const canRenew = user.role !== "reviewer";

  return (
    <section className="card" aria-label="Licenses">
      <div className="toolbar">
        <SearchField label="Search by name or number" value={search} onChange={setSearch} />
        <label className="field">
          Show
          <select value={filter} onChange={(event) => setFilter(event.target.value)}>
            {Object.entries(FILTERS).map(([key, item]) => (
              <option key={key} value={key}>
                {item.label}
              </option>
            ))}
          </select>
        </label>
        {user.role === "supervisor" && (
          <button
            type="button"
            className="btn btn--ghost"
            disabled={batch.isPending}
            onClick={() => batch.mutate()}
          >
            Run renewal batch
          </button>
        )}
      </div>
      {batch.data && (
        <p className="notice" role="status">
          Batch finished: {batch.data.expired} licenses expired, {batch.data.reminded} reminders
          queued.
        </p>
      )}
      <Messages error={renew.error ?? batch.error} />
      <DataState loading={list.isLoading} error={list.error} empty={!list.data?.length}>
        <div className="table-wrap">
          <table className="table">
            <thead>
              <tr>
                <th scope="col">Holder</th>
                <th scope="col">License</th>
                <th scope="col">Valid through</th>
                <th scope="col">Status</th>
                {canRenew && <th scope="col">Renewal</th>}
              </tr>
            </thead>
            <tbody>
              {(list.data ?? []).map((item) => (
                <tr key={item.licenseId}>
                  <td className="primary">{item.applicant.fullName}</td>
                  <td>
                    {item.licenseType.name}
                    <span className="secondary">{item.number}</span>
                  </td>
                  <td className="nowrap">{formatDay(item.expiresOn)}</td>
                  <td>
                    <StatusPill value={item.status} />
                  </td>
                  {canRenew && (
                    <td>
                      {item.renewalBlock ? (
                        <span className="secondary">{item.renewalBlock}</span>
                      ) : (
                        <button
                          type="button"
                          className="btn btn--ghost btn--small"
                          aria-label={`Start renewal for ${item.number}`}
                          disabled={renew.isPending}
                          onClick={() =>
                            renew.mutate(item.licenseId, {
                              onSuccess: (application) => onOpen(application.applicationId),
                            })
                          }
                        >
                          Start renewal
                        </button>
                      )}
                    </td>
                  )}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </DataState>
      <LoadMoreButton hasMore={list.hasMore} loading={list.isLoading} onLoadMore={list.fetchMore} />
    </section>
  );
}
