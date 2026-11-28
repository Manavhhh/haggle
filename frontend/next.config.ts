import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  reactStrictMode: true,
  ...(process.env.NETLIFY_STATIC === "true" ? { output: "export" } : {}),
};

export default nextConfig;
