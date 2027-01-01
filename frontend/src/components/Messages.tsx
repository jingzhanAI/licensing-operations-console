import { ApiError } from "../api/client";

/** Every reason a change was refused, or a general message when the server gave none. */
export default function Messages({ error }: { error: Error | null }) {
  if (!error) {
    return null;
  }
  const messages =
    error instanceof ApiError && error.messages.length > 0
      ? error.messages
      : ["This could not be saved. Please try again."];
  return (
    <div className="messages" role="alert">
      {messages.map((message) => (
        <p key={message}>{message}</p>
      ))}
    </div>
  );
}
