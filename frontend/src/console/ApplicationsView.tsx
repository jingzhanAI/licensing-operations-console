import { useDeferredValue, useState } from "react";
import { useApplications } from "../api/hooks";
import DataState from "../components/DataState";
import LoadMoreButton from "../components/LoadMoreButton";
import SearchField from "../components/SearchField";
import { humanize } from "../lib/labels";
import ApplicationsTable from "./ApplicationsTable";

const OPEN = ["SUBMITTED", "IN_REVIEW", "INFO_REQUESTED", "RECOMMENDED"];
const CLOSED = ["APPROVED", "DENIED", "WITHDRAWN"];

export default function ApplicationsView({
  status,
  onStatus,
  onOpen,
}: {
  /** One status, "OPEN", or "ALL". */
  status: string;
  onStatus: (status: string) => void;
  onOpen: (id: number) => void;
}) {
  const [search, setSearch] = useState("");
  const q = useDeferredValue(search.trim());
  const statuses = status === "OPEN" ? OPEN : status === "ALL" ? [] : [status];
  const list = useApplications(statuses, q);
  return (
    <section className="card" aria-label="Applications">
      <div className="toolbar">
        <SearchField label="Search by name or number" value={search} onChange={setSearch} />
        <label className="field">
          Status
          <select value={status} onChange={(event) => onStatus(event.target.value)}>
            <option value="OPEN">All open</option>
            {OPEN.concat(CLOSED).map((value) => (
              <option key={value} value={value}>
                {humanize(value)}
              </option>
            ))}
            <option value="ALL">Everything</option>
          </select>
        </label>
      </div>
      <DataState loading={list.isLoading} error={list.error} empty={!list.data?.length}>
        <ApplicationsTable applications={list.data ?? []} onOpen={onOpen} />
      </DataState>
      <LoadMoreButton hasMore={list.hasMore} loading={list.isLoading} onLoadMore={list.fetchMore} />
    </section>
  );
}
