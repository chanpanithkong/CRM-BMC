import path from "node:path";
import { defineConfig } from "vitest/config";

export default defineConfig({
  oxc: { jsx: { runtime: "automatic" } },
  resolve: { alias: { "@": path.resolve(import.meta.dirname, "src") } },
  test: { environment: "jsdom", include: ["tests/**/*.test.{ts,tsx}"], restoreMocks: true, testTimeout: 30_000, setupFiles: ["tests/setup.ts"],
    // NFR-20: at least 70% of the components with logic. Declarations (menus, choices, texts) have none.
    coverage: { include: ["src/components/**", "src/app/**/*.tsx", "src/lib/*.ts"], exclude: ["src/app/layout.tsx"], reporter: ["text", "json-summary"], thresholds: { lines: 70, statements: 70, functions: 70, branches: 70 } } },
});
