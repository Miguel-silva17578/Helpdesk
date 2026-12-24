import type { Role } from "./api";
import { Field, Options } from "./components";
import { ROLE } from "./labels";

export interface UserValues {
  name: string;
  email: string;
  role: Role;
}

const ROLE_HINT: Record<Role, string> = {
  customer: "Abre chamados e vê só os que abriu.",
  technician: "Vê todos os chamados e atende os que assumir.",
  admin: "Altera qualquer chamado e gerencia os usuários.",
};

export function UserFields({
  values,
  onChange,
  lockRole = false,
}: {
  values: UserValues;
  onChange: (changes: Partial<UserValues>) => void;
  lockRole?: boolean;
}) {
  return (
    <>
      <Field label="Nome">
        {(props) => (
          <input
            {...props}
            required
            maxLength={120}
            autoComplete="off"
            value={values.name}
            onChange={(event) => onChange({ name: event.target.value })}
          />
        )}
      </Field>
      <Field label="E-mail">
        {(props) => (
          <input
            {...props}
            type="email"
            required
            maxLength={255}
            autoComplete="off"
            value={values.email}
            onChange={(event) => onChange({ email: event.target.value })}
          />
        )}
      </Field>
      <Field
        label="Perfil"
        hint={lockRole ? "Você não pode mudar o próprio perfil." : ROLE_HINT[values.role]}
      >
        {(props) => (
          <select
            {...props}
            disabled={lockRole}
            value={values.role}
            onChange={(event) => onChange({ role: event.target.value as Role })}
          >
            <Options labels={ROLE} />
          </select>
        )}
      </Field>
    </>
  );
}
