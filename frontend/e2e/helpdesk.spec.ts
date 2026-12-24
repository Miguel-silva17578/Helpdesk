import { expect, test, type Browser, type Page } from "@playwright/test";

const ADMIN_PASSWORD = "girafa azul no telhado";
const PAYLOAD = '<img src=x onerror="document.title=1337"><b>oi</b>';

test.describe.configure({ mode: "serial" });

let admin: Page;
let customer: Page;
let technician: Page;

/** Abre um navegador separado e anota erros e bloqueios da política. */
async function newPerson(browser: Browser): Promise<Page> {
  const page = await (await browser.newContext()).newPage();
  page.on("pageerror", (error) => problems.push(error.message));
  page.on("console", (message) => {
    if (message.text().includes("Content Security Policy")) {
      problems.push(message.text());
    }
  });
  return page;
}
const problems: string[] = [];

async function signIn(page: Page, email: string, password: string) {
  await page.getByLabel("E-mail").fill(email);
  await page.getByLabel("Senha").fill(password);
  await page.getByRole("button", { name: "Entrar" }).click();
}

async function createUser(name: string, email: string, role: string) {
  await admin.goto("/usuarios/novo");
  await admin.getByLabel("Nome").fill(name);
  await admin.getByLabel("E-mail").fill(email);
  await admin.getByLabel("Perfil").selectOption({ label: role });
  await admin.getByRole("button", { name: "Criar usuário" }).click();
  return admin.locator(".secret code").innerText();
}

async function firstAccess(page: Page, email: string, provisional: string) {
  await page.goto("/");
  await signIn(page, email, provisional);
  await expect(page.getByRole("heading", { name: "Crie sua senha" })).toBeVisible();
  // Nenhuma outra tela abre antes da troca.
  await page.goto("/chamados");
  await expect(page.getByRole("heading", { name: "Crie sua senha" })).toBeVisible();
  await page.getByLabel("Senha provisória").fill(provisional);
  await page.getByLabel("Nova senha", { exact: true }).fill(`nuvem verde de ${email}`);
  await page.getByLabel("Repita a nova senha").fill(`nuvem verde de ${email}`);
  await page.getByRole("button", { name: "Salvar nova senha" }).click();
  await expect(page.getByRole("heading", { name: /chamados/i })).toBeVisible();
}

test.beforeAll(async ({ browser }) => {
  admin = await newPerson(browser);
  customer = await newPerson(browser);
  technician = await newPerson(browser);
});

test.afterAll(() => {
  expect(problems).toEqual([]);
});

test("login recusa senha errada e guarda a sessão fora do JavaScript", async () => {
  await admin.goto("/usuarios");
  await signIn(admin, "admin@example.com", "senha errada");
  await expect(admin.getByRole("alert")).toHaveText("E-mail ou senha inválidos.");

  await signIn(admin, "admin@example.com", ADMIN_PASSWORD);
  // Volta para a tela pedida antes do login.
  await expect(admin.getByRole("heading", { name: "Usuários" })).toBeVisible();

  expect(await admin.evaluate(() => document.cookie)).toBe("");
  expect(
    await admin.evaluate(() => localStorage.length + sessionStorage.length),
  ).toBe(0);
  const [cookie] = await admin.context().cookies();
  expect(cookie).toMatchObject({ httpOnly: true, secure: true, sameSite: "Strict" });
});

test("administrador cria contas e cada pessoa troca a senha provisória", async () => {
  const first = await createUser("Carla Cliente", "carla@example.com", "Cliente");
  await firstAccess(customer, "carla@example.com", first);
  await expect(customer.getByRole("link", { name: "Usuários" })).toHaveCount(0);
  await customer.goto("/usuarios");
  await expect(customer.getByText("Página não encontrada")).toBeVisible();

  const second = await createUser("Téo Técnico", "teo@example.com", "Técnico");
  await firstAccess(technician, "teo@example.com", second);
});

test("cliente abre um chamado e HTML digitado aparece como texto", async () => {
  await customer.goto("/chamados");
  await customer.getByRole("link", { name: "Abrir chamado" }).click();
  await customer.getByLabel("Título").fill(PAYLOAD);
  await customer.getByLabel("Categoria").selectOption({ label: "Equipamento" });
  await customer.getByLabel("Descrição").fill(`Linha 1\n${PAYLOAD}`);
  await customer.getByRole("button", { name: "Abrir chamado" }).click();

  await expect(customer.getByRole("heading", { level: 1 })).toContainText(PAYLOAD);
  await expect(customer.locator(".message p")).toHaveText(`Linha 1\n${PAYLOAD}`);
  await expect(customer.locator("main img, main b")).toHaveCount(0);
  await expect(customer).toHaveTitle("Chamado #1 | Helpdesk");
  await expect(customer.getByText("Na fila")).toBeVisible();
  await expect(customer.getByRole("button", { name: "Fechar chamado" })).toHaveCount(0);
});

