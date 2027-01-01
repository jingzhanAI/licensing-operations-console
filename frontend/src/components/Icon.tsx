/** Outline icons drawn on a 24×24 grid for this console. */
const PATHS = {
  overview: "M4 4h7v7H4zM13 4h7v4h-7zM13 10h7v10h-7zM4 13h7v7H4z",
  applications: "M6 3h9l4 4v14H6zM15 3v4h4M9 12h7M9 16h7",
  licenses: "M3 6h18v12H3zM6.5 15a2.5 2.5 0 0 1 5 0M9 11.5a1.5 1.5 0 1 0 0-3 1.5 1.5 0 0 0 0 3M14 10h4M14 14h4",
  notifications: "M4 6h16v12H4zM4 7l8 6 8-6",
  audit: "M12 4a8 8 0 1 0 0 16 8 8 0 0 0 0-16M12 8v4l3 2",
  search: "M11 4a7 7 0 1 0 0 14 7 7 0 0 0 0-14zM20 20l-4-4",
  plus: "M12 5v14M5 12h14",
} as const;

export type IconName = keyof typeof PATHS;

export default function Icon({ name, size = 20 }: { name: IconName; size?: number }) {
  return (
    <svg
      className="icon"
      width={size}
      height={size}
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.5"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
      focusable="false"
    >
      <path d={PATHS[name]} />
    </svg>
  );
}
