import type { Config, Context } from "@netlify/functions";
import { handleApiRequest } from "../../src/lib/netlifyRouter";

export default async (req: Request, _context: Context) => {
  const url = new URL(req.url);
  const rawPath = url.pathname.replace(/^\/api\/v1\/?/, "");
  const segments = rawPath ? rawPath.split("/").filter(Boolean) : [];
  const body =
    req.method === "POST" || req.method === "PUT"
      ? ((await req.json().catch(() => ({}))) as Record<string, unknown>)
      : {};

  const result = await handleApiRequest(req.method, segments, url.searchParams, body);
  return Response.json(result.body, { status: result.status });
};

export const config: Config = {
  path: "/api/v1/*",
};
