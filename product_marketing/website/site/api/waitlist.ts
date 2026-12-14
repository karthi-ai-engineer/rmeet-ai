// "Get Max" form → one email to Karthi (decided 14 Dec 2026: own small sender on Vercel + Resend).
// A Vercel Function: POST /api/waitlist with JSON { name, email, company, note, website }.
//   - Checks the fields again on the server (the browser checks are only for comfort).
//   - "website" is the hidden honeypot: if a bot filled it, answer OK and send nothing.
//   - A small per-visitor limit (a few sends per 10 minutes) against floods; kept in memory, so it is best-effort.
//   - Sends with Resend's HTTP API (no package). The visitor's address goes in Reply-To, so Karthi can just reply.
// Settings (Vercel → Project → Environment Variables; never in code or git):
//   RESEND_API_KEY   the Resend key (secret)
//   WAITLIST_TO      where sign-ups go
//   WAITLIST_FROM    optional sender; default Resend's test sender, which can only send to the Resend account's own email
//   WAITLIST_LIMIT   optional, sends per visitor per 10 minutes (default 5)

const EMAIL_RE = /^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/;
const MAX = { name: 120, email: 200, company: 160, note: 2000 };
const WINDOW_MS = 10 * 60 * 1000;
const seen = new Map<string, number[]>();   // visitor → recent send times (this warm instance only)

function json(status: number, body: Record<string, unknown>): Response {
  return new Response(JSON.stringify(body), { status, headers: { "content-type": "application/json", "cache-control": "no-store" } });
}

function clean(v: unknown, max: number): string {
  return typeof v === "string" ? v.replace(/[\u0000-\u0008\u000B\u000C\u000E-\u001F]/g, "").trim().slice(0, max) : "";
}

function tooMany(visitor: string, limit: number): boolean {
  const now = Date.now();
  const times = (seen.get(visitor) ?? []).filter((t) => now - t < WINDOW_MS);
  if (times.length >= limit) { seen.set(visitor, times); return true; }
  times.push(now);
  seen.set(visitor, times);
  if (seen.size > 5000) seen.clear();       // never grow without bound
  return false;
}

export async function POST(request: Request): Promise<Response> {
  let body: Record<string, unknown>;
  try {
    body = await request.json();
  } catch {
    return json(400, { error: "Please send the form again." });
  }

  if (clean(body.website, 200)) return json(200, { ok: true });   // honeypot filled: a bot

  const data = {
    name: clean(body.name, MAX.name),
    email: clean(body.email, MAX.email),
    company: clean(body.company, MAX.company),
    note: clean(body.note, MAX.note),
  };
  if (!data.name || !data.company || !EMAIL_RE.test(data.email)) {
    return json(400, { error: "Please fill in your name, work email and company." });
  }

  const visitor = (request.headers.get("x-forwarded-for") ?? "").split(",")[0].trim() || "unknown";
  const limit = Number(process.env.WAITLIST_LIMIT) || 5;
  if (tooMany(visitor, limit)) return json(429, { error: "Too many tries. Please wait a few minutes." });

  const key = process.env.RESEND_API_KEY;
  const to = process.env.WAITLIST_TO;
  if (!key || !to) return json(503, { error: "The form is not switched on yet. Please try again later." });

  const text = [
    `Name: ${data.name}`,
    `Work email: ${data.email}`,
    `Company: ${data.company}`,
    "",
    "Note:",
    data.note || "(none)",
    "",
    "Sent from the Get Max form on the Max website.",
  ].join("\n");

  try {
    const res = await fetch("https://api.resend.com/emails", {
      method: "POST",
      headers: { authorization: `Bearer ${key}`, "content-type": "application/json" },
      body: JSON.stringify({
        from: process.env.WAITLIST_FROM || "Max website <onboarding@resend.dev>",
        to: [to],
        reply_to: data.email,
        subject: `Get Max: ${data.name}, ${data.company}`,
        text,
      }),
    });
    if (!res.ok) {
      console.error("waitlist: Resend answered", res.status, (await res.text()).slice(0, 300));
      return json(502, { error: "We couldn't send your details. Please try again." });
    }
  } catch (e) {
    console.error("waitlist: Resend not reachable", e);
    return json(502, { error: "We couldn't send your details. Please try again." });
  }
  return json(200, { ok: true });
}

export function GET(): Response {
  return json(405, { error: "Use the form on the website." });
}
