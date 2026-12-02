import { defineConfig } from "vitest/config";

export default defineConfig({
  define: {
    "import.meta.env.VITE_USE_MOCK": JSON.stringify("true"),
  },
  test: {
    clearMocks: true,
    environment: "jsdom",
    include: ["tests/**/*.test.jsx"],
    restoreMocks: true,
    setupFiles: ["./tests/setup.js"],
  },
});
