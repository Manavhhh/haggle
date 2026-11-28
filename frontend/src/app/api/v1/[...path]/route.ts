import { NextRequest, NextResponse } from "next/server";
import { handleApiRequest } from "@/lib/netlifyRouter";

export const dynamic = "force-dynamic";

async function dispatch(req: NextRequest, ctx: { params: Promise<{ path: string[] }> }) {
  const { path } = await ctx.params;
  const body =
    req.method === "POST" || req.method === "PUT"
      ? ((await req.json().catch(() => ({}))) as Record<string, unknown>)
      : {};
  const result = await handleApiRequest(req.method, path, req.nextUrl.searchParams, body);
  return NextResponse.json(result.body, { status: result.status });
}

export const GET = dispatch;
export const POST = dispatch;
export const PUT = dispatch;
export const DELETE = dispatch;
