import type { NextConfig } from "next";
import { apiMock, apiOrigin } from "./src/config/env";

const nextConfig: NextConfig = {
  cacheComponents: true,
  env: { NEXT_PUBLIC_API_MOCK: apiMock() },
  partialPrefetching: true,
  turbopack: {
    rules: {
      "*.css": {
        loaders: ["@tailwindcss/turbopack"],
        as: "*.css",
      },
    },
  },
  // The browser only talks to this origin; Next proxies /api/* to the backend (ADR-10).
  async rewrites() {
    return [{ source: "/api/:path*", destination: `${apiOrigin()}/api/:path*` }];
  },
};

export default nextConfig;
