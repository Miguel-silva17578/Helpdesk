import type { Category, Priority, Role, Status } from "./api";

export const STATUS: Record<Status, string> = {
  open: "Na fila",
  in_progress: "Em atendimento",
  waiting_customer: "Aguardando cliente",
  closed: "Fechado",
};

export const PRIORITY: Record<Priority, string> = {
  low: "Baixa",
  medium: "Média",
  high: "Alta",
  urgent: "Urgente",
};

export const CATEGORY: Record<Category, string> = {
  hardware: "Equipamento",
  software: "Programa",
  network: "Rede e internet",
  access: "Acesso e senhas",
  other: "Outro",
};

export const ROLE: Record<Role, string> = {
  customer: "Cliente",
  technician: "Técnico",
  admin: "Administrador",
};

const dateTime = new Intl.DateTimeFormat("pt-BR", {
  dateStyle: "short",
  timeStyle: "short",
});

export function formatDate(value: string): string {
  return dateTime.format(new Date(value));
}