test("técnico assume, conversa com o cliente e fecha", async () => {
  await technician.goto("/chamados");
  await technician.getByRole("link", { name: "Na fila" }).click();
  await technician.getByRole("link", { name: PAYLOAD }).click();
  await expect(technician.getByLabel("Prioridade")).toHaveCount(0);
  await technician.getByRole("button", { name: "Assumir chamado" }).click();
  await technician.getByLabel("Prioridade").selectOption({ label: "Alta" });
  await technician.getByLabel("Sua resposta").fill("Qual é o modelo?");
  await technician.getByRole("button", { name: "Enviar resposta" }).click();
  await expect(technician.getByLabel("Sua resposta")).toHaveValue("");
  await technician.getByRole("button", { name: "Aguardar cliente" }).click();
  await expect(technician.getByText("Aguardando cliente")).toBeVisible();

  await customer.reload();
  await expect(customer.getByText("Qual é o modelo?")).toBeVisible();
  await expect(customer.getByText("Prioridade alta")).toBeVisible();
  await customer.getByLabel("Sua resposta").fill("É a do segundo andar.");
  await customer.getByRole("button", { name: "Enviar resposta" }).click();
  await expect(customer.getByText("Em atendimento")).toBeVisible();

  await technician.reload();
  await expect(technician.getByText("É a do segundo andar.")).toBeVisible();
  await technician.getByRole("button", { name: "Fechar chamado" }).click();
  await expect(technician.getByLabel("Sua resposta")).toHaveCount(0);
  await expect(technician.getByRole("button", { name: "Reabrir chamado" })).toBeVisible();

  await customer.reload();
  await expect(customer.getByText("Este chamado foi fechado.")).toBeVisible();
});

test("técnico desativado perde o acesso e outra pessoa assume", async () => {
  await technician.getByRole("button", { name: "Reabrir chamado" }).click();
  await expect(technician.getByText("Em atendimento")).toBeVisible();

  await admin.goto("/usuarios");
  await admin.getByRole("link", { name: "Téo Técnico" }).click();
  await admin.getByLabel("Conta ativa").uncheck();
  await admin.getByRole("button", { name: "Salvar alterações" }).click();
  await expect(admin.getByText("Alterações salvas.")).toBeVisible();

  await technician.getByRole("button", { name: "Fechar chamado" }).click();
  await expect(technician.getByText("Sua sessão terminou.")).toBeVisible();

  await admin.goto("/chamados/1");
  await expect(admin.getByLabel("Responsável")).toContainText(
    "Téo Técnico (indisponível)",
  );
  await admin.getByLabel("Responsável").selectOption({ label: "Alice Admin" });
  await expect(admin.getByRole("button", { name: "Assumir chamado" })).toHaveCount(0);
  await expect(admin.getByLabel("Responsável")).toHaveValue("1");
});

test("nova senha provisória encerra o acesso da pessoa", async () => {
  await admin.goto("/usuarios");
  await admin.getByRole("link", { name: "Carla Cliente" }).click();
  await admin.getByRole("button", { name: "Gerar senha provisória" }).click();
  await admin.getByRole("button", { name: "Substituir a senha" }).click();
  const provisional = await admin.locator(".secret code").innerText();

  await customer.reload();
  await signIn(customer, "carla@example.com", provisional);
  await expect(customer.getByRole("heading", { name: "Crie sua senha" })).toBeVisible();
});

test("cliente não abre chamado de outra pessoa", async ({ browser }) => {
  const password = await createUser("Otto Outro", "otto@example.com", "Cliente");
  const other = await newPerson(browser);
  await firstAccess(other, "otto@example.com", password);
  await other.goto("/chamados/1");
  await expect(other.getByText("Página não encontrada")).toBeVisible();
});

test("sair encerra a sessão", async () => {
  await admin.getByRole("button", { name: "Sair" }).click();
  await expect(admin.getByRole("heading", { name: "Entrar" })).toBeVisible();
  await admin.goto("/usuarios");
  await expect(admin.getByRole("heading", { name: "Entrar" })).toBeVisible();
});
