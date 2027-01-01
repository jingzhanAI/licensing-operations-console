import { useAuditEvents } from "../api/hooks";
import DataState from "../components/DataState";
import LoadMoreButton from "../components/LoadMoreButton";
import { formatDateTime } from "../lib/dates";
import { describeChanges, humanize } from "../lib/labels";

export default function AuditView() {
  const list = useAuditEvents();
  return (
    <section className="card" aria-label="Audit log">
      <p className="lead">Every change, newest first. The database refuses edits to this log.</p>
      <DataState loading={list.isLoading} error={list.error} empty={!list.data?.length}>
        <div className="table-wrap">
          <table className="table">
            <thead>
              <tr>
                <th scope="col">When</th>
                <th scope="col">Who</th>
                <th scope="col">Action</th>
                <th scope="col">Record</th>
                <th scope="col">Details</th>
              </tr>
            </thead>
            <tbody>
              {(list.data ?? []).map((event) => {
                const moved = event.fromStatus && event.fromStatus !== event.toStatus;
                return (
                  <tr key={event.eventId}>
                    <td className="nowrap">{formatDateTime(event.occurredAt)}</td>
                    <td>
                      {event.actor}
                      <span className="secondary">{humanize(event.actorRole)}</span>
                    </td>
                    <td>{humanize(event.action)}</td>
                    <td className="nowrap">{event.entityNumber}</td>
                    <td>
                      {moved && (
                        <span className="block">
                          {humanize(event.fromStatus)} → {humanize(event.toStatus)}
                        </span>
                      )}
                      {describeChanges(event.changes).map((line) => (
                        <span key={line} className="block">
                          {line}
                        </span>
                      ))}
                      {event.comment && <span className="secondary">{event.comment}</span>}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </DataState>
      <LoadMoreButton hasMore={list.hasMore} loading={list.isLoading} onLoadMore={list.fetchMore} />
    </section>
  );
}
