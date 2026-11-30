import type { NextConfig } from "next";

const basePath = process.env.NEXT_PUBLIC_BASE_PATH !== undefined
  ? process.env.NEXT_PUBLIC_BASE_PATH
  : "/us/coverage-compass";

const PUBLIC_URL = "https://www.policyengine.org/us/coverage-compass";
// Vercel forwards the visitor's original host, including for proxied requests.
const directVisit = [
  {
    type: "header" as const,
    key: "x-forwarded-host",
    value: "coverage-compass-policy-engine\\.vercel\\.app",
  },
];

const nextConfig: NextConfig = {
  ...(basePath ? { basePath } : {}),
  env: { NEXT_PUBLIC_BASE_PATH: basePath },
  async redirects() {
    return [
      // The host root is outside the base path.
      {
        source: "/",
        basePath: false,
        has: directVisit,
        destination: PUBLIC_URL,
        permanent: true,
      },
      // The bare base path goes straight to the URL without a trailing slash.
      {
        source: "/",
        has: directVisit,
        destination: PUBLIC_URL,
        permanent: true,
      },
      {
        source: "/:path*",
        has: directVisit,
        destination: `${PUBLIC_URL}/:path*`,
        permanent: true,
      },
    ];
  },
};

export default nextConfig;
