import path from "node:path";

import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  // El repo es un monorepo (frontend/ + backend/): se fija la raíz de Turbopack aquí
  // para que no la infiera de un lockfile de fuera del proyecto.
  turbopack: {
    root: path.join(__dirname),
  },
};

export default nextConfig;
