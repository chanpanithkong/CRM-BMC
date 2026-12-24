import { NextRequest, NextResponse } from "next/server";

// Same-origin bridge to the API for `next dev` and `next start`. In the Docker stack nginx routes /api itself.
const BACKEND = process.env.BACKEND_INTERNAL_URL || "http://127.0.0.1:8000";
const TO_BACKEND = ["authorization", "content-type", "cookie", "x-request-id", "idempotency-key", "if-match", "origin", "user-agent", "x-csrf-token", "x-crm-timestamp", "x-crm-signature"];
const TO_BROWSER = ["content-type", "content-disposition", "cache-control", "x-request-id", "retry-after", "idempotency-replayed"];

async function proxy(req: NextRequest, context: { params: Promise<{ path: string[] }> }) {
  const { path } = await context.params;
  const headers = new Headers();
  for (const h of TO_BACKEND) {
    const v = req.headers.get(h);
    if (v) headers.set(h, v);
  }
  try {
    const upstream = await fetch(`${BACKEND}/api/v1/${path.map(encodeURIComponent).join("/")}${req.nextUrl.search}`, {
      method: req.method,
      headers,
      body: req.method === "GET" ? undefined : await req.arrayBuffer(),
      cache: "no-store",
    });
    const out = new Headers();
    for (const h of TO_BROWSER) {
      const v = upstream.headers.get(h);
      if (v) out.set(h, v);
    }
    for (const c of upstream.headers.getSetCookie()) out.append("set-cookie", c);
    return new NextResponse(await upstream.arrayBuffer(), { status: upstream.status, headers: out });
  } catch (err) {
    console.error("API proxy failed", err);
    return NextResponse.json(
      { success: false, error: { code: "ERR_PROXY_UNREACHABLE", message: "The server is not reachable. Try again in a moment." } },
      { status: 502 }
    );
  }
}

export { proxy as GET, proxy as POST, proxy as PATCH };
