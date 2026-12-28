import type { NextConfig } from "next";

// Exportación estática: el tablero solo lee JSON de public/data (sin servidor ni base de datos).
const nextConfig: NextConfig = {
  output: "export",
  trailingSlash: true,
  images: { unoptimized: true },
};

export default nextConfig;
