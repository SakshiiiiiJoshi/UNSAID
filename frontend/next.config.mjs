import { PHASE_DEVELOPMENT_SERVER } from "next/constants.js";

const BACKEND_INTERNAL_URL = (
  process.env.BACKEND_INTERNAL_URL || "http://127.0.0.1:8000"
).replace(/\/+$/, "");

/** @type {(phase: string) => import('next').NextConfig} */
export default function nextConfig(phase) {
  return {
    reactStrictMode: true,
    // Keep trailing slashes intact on proxied FastAPI endpoints (/api/v1/chat/, /api/v1/memory/)
    // so Next.js does not emit 308 -> FastAPI 307 cross-origin redirects that strip Authorization.
    skipTrailingSlashRedirect: true,
    // Keep dev server compilation isolated from `next build` output so
    // running `pnpm build` never corrupts a live `pnpm dev` session.
    distDir: phase === PHASE_DEVELOPMENT_SERVER ? ".next-dev" : ".next",
    async rewrites() {
      return [
        {
          source: "/api/v1/:path*",
          destination: `${BACKEND_INTERNAL_URL}/api/v1/:path*`,
        },
        {
          source: "/health",
          destination: `${BACKEND_INTERNAL_URL}/health`,
        },
      ];
    },
  };
}
