import { type ReactNode, useState } from "react";
import type { User } from "../api/types";
import BrandMark from "../components/BrandMark";
import Icon, { type IconName } from "../components/Icon";
import { humanize, initialsOf } from "../lib/labels";
import ApplicationDialog from "./ApplicationDialog";
import ApplicationsView from "./ApplicationsView";
import AuditView from "./AuditView";
import LicensesView from "./LicensesView";
import NewApplicationDialog from "./NewApplicationDialog";
import NotificationsView from "./NotificationsView";
import OverviewView from "./OverviewView";

type ViewId = "overview" | "applications" | "licenses" | "notifications" | "audit";

const VIEWS: Array<{ id: ViewId; label: string; icon: IconName; supervisorOnly?: boolean }> = [
  { id: "overview", label: "Overview", icon: "overview" },
  { id: "applications", label: "Applications", icon: "applications" },
  { id: "licenses", label: "Licenses", icon: "licenses" },
  { id: "notifications", label: "Notifications", icon: "notifications" },
  { id: "audit", label: "Audit log", icon: "audit", supervisorOnly: true },
];

/** The signed-in workspace: navigation, the active view, and the open application. */
export default function Console({ user, onSignOut }: { user: User; onSignOut: () => void }) {
  const [view, setView] = useState<ViewId>("overview");
  const [status, setStatus] = useState("OPEN");
  const [openId, setOpenId] = useState<number>();
  const [creating, setCreating] = useState(false);
  const views = VIEWS.filter((item) => !item.supervisorOnly || user.role === "supervisor");
  const canSubmit = user.role !== "reviewer";
  const name = user.fullName ?? user.username;

  const nav = views.map((item) => (
    <button
      key={item.id}
      type="button"
      className={`nav-link${item.id === view ? " is-active" : ""}`}
      aria-current={item.id === view ? "page" : undefined}
      onClick={() => setView(item.id)}
    >
      <Icon name={item.icon} />
      <span>{item.label}</span>
    </button>
  ));

  const body: Record<ViewId, ReactNode> = {
    overview: (
      <OverviewView
        user={user}
        onOpen={setOpenId}
        onStatus={(value) => {
          setStatus(value);
          setView("applications");
        }}
      />
    ),
    applications: <ApplicationsView status={status} onStatus={setStatus} onOpen={setOpenId} />,
    licenses: <LicensesView user={user} onOpen={setOpenId} />,
    notifications: <NotificationsView />,
    audit: <AuditView />,
  };

  return (
    <div className="console">
      <a className="skip-link" href="#content">
        Skip to content
      </a>
      <aside className="side">
        <BrandMark />
        <nav className="side__nav" aria-label="Sections">
          {nav}
        </nav>
        <p className="side__foot">Demonstration system. Every person and rule is fictional.</p>
      </aside>
      <div className="main">
        <header className="bar">
          <span className="who">
            <span className="avatar" aria-hidden="true">
              {initialsOf(name)}
            </span>
            <span>
              <span className="primary">{name}</span>
              <span className="secondary">{humanize(user.role)}</span>
            </span>
          </span>
          <button type="button" className="link-btn" onClick={onSignOut}>
            Sign out
          </button>
        </header>
        <nav className="mobile-nav" aria-label="Sections (compact)">
          {nav}
        </nav>
        <main id="content" className="content">
          <div className="page-head">
            <h1>{views.find((item) => item.id === view)?.label}</h1>
            {canSubmit && (
              <button type="button" className="btn btn--primary" onClick={() => setCreating(true)}>
                <Icon name="plus" size={16} />
                New application
              </button>
            )}
          </div>
          {body[view]}
        </main>
      </div>
      {creating && (
        <NewApplicationDialog
          onClose={() => setCreating(false)}
          onCreated={(id) => {
            setCreating(false);
            setOpenId(id);
          }}
        />
      )}
      {openId !== undefined && (
        <ApplicationDialog key={openId} id={openId} onClose={() => setOpenId(undefined)} />
      )}
    </div>
  );
}
