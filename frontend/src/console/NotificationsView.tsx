import { useNotifications } from "../api/hooks";
import DataState from "../components/DataState";
import LoadMoreButton from "../components/LoadMoreButton";
import { formatDateTime } from "../lib/dates";

export default function NotificationsView() {
  const list = useNotifications();
  return (
    <section className="card" aria-label="Notifications">
      <p className="lead">
        Messages the system wrote for applicants. They are queued here; this demonstration does not
        send email.
      </p>
      <DataState loading={list.isLoading} error={list.error} empty={!list.data?.length}>
        <ul className="messages-list">
          {(list.data ?? []).map((item) => (
            <li key={item.notificationId}>
              <details>
                <summary>
                  <span className="primary">{item.subject}</span>
                  <span className="secondary">
                    To {item.applicant.fullName}, {formatDateTime(item.createdAt)}
                  </span>
                </summary>
                <p className="message-body">{item.body}</p>
              </details>
            </li>
          ))}
        </ul>
      </DataState>
      <LoadMoreButton hasMore={list.hasMore} loading={list.isLoading} onLoadMore={list.fetchMore} />
    </section>
  );
}
