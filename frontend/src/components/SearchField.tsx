import Icon from "./Icon";

export default function SearchField({
  label,
  value,
  onChange,
}: {
  label: string;
  value: string;
  onChange: (value: string) => void;
}) {
  return (
    <label className="field field--search">
      {label}
      <span className="field__control">
        <Icon name="search" size={16} />
        <input
          type="search"
          maxLength={100}
          value={value}
          onChange={(event) => onChange(event.target.value)}
        />
      </span>
    </label>
  );
}
