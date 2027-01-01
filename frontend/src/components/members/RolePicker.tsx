import type { RoleGuide } from "@/lib/api";
import type { Role } from "@/lib/permissions";

type Props = { idPrefix: string; label: string; roles: RoleGuide["roles"]; chosen: Role[]; onChange: (roles: Role[]) => void };

export function RolePicker({ idPrefix, label, roles, chosen, onChange }: Props) {
  return (
    <fieldset>
      <legend className="mb-2 text-sm font-medium">{label}</legend>
      <div className="grid gap-2 sm:grid-cols-2">
        {roles.map((role) => {
          const id = `${idPrefix}-${role.key}`;
          const on = chosen.includes(role.key);
          return (
            <div key={role.key} className="flex items-start gap-3 rounded-lg border border-line p-3">
              <input
                id={id}
                type="checkbox"
                checked={on}
                aria-describedby={`${id}-hint`}
                onChange={() => onChange(on ? chosen.filter((r) => r !== role.key) : [...chosen, role.key])}
                className="mt-0.5 size-4 shrink-0 cursor-pointer accent-[var(--primary)]"
              />
              <div>
                <label htmlFor={id} className="cursor-pointer text-sm font-medium">{role.name}</label>
                <p id={`${id}-hint`} className="text-xs text-muted">{role.hint}</p>
              </div>
            </div>
          );
        })}
      </div>
    </fieldset>
  );
}
