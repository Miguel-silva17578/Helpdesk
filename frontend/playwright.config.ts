import { defineConfig } from "@playwright/test";

const PORT = 8123;

export default defineConfig({
  testDir: "e2e",
  // Os testes dividem um banco e a ordem importa: cada um continua o anterior.
  workers: 1,
  use: {
    baseURL: `http://localhost:${PORT}`,
    locale: "pt-BR",
    timezoneId: "America/Sao_Paulo",
    trace: "retain-on-failure",
  },
  webServer: {
    command: `${process.env.PYTHON ?? "python"} e2e/server.py ${PORT}`,
    url: `http://localhost:${PORT}/health`,
    reuseExistingServer: false,
  },
});
