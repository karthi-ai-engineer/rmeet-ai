# Max website

**Live:** https://rmeet-ai.vercel.app

Two pages (Home and "What Max can do"), a "Watch Max" page with the 31 feature clips, and a Get Max form.
Wording rule: "built and tested" (no real-company install yet), never "ready today". The sample company and people on
the site are invented.

Home order: hero → day agenda → meetings → chat → how it works → 7 tracks → you stay in control → meet Max →
numbers → FAQ → Get Max → footer.

## Run it
```
cd product_marketing/website/site
npm install            # once
npm run dev            # http://localhost:4321 (live reload)
npm run build          # static files in dist/, run anywhere
```

## Hosting
- Vercel project, deployed from `site/` with the Vercel CLI (`vercel deploy --prod`). `.vercelignore` keeps WebM,
  `node_modules` and `.env*` out of the upload.
- **Get Max form:** the browser posts to a small Vercel function (`site/api/waitlist.ts`), which sends one email with
  Resend. It needs these settings in Vercel (Project → Environment Variables, never in git): `RESEND_API_KEY`,
  `WAITLIST_TO`, and optionally `WAITLIST_FROM` and `WAITLIST_LIMIT`. Spam guard: a hidden honeypot field and a small
  per-visitor limit.
- **Analytics:** Vercel Web Analytics (cookieless page counts, no banner), only on the built site.

## Files
| File | What |
|---|---|
| `PRODUCT.md` | Product truth for the website (who, what, honesty rules, evidence) |
| `site/` | The website code: Astro + React islands + Motion. `src/pages/` pages, `src/components/` animated parts, `src/styles/` tokens + CSS, `src/data/` clip list and notes |
| `site/src/components/MaxCharacter.tsx` | Copy of Max's character from `teams_sim/web/src/avatar/` (keep in step when the character changes) |
| `site/public/videos/` | The Watch Max clips (MP4 + posters), copied in by `npm run sync-videos` from the rendered clips in `../feature-videos/out/` |
| `research/` | Research and decisions behind the site and the videos (numbered in the order they were written) |
| `pictures/website-1-sitemap.*` | Content map v2 (meetings first) |
| `pictures/website-2-hero-*.png` | Hero screenshots: desktop (answer moment, asked moment), phone, reduced motion |
| `pictures/website-3-meetings-*.png` | Meetings band: title, the 5 scroll steps (desktop), phone |
| `pictures/website-6-mobile-map.*` | Phone layout map |
| `phone-lab/` | Dev page: the site at :4321 shown at real phone sizes side by side (serve with `python -m http.server 4500 --directory phone-lab` → http://localhost:4500) |

## Decisions
- Two pages (Home + What Max can do); **Max in meetings first, then Max in the Teams chat**.
- Own design from free MIT blocks; stack Astro + React + Motion; the site talks **about** Max.
- Look = **Team Summit identity** (badge, lanyard, colour tracks, agenda) with the clarity of a standard SaaS page.
  Fonts: Bricolage Grotesque (display) + Hanken Grotesk (body), OFL.
