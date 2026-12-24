import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

export default defineConfig({
  plugins: [react()],
  build: {
    // Arquivos embutidos como data: seriam barrados pela política de segurança.
    assetsInlineLimit: 0,
  },
  server: {
    // As telas e a API ficam no mesmo endereço, como em produção. Assim o
    // cookie de sessão funciona e a API não precisa liberar CORS.
    proxy: { "/api": "http://127.0.0.1:8000" },
  },
});
