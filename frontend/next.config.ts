import type { NextConfig } from "next";
import createNextIntlPlugin from "next-intl/plugin";

const nextConfig: NextConfig = {
  reactStrictMode: true,
  output: process.env.NEXT_STANDALONE === "true" ? "standalone" : undefined,
  rewrites: async () =>
    ["/api/:path*", "/ws"].map((source) => ({
      source,
      destination: (process.env.BACKEND_INTERNAL_URL ?? "http://localhost:8000") + source,
    })),
};

export default createNextIntlPlugin("./src/i18n/request.ts")(nextConfig);
