import { useApplications, useLicenses, usePipelineAging, useSummary } from "../api/hooks";
import type { Role, User } from "../api/types";
import DataState from "../components/DataState";
import { formatDay } from "../lib/dates";
import { humanize, toneOf } from "../lib/labels";
import ApplicationsTable from "./ApplicationsTable";

const STAGES = ["SUBMITTED", "IN_REVIEW", "INFO_REQUESTED", "RECOMMENDED"];

/** What each role is responsible for moving forward. */
const QUEUE: Record<Role, { status: string; title: string; empty: string }> = {
  intake: {
    status: "SUBMITTED",
    title: "Waiting for a reviewer",
    empty: "Every submitted application has been picked up.",
  },
  reviewer: {
    status: "SUBMITTED",
    title: "Ready to review",
    empty: "No applications are waiting for review.",
  },
  supervisor: {
    status: "RECOMMENDED",
    title: "Waiting for your decision",
    empty: "No recommendations are waiting for a decision.",
  },
};

export default function OverviewView({
  user,
  onOpen,
  onStatus,
}: {
  user: User;
  onOpen: (id: number) => void;
  onStatus: (status: string) => void;
}) {
  const queue = QUEUE[user.role];
  const summary = useSummary();
  const aging = usePipelineAging(user.role === "supervisor");
  const waiting = useApplications([queue.status], "");
  const expiring = useLicenses({ expiringWithin: 30 });
  const countOf = (status: string) =>
    summary.data ? (summary.data.find((row) => row.status === status)?.count ?? 0) : undefined;

  return (
    <>
      <section aria-labelledby="pipeline-title">
        <h2 id="pipeline-title" className="section-title">
          Open applications
        </h2>
        <ul className="pipeline">
          {STAGES.map((status) => {
            const age = aging.data?.find((row) => row.status === status);
            return (
              <li key={status}>
                <button
                  type="button"
                  className={`stage tone-${toneOf(status)}`}
                  onClick={() => onStatus(status)}
                >
                  <span className="stage__label">{humanize(status)}</span>
                  <span className="stage__count">{countOf(status) ?? "—"}</span>
                  {age && (
                    <span className="secondary">
                      {age.average_age_days} days on average, oldest {age.oldest_age_days}
                    </span>
                  )}
                </button>
              </li>
            );
          })}
        </ul>
      </section>

      <div className="split">
        <section className="card" aria-labelledby="queue-title">
          <h2 id="queue-title" className="section-title">
            {queue.title}
          </h2>
          <DataState
            loading={waiting.isLoading}
            error={waiting.error}
            empty={!waiting.data?.length}
            emptyHint={queue.empty}
          >
            <ApplicationsTable
              applications={(waiting.data ?? []).slice(0, 8)}
              onOpen={onOpen}
              showStatus={false}
            />
          </DataState>
        </section>
        <section className="card" aria-labelledby="expiring-title">
          <h2 id="expiring-title" className="section-title">
            Licenses expiring within 30 days
          </h2>
          <DataState
            loading={expiring.isLoading}
            error={expiring.error}
            empty={!expiring.data?.length}
            emptyHint="No active license expires in the next 30 days."
          >
            <ul className="rows">
              {(expiring.data ?? []).slice(0, 8).map((license) => (
                <li key={license.licenseId}>
                  <span>
                    <span className="primary">{license.applicant.fullName}</span>
                    <span className="secondary">
                      {license.number}, {license.licenseType.name}
                    </span>
                  </span>
                  <span>{formatDay(license.expiresOn)}</span>
                </li>
              ))}
            </ul>
          </DataState>
        </section>
      </div>
    </>
  );
}
