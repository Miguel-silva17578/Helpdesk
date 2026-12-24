export type Role = "customer" | "technician" | "admin";
export type Status = "open" | "in_progress" | "waiting_customer" | "closed";
export type Priority = "low" | "medium" | "high" | "urgent";
export type Category = "hardware" | "software" | "network" | "access" | "other";

export interface User {
  id: number;
  name: string;
  email: string;
  role: Role;
  is_active: boolean;
  must_change_password: boolean;
}

export interface Person {
  id: number;
  name: string;
  role: Role;
}

export interface Ticket {
  id: number;
  title: string;
  description: string;
  status: Status;
  priority: Priority;
  category: Category;
  requester: Person;
  assignee: Person | null;
  /** Ninguém pode atender o chamado agora, então a equipe pode assumir. */
  claimable: boolean;
  created_at: string;
  updated_at: string;
  closed_at: string | null;
}

export interface Comment {
  id: number;
  author: Person;
  body: string;
  created_at: string;
}

export interface Page<T> {
  items: T[];
  total: number;
}

export class ApiError extends Error {
  readonly status: number;

  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

const FIELD_NAMES: Record<string, string> = {
  title: "título",
  description: "descrição",
  category: "categoria",
  body: "resposta",
  name: "nome",
  email: "e-mail",
  password: "senha",
  current_password: "senha atual",
  new_password: "nova senha",
  role: "perfil",
};

/** Converte a resposta de erro da API em uma frase para a pessoa. */
function errorMessage(status: number, body: unknown): string {
  const detail =
    typeof body === "object" && body !== null && "detail" in body
      ? body.detail
      : null;
  if (typeof detail === "string" && status < 500) return detail;
  if (Array.isArray(detail)) {
    const fields = detail.map((item: { loc?: unknown[] }) => {
      const name = String(item.loc?.at(-1) ?? "");
      return FIELD_NAMES[name] ?? name;
    });
    return `Confira o que foi preenchido em: ${[...new Set(fields)].join(", ")}.`;
  }
  return "O servidor não conseguiu responder. Tente de novo em instantes.";
}

let onSessionEnd = () => {};

/** Define o que fazer quando a API avisa que a sessão acabou. */
export function setSessionEndHandler(handler: () => void) {
  onSessionEnd = handler;
}

async function request<T>(
  method: string,
  path: string,
  { body, isLogin = false }: { body?: unknown; isLogin?: boolean } = {},
): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`/api/v1${path}`, {
      method,
      credentials: "same-origin",
      headers: {
        // Prova à API que a requisição partiu destas telas, não de outro site.
        "X-Helpdesk-Client": "web",
        ...(body === undefined ? {} : { "Content-Type": "application/json" }),
      },
      body: body === undefined ? undefined : JSON.stringify(body),
    });
  } catch {
    throw new ApiError(0, "Sem conexão com o servidor. Verifique sua internet.");
  }

  if (response.status === 204) return undefined as T;
  const data: unknown = await response.json().catch(() => null);
  if (!response.ok) {
    if (response.status === 401 && !isLogin) onSessionEnd();
    throw new ApiError(response.status, errorMessage(response.status, data));
  }
  return data as T;
}

const MAX_PAGE = 100;

/** Busca todas as páginas de uma lista curta, como a conversa de um chamado. */
async function fetchAll<T extends { id: number }>(path: string): Promise<T[]> {
  const items = new Map<number, T>();
  const separator = path.includes("?") ? "&" : "?";
  for (let offset = 0; ; offset += MAX_PAGE) {
    const page = await request<Page<T>>(
      "GET",
      `${path}${separator}limit=${MAX_PAGE}&offset=${offset}`,
    );
    for (const item of page.items) items.set(item.id, item);
    if (offset + page.items.length >= page.total || !page.items.length) {
      return [...items.values()];
    }
  }
}

export const api = {
  login: async (email: string, password: string) => {
    const result = await request<{ user: User }>("POST", "/auth/browser-login", {
      body: { email, password },
      isLogin: true,
    });
    return result.user;
  },
  logout: () => request<void>("POST", "/auth/logout"),
  // Sem sessão, a resposta 401 é esperada: é assim que o app descobre.
  me: () => request<User>("GET", "/auth/me", { isLogin: true }),
  changePassword: (currentPassword: string, newPassword: string) =>
    request<void>("POST", "/auth/change-password", {
      body: { current_password: currentPassword, new_password: newPassword },
    }),

  listTickets: (query: URLSearchParams) =>
    request<Page<Ticket>>("GET", `/tickets?${query}`),
  getTicket: (id: number) => request<Ticket>("GET", `/tickets/${id}`),
  createTicket: (data: { title: string; description: string; category: Category }) =>
    request<Ticket>("POST", "/tickets", { body: data }),
  updateTicket: (
    id: number,
    changes: { status?: Status; priority?: Priority; category?: Category },
  ) => request<Ticket>("PATCH", `/tickets/${id}`, { body: changes }),
  claimTicket: (id: number) => request<Ticket>("POST", `/tickets/${id}/claim`),
  assignTicket: (id: number, assigneeId: number) =>
    request<Ticket>("PUT", `/tickets/${id}/assignee`, {
      body: { assignee_id: assigneeId },
    }),
  listComments: (id: number) => fetchAll<Comment>(`/tickets/${id}/comments`),
  addComment: (id: number, body: string) =>
    request<Comment>("POST", `/tickets/${id}/comments`, { body: { body } }),

  listUsers: (limit: number, offset: number) =>
    request<Page<User>>("GET", `/users?limit=${limit}&offset=${offset}`),
  listAssignable: () => fetchAll<User>("/users?assignable=true"),
  getUser: (id: number) => request<User>("GET", `/users/${id}`),
  createUser: (data: { name: string; email: string; password: string; role: Role }) =>
    request<User>("POST", "/users", { body: data }),
  updateUser: (
    id: number,
    changes: { name?: string; email?: string; role?: Role; is_active?: boolean },
  ) => request<User>("PATCH", `/users/${id}`, { body: changes }),
  resetPassword: (id: number, newPassword: string) =>
    request<void>("POST", `/users/${id}/reset-password`, {
      body: { new_password: newPassword },
    }),
};
