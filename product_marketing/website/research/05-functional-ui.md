# Research 5: the website's working parts (loading, buttons, menus, video, form)

**8 Dec 2026.** One outside researcher (sources linked) + our own site checked. Status: **plan for Karthi, not agreed.**

## Main finding
Modern browsers now do most of this with plain HTML (`<details>`, `<dialog>`, view transitions). Where React is
needed we use **Radix Primitives** (MIT, smallest: 36 KB gzip for accordion + tabs + tooltip + dialog; runner-up
Base UI). Magic UI, motion-primitives, Animate UI, Tailark need Tailwind: we use them as **look references** and
rewrite in our own CSS.

## The parts
| # | Part | Plan | Where it is used |
|---|---|---|---|
| 1 | Page loading | **No splash screen** (it only delays the first view; web.dev LCP). Soft page-to-page fade with native view transitions (CSS only, ≤200 ms, off with reduced motion). Videos show a poster picture until they play | Every page |
| 2 | Buttons | Our own (already built: orange, outline, dark). Add: press effect, a "Sending…" state with a small spinner inside, one shine sweep on hover for the main button only. No magnetic or ripple effects | Everywhere |
| 3 | Top bar | Hides when scrolling down, comes back when scrolling up; shows which section you are in. Phone: menu slides in from the side (Radix Dialog), Esc closes | Every page |
| 4 | FAQ | Native `<details>`: one open at a time, no JS, smooth open where supported | Home FAQ |
| 5 | Tabs | Radix Tabs, arrow keys work, no auto-rotate | Capabilities page demos |
| 6 | Source chips | Radix Popover: tap or click shows the source (works on phones, unlike tooltips) | Answer cards |
| 7 | Video clips | Muted loop, loads only when near the screen, poster first, **pause button** (needed when >5 s), off-screen clips pause. Reduced motion: poster + play button. "Watch bigger" opens a Radix Dialog with full controls | Capabilities page, home sections |
| 8 | "Get Max" form | Native form, checks on leaving a field, clear error text, inline "Thanks" card. Spam guard: hidden honeypot + Cloudflare Turnstile. Sonner toasts only for small side messages | Get Max / contact |
| 9 | Small extras | Skip link, 404 page, back-to-top link after 2 screens. Skip the scroll progress bar (lean) | Every page |
| 10 | Analytics | Cookieless (Umami self-hosted, or Plausible) so **no cookie banner** | Every page |

## Open decisions
- Where the form sends to: **own endpoint** (Cloudflare Worker or a Max server route; data stays with us,
  recommended) vs Formspree (50/month free) vs Web3Forms (limit unconfirmed). Linked to hosting (decided later).
- What "Get Max" means today: a waitlist / contact form (no pricing, no sign-up exists).
- Analytics: Umami self-hosted vs Plausible Cloud vs none for now.

## Sources
Radix vs Ark / React Aria / Base UI: own esbuild bundle test, 8 Dec 2026. Astro view transitions:
https://docs.astro.build/en/guides/view-transitions/ · LCP: https://web.dev/articles/lcp · Hide header:
https://motion.dev/tutorials/react-scroll-hide-header · Exclusive `<details>`:
https://developer.chrome.com/docs/css-ui/exclusive-accordion · Lazy video:
https://web.dev/articles/lazy-loading-video · Pause rule: https://www.w3.org/WAI/WCAG22/Understanding/pause-stop-hide ·
Formspree plans: https://formspree.io/plans · Plausible: https://plausible.io/privacy-focused-web-analytics ·
Umami: https://docs.umami.is/docs/about
