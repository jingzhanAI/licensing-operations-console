import { useState } from "react";
import { useApplication, usePerformAction } from "../api/hooks";
import type { ApplicationDetail } from "../api/types";
import DataState from "../components/DataState";
import Messages from "../components/Messages";
import Modal from "../components/Modal";
import StatusPill from "../components/StatusPill";
import { formatDateTime, formatDay } from "../lib/dates";
import { describeChanges, formatMoney, humanize } from "../lib/labels";
import Checklist from "./Checklist";

/** Actions that move the application forward; the rest are shown as secondary buttons. */
const PRIMARY = ["start_review", "resume_review", "recommend", "approve"];

function Decision({ application }: { application: ApplicationDetail }) {
  const [comment, setComment] = useState("");
  const perform = usePerformAction(application.applicationId);
  if (application.actions.length === 0) {
    return null;
  }
  const blocked = application.actions.filter((item) => item.blockers.length > 0);
  const needsComment = application.actions.filter((item) => item.commentRequired);
  return (
    <section aria-labelledby="decision-title" className="decision">
      <h3 id="decision-title">Next step</h3>
      {blocked.map((item) => (
        <div key={item.action} className="blockers">
          <p>{item.label} is not possible yet:</p>
          <ul>
            {item.blockers.map((reason) => (
              <li key={reason}>{reason}</li>
            ))}
          </ul>
        </div>
      ))}
      <label className="field">
        Comment
        {needsComment.length > 0 &&
          ` (required for: ${needsComment.map((item) => item.label.toLowerCase()).join(", ")})`}
        <textarea
          rows={2}
          maxLength={2000}
          value={comment}
          onChange={(event) => setComment(event.target.value)}
        />
      </label>
      <Messages error={perform.error} />
      <div className="buttons">
        {application.actions.map((item) => (
          <button
            key={item.action}
            type="button"
            className={`btn ${PRIMARY.includes(item.action) ? "btn--primary" : "btn--ghost"}`}
            disabled={perform.isPending || item.blockers.length > 0}
            onClick={() =>
              perform.mutate(
                { action: item.action, version: application.version, comment },
                { onSuccess: () => setComment("") },
              )
            }
          >
            {item.label}
          </button>
        ))}
      </div>
    </section>
  );
}

function History({ application }: { application: ApplicationDetail }) {
  return (
    <section aria-labelledby="history-title">
      <h3 id="history-title">History</h3>
      <ol className="history">
        {application.history.map((event) => (
          <li key={event.eventId}>
            <span className="primary">{humanize(event.action)}</span>
            <span className="secondary">
              {event.actor}, {formatDateTime(event.occurredAt)}
            </span>
            {describeChanges(event.changes).map((line) => (
              <span key={line} className="history__line">
                {line}
              </span>
            ))}
            {event.comment && <span className="history__comment">{event.comment}</span>}
          </li>
        ))}
      </ol>
    </section>
  );
}

/** One application: its facts, its checks, what can happen next, and its history. */
export default function ApplicationDialog({ id, onClose }: { id: number; onClose: () => void }) {
  const query = useApplication(id);
  const item = query.data;
  return (
    <Modal label={item ? `Application ${item.number}` : "Application"} wide onClose={onClose}>
      <DataState loading={query.isFetching} error={query.error} empty={!item}>
        {item && (
          <>
            <header className="dialog__head">
              <h2>{item.applicant.fullName}</h2>
              <StatusPill value={item.status} />
            </header>
            <p className="lead">
              {item.number}: {item.licenseType.name.toLowerCase()}{" "}
              {item.kind === "RENEWAL" ? "renewal" : "license"}, submitted{" "}
              {formatDay(item.submittedOn)}. Fee{" "}
              {formatMoney(
                item.kind === "RENEWAL" ? item.licenseType.renewalFeeCents : item.licenseType.feeCents,
              )}
              .{item.licenseNumber && ` License ${item.licenseNumber}.`}
              {item.recommendedBy && ` Recommended by ${item.recommendedBy}.`}
            </p>
            <div className="dialog__columns">
              <div>
                <Checklist key={item.version} application={item} />
                <Decision application={item} />
              </div>
              <History application={item} />
            </div>
          </>
        )}
      </DataState>
    </Modal>
  );
}
