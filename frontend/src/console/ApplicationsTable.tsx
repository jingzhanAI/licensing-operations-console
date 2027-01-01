import type { Application } from "../api/types";
import StatusPill from "../components/StatusPill";
import { formatDay } from "../lib/dates";

export default function ApplicationsTable({
  applications,
  onOpen,
  showStatus = true,
}: {
  applications: Application[];
  onOpen: (id: number) => void;
  showStatus?: boolean;
}) {
  return (
    <div className="table-wrap">
      <table className="table">
        <thead>
          <tr>
            <th scope="col">Applicant</th>
            <th scope="col">License</th>
            <th scope="col">Submitted</th>
            {showStatus && <th scope="col">Assigned to</th>}
            {showStatus && <th scope="col">Status</th>}
          </tr>
        </thead>
        <tbody>
          {applications.map((item) => (
            <tr key={item.applicationId}>
              <td>
                <button
                  type="button"
                  className="row-link"
                  onClick={() => onOpen(item.applicationId)}
                >
                  {item.applicant.fullName}
                </button>
                <span className="secondary">{item.number}</span>
              </td>
              <td>
                {item.licenseType.name}
                <span className="secondary">
                  {item.kind === "RENEWAL" ? "Renewal" : "New license"}
                </span>
              </td>
              <td className="nowrap">{formatDay(item.submittedOn)}</td>
              {showStatus && <td>{item.assignedTo ?? <span className="muted">Nobody yet</span>}</td>}
              {showStatus && (
                <td>
                  <StatusPill value={item.status} />
                </td>
              )}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
