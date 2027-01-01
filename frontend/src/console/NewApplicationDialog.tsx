import { type FormEvent, useState } from "react";
import { useLicenseTypes, useSubmitApplication } from "../api/hooks";
import Messages from "../components/Messages";
import Modal from "../components/Modal";
import { formatMoney } from "../lib/labels";

export default function NewApplicationDialog({
  onClose,
  onCreated,
}: {
  onClose: () => void;
  onCreated: (id: number) => void;
}) {
  const types = useLicenseTypes();
  const submit = useSubmitApplication();
  const [typeCode, setTypeCode] = useState("");
  const selected = types.data?.find((item) => item.code === typeCode);

  function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const text = (name: string) => String(form.get(name) ?? "");
    submit.mutate(
      {
        typeCode,
        firstName: text("firstName"),
        lastName: text("lastName"),
        email: text("email"),
      },
      { onSuccess: (application) => onCreated(application.applicationId) },
    );
  }

  return (
    <Modal label="New application" onClose={onClose}>
      <h2>New application</h2>
      <form className="stack" onSubmit={onSubmit}>
        <label className="field">
          License type
          <select required value={typeCode} onChange={(event) => setTypeCode(event.target.value)}>
            <option value="">Choose a license type</option>
            {(types.data ?? []).map((item) => (
              <option key={item.code} value={item.code}>
                {item.name}
              </option>
            ))}
          </select>
        </label>
        {selected && (
          <p className="secondary">
            {formatMoney(selected.feeCents)} fee, {selected.requiredHours} education hours, valid{" "}
            {selected.termMonths} months.
          </p>
        )}
        <label className="field">
          First name
          <input name="firstName" required maxLength={100} autoComplete="off" />
        </label>
        <label className="field">
          Last name
          <input name="lastName" required maxLength={100} autoComplete="off" />
        </label>
        <label className="field">
          Email
          <input name="email" type="email" required maxLength={255} autoComplete="off" />
        </label>
        <Messages error={submit.error} />
        <button type="submit" className="btn btn--primary" disabled={submit.isPending}>
          Submit application
        </button>
      </form>
    </Modal>
  );
}
