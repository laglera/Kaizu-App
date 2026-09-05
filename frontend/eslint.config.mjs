import { defineConfig, globalIgnores } from "eslint/config";
import nextVitals from "eslint-config-next/core-web-vitals";
import nextTs from "eslint-config-next/typescript";
// Desactiva las reglas de estilo que solaparían con Prettier: el formato lo decide
// Prettier, ESLint solo se ocupa de la corrección.
import prettier from "eslint-config-prettier";

const eslintConfig = defineConfig([
  ...nextVitals,
  ...nextTs,
  prettier,
  {
    rules: {
      // El guion bajo delante ya es la convención del repo para "este parámetro está
      // porque la firma lo exige, no porque se use": `_previo` en las Server Actions que
      // `useActionState` llama siempre con dos argumentos, `_peticion` en los Route
      // Handlers. Sin esta línea, cumplir la firma produce un aviso.
      "@typescript-eslint/no-unused-vars": ["warn", { argsIgnorePattern: "^_" }],
    },
  },
  globalIgnores([".next/**", "out/**", "build/**", "next-env.d.ts"]),
]);

export default eslintConfig;
