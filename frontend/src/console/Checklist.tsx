import { type FormEvent, useState } from "react";
import { useUpdateChecks } from "../api/hooks";
import type { ApplicationDetail } from "../api/types";
import Messages from "../components/Messages";
import StatusPill from "../components/StatusPill";

/** The three eligibility checks. Fields this role may change are inputs; the rest are text. */
export default function Checklist({ application }: { application: ApplicationDetail }) {
  const save = useUpdateChecks(application.applicationId);
  const [feePaid, setFeePaid] = useState(application.feePaid);
  const [hours, setHours] = useState(String(application.educationHours));
  const [background, setBackground] = useState<string>(application.backgroundCheck);
  const can = (check: ApplicationDetail["editableChecks"][number]) =>
    application.editableChecks.includes(check);

  const changed =
    feePaid !== application.feePaid ||
    hours !== String(application.educationHours) ||
    background !== application.backgroundCheck;

  function submit(event: FormEvent) {
    event.preventDefault();
    save.mutate({
      version: application.version,
      feePaid: can("fee_paid") ? feePaid : undefined,
      educationHours: can("education_hours") ? Number(hours) : undefined,
      backgroundCheck: can("background_check") ? background : undefined,
    });
  }

  return (
    <form onSubmit={submit} className="checklist" aria-labelledby="checks-title">
      <h3 id="checks-title">Eligibility checks</h3>
      <div className="check">
        <span id="check-fee">Application fee</span>
        {can("fee_paid") ? (
          <label className="check__toggle">
            <input
              type="checkbox"
              checked={feePaid}
              onChange={(event) => setFeePaid(event.target.checked)}
            />
            Paid
          </label>
        ) : (
          <StatusPill
            value={application.feePaid ? "CLEAR" : "PENDING"}
            label={application.feePaid ? "Paid" : "Not recorded"}
          />
        )}
      </div>
      <div className="check">
        <label htmlFor="check-hours">Education hours, {application.requiredHours} required</label>
        {can("education_hours") ? (
          <input
            id="check-hours"
            type="number"
            min={0}
            max={2000}
            required
            value={hours}
            onChange={(event) => setHours(event.target.value)}
          />
        ) : (
          <StatusPill
            value={application.educationHours >= application.requiredHours ? "CLEAR" : "PENDING"}
            label={`${application.educationHours} hours`}
          />
        )}
      </div>
      <div className="check">
        <label htmlFor="check-background">Background check</label>
        {can("background_check") ? (
          <select
            id="check-background"
            value={background}
            onChange={(event) => setBackground(event.target.value)}
          >
            <option value="PENDING">Pending</option>
            <option value="CLEAR">Clear</option>
            <option value="FLAGGED">Flagged</option>
          </select>
        ) : (
          <StatusPill value={application.backgroundCheck} />
        )}
      </div>
      <Messages error={save.error} />
      {application.editableChecks.length > 0 && (
        <button type="submit" className="btn btn--ghost" disabled={!changed || save.isPending}>
          Save checks
        </button>
      )}
    </form>
  );
}
