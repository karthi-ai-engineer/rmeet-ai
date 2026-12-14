// C11 · Share it in another channel, after your yes · library · You stay in control (scripts v4, 10-video-scripts.md).
// Max can post for you in another channel: you see where, and exactly what, first; nothing goes until you say yes.
//
// Truth (12-truth-sheet 1.4, §4 row C11), checked in the code (read only):
// - max/agent/service.py _post_message(): a post in another place pauses the run for an approval card; who approves
//   comes from Setup ([approvals] post_elsewhere, limits.toml): the asker by default (here Rachitaa; she also owns the
//   Sales team in the world, so "lead" or "either" would give the same person). Only she sees the buttons.
// - max/teams/cards.py approval(): "⚠️ Post this in {Sales > General}?" · small "{Rachitaa} asked me to post this." ·
//   the post in a grey box (Container "emphasis") · "Only {Rachitaa} can approve · open {until Thu 10 Dec, 10:14}"
//   (until_text(): now + expire_after_h = 24 h) · Approve and post · Edit · Deny.
//   (Edit turns the text into a field "The post" with Approve and post · Cancel; Deny: "Not posted in …" / "Denied by
//   …, …. Nothing was sent." Neither is pressed here.)
// - _decide(): at Approve everything is checked again (she is still in Sales > General, the text only holds what
//   everyone there may see), then the post goes out once; the same card turns into approved(), three lines:
//   "✅ Posted in Sales > General" / the text (subtle, 3 lines at most) / "Approved by Rachitaa, 10:15".
// - The post: answer_activity(text + _footer(), feedback=False): the text, then "_Posted by Max for Rachitaa._" (added
//   by code, an edit can't remove it), Teams' "AI generated" label, no 👍 / 👎. A new post in the channel.
// World: Sales (members Rachitaa, Omar Haddad; owner Rachitaa), channel General; Omar's post s702 "Reminder: pipeline
// review this afternoon, bring your numbers." (today, 09:10). Story day Wed 9 Dec.
//
// Changes from the script:
// - Caption 3 "Nothing is posted until you say yes." comes with her click (its key word "yes" on Approve), not over the
//   new post in Sales > General (there it would say "nothing is posted" over a post). Over the post a new caption
//   says what the viewer then sees: "The post says who asked for it." (the code's footer line, marked).
// - The post's words (AI words) are the script's: "Here is the Northwind order sheet: Northwind order.xlsx", the file
//   name drawn as the post's link. The world's file is "Northwind order NW-26-0418.xlsx" (simple sample name).
// - No lift.settle: the scene goes on from the lifted card (as C7); the card has already turned into "✅ Posted …".
// - Max's one-line reply in the 1:1 after the post (AI words) is left out: the post is confirmed once (the card),
//   then shown (the channel). A corner chip sets today ("Wed 9 Dec, 10:14"), so "open until Thu 10 Dec, 10:14"
//   reads as tomorrow; its minute rolls to 10:15 on Approve (the card's "Approved by Rachitaa, 10:15").
// - The Max logo is held on the frame (as C6), top left, on the ink above the window in the wide shots (her chat, the
//   channel); it steps away with the corner chip while the card floats (zoomed in, the rail's icons sit under it).
//
// Voice-over (research 19; tools/make_voice.py, C11.audio.json; real starts in LINES, beats below re-timed to the voice
// on 10 Dec: markers 5400 / 6150, Approve 10200, everything after +300 ms, footer marker 14300, end 16600). First
// person, one per beat (captions are their short form; "I" in the voice, "Max" in the captions). The end card is
// silent (Karthi, 10 Dec 2026).
//   T.SAY1  "I can post for you in another channel."          (her request and the card, already there)
//   T.SAY2  "First, you see where, and exactly what."         ("where" ≈ the marker on Sales > General, T.HL_WHERE;
//                                                             "exactly what" ≈ the marker on the post, T.HL_WHAT)
//   T.SAY3  "Nothing is posted until you say yes."            ("yes" ≈ the click on Approve and post, T.PRESS)
//   T.SAY4  "And the post says who asked for it."             (the post in Sales > General; "who asked" ≈ T.HL_FOOT)
// Quiet: the request and the card (≈2.7-4.4 s, reading), the "Posted" card (≈10.4-12.1 s), the calm push on the post.
//
// Beats (ms): 0 her request and Max's approval card, already there (a slow settle in) · 3300 lift.up (the chat blurs)
// · 3400 camera on the title and the box · 4750 marker on "Sales > General" · 5500 marker on the post · 7100 camera on
// the whole card · 8300 cursor to Approve and post · 9900 pressed · 10050 the card turns into "✅ Posted in Sales >
// General" (three lines) · 12100 fade-through to Sales › General · 12200 camera out to the whole channel · 13650 marker on
// "Posted by Max for Rachitaa." · 14000 slow push in (the calm payoff) · 16300 end card.
import { useMemo, type CSSProperties, type ReactNode } from "react";
import { Camera, camAt, camSpeed, type Box, type Cam, type Shot } from "../studio/camera";
import { Captions, type Cue } from "../studio/caption";
import { setMotion, type ClipDef } from "../studio/clip";
import { VoiceNote } from "../studio/subtitle";
import { cuesOf, type Line, type VoiceSet } from "../studio/voice";
import VOICE from "./C11.audio.json";
import { Cursor, cursorAt } from "../studio/cursor";
import { EndCard, sceneOut } from "../studio/endcard";
import { FORMATS, Logo, type FormatId } from "../studio/frame";
import { EASE, KIT, at, clamp, enter, mix, sp } from "../studio/kit";
import { useMeasure } from "../studio/measure";
import { AppWindow, Bubble, DayLine, Msg, Roll, defocus, feedBox } from "../studio/ui";
import { OwnMsg } from "../studio/ui/dm";
import { C11Ask, C11Done, C11Post, type ShareAsk } from "../studio/ui/c11-share";
import "./C11.css";

// ---------------------------------------------------------------- timeline (ms)
const T = {
  SAY1: 300,                                    // line 1 / caption 1 (request + card on screen; the settle-in is done by ~2.5 s)
  LIFT: 3300, CAM_B: 3400,                      // lift.up; camera to the title and the box (settles ≈ 4200)
  SOFT: 4250,                                   // foot and buttons go soft once the camera has arrived
  SAY2: 4400, HL_WHERE: 5400, HL_WHAT: 6150,    // line 2 / caption 2; markers on "where" and "exactly what"
  CAM_C: 7100,                                  // camera to the whole card (settles ≈ 7850)
  SAY3: 8000,                                   // line 3 / caption 3
  CUR_IN: 8550, CUR_GO: 8600, PRESS: 10200,      // the cursor rests on Approve and post ~0.8 s, then clicks ("yes")
  APPROVED: 10350,                              // the card turns into "✅ Posted in Sales > General"
  FADE: 12400, CAM_D: 12500,                    // fade-through to Sales › General; camera on the post (settles ≈ 13100)
  SAY4: 13600, HL_FOOT: 14300, PUSH: 14600,     // line 4 / caption 4; marker on the footer; slow push in
  END: 16600,
};
const DURATION = T.END + KIT.endCard.holdMs;   // the end card is silent (Karthi, 10 Dec 2026)

// ---------------------------------------------------------------- voice-over (C11.audio.json); captions start with their line
const V = VOICE as VoiceSet;
const LINES: Line[] = [
  { id: "say1", at: T.SAY1 },   // "I can post for you in another channel."
  { id: "say2", at: T.SAY2 },   // "First, you see where, and exactly what."  (markers on "where", "exactly what")
  { id: "say3", at: T.SAY3 },   // "Nothing is posted until you say yes."  ("yes" ≈ the click on Approve and post)
  { id: "say4", at: T.SAY4 },   // "And the post says who asked for it."  ("who asked" ≈ the marker on the footer)
];

// ---------------------------------------------------------------- words (code texts, truth sheet 1.4)
const REQUEST = "Find the Northwind order sheet and post it in Sales General";
const POST: ReactNode = <>Here is the Northwind order sheet: <span className="c11-link">Northwind order.xlsx</span></>;
const ASK: ShareAsk = { place: "Sales > General", asker: "Rachitaa", expires: "until Thu 10 Dec, 10:14", post: POST };
const APPROVED = { by: "Rachitaa", at: "10:15" };
const OMAR = "Reminder: pipeline review this afternoon, bring your numbers.";
const DAY = "Wed 9 Dec, 10:1";   // the minute's last digit rolls on Approve

// captions: the short form of each suggested line (the voice says "I", the caption says "Max")
const CUES: Cue[] = [
  { text: "Max can post for you in another channel.", from: 150, to: T.SAY2 },
  { text: "You see where, and exactly what.", from: T.SAY2, to: T.SAY3 },
  { text: "Nothing is posted until you say yes.", from: T.SAY3, to: T.FADE },
  { text: "The post says who asked for it.", from: T.SAY4, to: T.END },
];

// ---------------------------------------------------------------- layout (units)
// One window for both places (her chat with Max, then Sales › General): narrower than look D's default, so the opening
// shot is close enough to read; its height fits the chat (computed from the measured blocks).
const W0 = { x: 200, y: 60, w: 560, h: 0, rail: 58, top: 48, composer: 56, pad: 22 };
const PADX = 22;                 // feed side padding
const COL = W0.w - W0.rail - PADX * 2;
const BODY_X = 40;               // message body x inside a block (avatar 30 + gap 10)
const CW = COL - BODY_X;         // Max's card
const NAME_H = 20;               // name line 16 + margin 4
const GAP = 12;
const TOP_PAD = 14;              // her chat: space above her request
const BOT_PAD = 16;              // her chat: space under the card
const LIFT_S = 1.08;             // the lifted card's size
const LIFT_DY = KIT.lift.dy;
const CAP_TOP = 456;             // stage y the opening shot keeps the card above (the caption pill starts at 468)
const POST_BOTTOM = 444;         // stage y the channel shot keeps the new post above (before its slow push)
const WIN_TOP = 52;           // stage y of the window's top edge in the opening shot (logo, chip, label above it)
const RAIL_OFF = "rgb(73 76 84)";   // a rail icon, off (white 16 % over the dark track's rail)

const relBox = (b: Box, r: Box): Box => ({ x: b.x - r.x, y: b.y - r.y, w: b.w, h: b.h });

function C11Scene({ t, format }: { t: number; format: FormatId }) {
  const F = FORMATS[format];
  const stage = { uw: F.uw, uh: F.uh };
  const m = useMeasure();

  // ------------------------------------------------ measured sizes (once, after fonts load)
  const reqH = m.get("req", { x: 0, y: 0, w: COL, h: 59 }).h;
  const askB = m.get("ask", { x: 0, y: 0, w: CW, h: 196 });
  const askH = askB.h;
  const doneH = m.get("done", { x: 0, y: 0, w: CW, h: 92 }).h;
  const box = relBox(m.get("box", { x: 15, y: 60, w: 388, h: 52 }), askB);
  const ok = relBox(m.get("ok", { x: 15, y: 160, w: 120, h: 26 }), askB);
  const omarH = m.get("omar", { x: 0, y: 0, w: COL, h: 58 }).h;
  const postB = m.get("post", { x: 0, y: 0, w: COL, h: 128 });

  // ------------------------------------------------ fixed geometry (not from t)
  const g = useMemo(() => {
    const W = { ...W0, h: W0.top + TOP_PAD + reqH + GAP + NAME_H + askH + BOT_PAD + W0.composer };
    const FEED = feedBox(W);
    const MAIN: Box = { x: W.x + W.rail, y: W.y, w: W.w - W.rail, h: W.h };
    // her chat, top-anchored: her request, then Max's message (the card is drawn above the app: it lifts out of it)
    const reqTop = TOP_PAD, msgTop = reqTop + reqH + GAP;
    const card0 = { x: FEED.x + PADX + BODY_X, y: FEED.y + msgTop + NAME_H };   // the card's top-left before the lift
    const cx0 = card0.x + CW / 2, cy0 = card0.y + askH / 2;
    const cyL = cy0 + LIFT_DY;                                                   // its centre once lifted
    /** a card-local point of the lifted ask card, in the world (scaled about the card's centre) */
    const L = (x: number, y: number) => ({ x: cx0 + (x - CW / 2) * LIFT_S, y: cyL + (y - askH / 2) * LIFT_S });

    // A: the window's top bar, her request and the card, readable; the window's top edge at WIN_TOP (the logo, the
    // corner chip and the voice label sit on the ink above it) and the card above the caption. A slow settle in from A0.
    const zA = clamp(1, 1.2, (CAP_TOP - WIN_TOP) / (card0.y + askH - W.y));
    const camA: Cam = { z: zA, cx: W.x + W.w / 2, cy: W.y + (stage.uh / 2 - WIN_TOP) / zA };
    const camA0: Cam = { ...camA, z: zA * 0.965 };
    // B: the title, the "why" line and the box (where, and exactly what), centred on the card. (The logo and the chip
    // are away while the card floats: over the zoomed window they would sit on the rail's icons.)
    const zB = 1.5;
    const bMid = L(CW / 2, (box.y + box.h) / 2);
    const camB: Cam = { z: zB, cx: cx0, cy: bMid.y - (0.42 - 0.5) * stage.uh / zB };
    // C: the whole lifted card, its buttons and foot (the Posted card later sits in the same place)
    const zC = 1.36;
    const camC: Cam = { z: zC, cx: cx0, cy: cyL - (0.45 - 0.5) * stage.uh / zC };

    // Sales › General, bottom-anchored (a channel sits at its newest post): the day line, Omar's post, Max's post
    const BOTTOM = FEED.h - 12;
    const postTop = BOTTOM - postB.h, omarTop = postTop - GAP - omarH, dayTop = omarTop - 8 - 30;
    // D: the whole channel as in A (its title "Sales › General" in view, the logo and chip on the ink above it), the
    // new post above the caption
    const zD = clamp(1, 1.2, (POST_BOTTOM - WIN_TOP) / (FEED.y + BOTTOM - W.y));
    // (a little right of centre: the composer's "Start a post" then sits under the caption pill, not beside it)
    const camD: Cam = { z: zD, cx: W.x + W.w / 2 - 34, cy: W.y + (stage.uh / 2 - WIN_TOP) / zD };
    // E: the payoff, a slow push in about the window's top edge (it stays put: the logo stays on the ink)
    const fa = { x: camD.cx, y: W.y };
    const zE = zD * 1.035;
    const camE: Cam = { z: zE, cx: fa.x - (fa.x - camD.cx) * zD / zE, cy: fa.y - (fa.y - camD.cy) * zD / zE };

    const okW = L(ok.x + ok.w * 0.5, ok.y + ok.h * 0.62);
    return { W, FEED, MAIN, reqTop, msgTop, card0, cy0, camA, camA0, camB, camC, camD, camE, postTop, omarTop, dayTop, okW };
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [m.ready, format]);

  // ------------------------------------------------ the camera
  const shots: Shot[] = [
    { at: 0, cam: g.camA, s: { vd: 1.6, bounce: 0 } },        // slow: reads as a held shot settling in
    { at: T.CAM_B, cam: g.camB },
    { at: T.CAM_C, cam: g.camC },
    { at: T.CAM_D, cam: g.camD, s: { vd: 0.75, bounce: 0 } },
    { at: T.PUSH, cam: g.camE, s: { vd: 2.6, bounce: 0 } },   // slow: a held shot that breathes in
  ];
  const cam: Cam = camAt(t, g.camA0, shots);
  setMotion((tt) => camSpeed(tt, g.camA0, shots, stage));

  // ------------------------------------------------ the card: lift, approve, leave
  const up = sp(t, T.LIFT, KIT.lift.up);
  const shadowA = at(t, T.LIFT, KIT.lift.shadowMs);
  const bgIn = at(t, T.LIFT + KIT.lift.bgDelayMs, KIT.lift.bgMs);
  const dimA = bgIn * (1 - at(t, T.FADE, KIT.fadeThrough.outMs, EASE.std));
  const blurA = bgIn * (1 - at(t, T.FADE, KIT.fadeThrough.outMs, EASE.std));   // sharp again before the channel comes in
  const rx = KIT.lift.tiltRest * up + (KIT.lift.tiltFrom - KIT.lift.tiltRest) * Math.sin(Math.PI * clamp(0, 1, up));
  const flat = 1 - shadowA;      // the card's own soft shadow while it sits in the chat
  const s = mix(1, LIFT_S, up);
  const mo = at(t, T.APPROVED, KIT.morph.ms, EASE.decel);
  const h = mix(askH, doneH, mo);                              // screen.morph about the card's middle (it floats)
  const cyc = g.cy0 + LIFT_DY * up;
  const cardA = 1 - at(t, T.FADE, KIT.fadeThrough.outMs, EASE.std);
  const askA = 1 - at(t, T.APPROVED, 150, EASE.std);
  const doneGroups = [0, 1, 2].map((i) => enter(t, T.APPROVED + 140 + i * KIT.cardIn.staggerMs));
  // where, and exactly what: two marker sweeps; the foot and the buttons soft while the camera is on the top
  const hlWhere = at(t, T.HL_WHERE, 600, EASE.inOut);
  const hlWhat = at(t, T.HL_WHAT, 800, EASE.inOut);
  const hlFade = 1 - at(t, T.CAM_C - 300, KIT.highlight.outMs, EASE.std);
  const lowSoft = at(t, T.SOFT, KIT.focus.ms, EASE.std) * (1 - at(t, T.CAM_C - 450, 300, EASE.std));

  // ------------------------------------------------ the cursor
  const okW = g.okW;
  const cur = cursorAt(t, { x: okW.x + 150, y: okW.y + 74 }, [
    { at: T.CUR_GO, dur: 800, to: okW },
    { at: T.PRESS + 350, dur: 600, to: { x: okW.x + 44, y: okW.y + 40 } },
  ]);
  const curA = at(t, T.CUR_IN, KIT.cursor.fadeMs) * (1 - at(t, T.PRESS + 400, 250, EASE.std));

  // ------------------------------------------------ Sales › General
  const cover = at(t, T.FADE, KIT.fadeThrough.outMs, EASE.std);
  const chIn = at(t, T.FADE + KIT.fadeThrough.outMs, KIT.fadeThrough.inMs, EASE.out);
  const railP = at(t, T.FADE, 300, EASE.std);
  const hlFoot = at(t, T.HL_FOOT, 700, EASE.inOut);

  // ------------------------------------------------ the logo and the corner chip (today; 10:15 by the time it is back)
  // on the wide shots only: while the card floats, the zoomed window's rail icons would sit right under them
  const away = at(t, T.LIFT, 300, EASE.std) * (1 - at(t, T.CAM_D + 700, 350, EASE.out));   // back once the camera is out
  const logoA = 1 - away;
  const chip = at(t, 150, 300, EASE.decel) * (1 - away);

  const W = g.W;
  const feedStyle = (y: number, extra?: CSSProperties): CSSProperties => ({
    position: "absolute", left: PADX, top: 0, width: COL, ...extra, transform: `translateY(${y}px)`,
  });
  // one unit larger than the rail icon under it, so none of its colour shows at the rounded edges
  const railIcon = (k: number): CSSProperties => ({ left: W.x + 16, top: W.y + 19 + 38 * k, width: 26, height: 26, borderRadius: 9 });

  return (
    <>
      <div className="st-abs" style={{ width: stage.uw, height: stage.uh, ...sceneOut(t, T.END) }}>
        <Camera cam={cam} stage={stage}>
          {/* app layer: blurred and pushed back while the card is lifted */}
          <div className="st-abs" style={{
            width: stage.uw, height: stage.uh,
            filter: blurA > 0.001 ? `blur(${(KIT.lift.bgBlurPx * blurA) / cam.z}px)` : undefined,
            transform: blurA > 0.001 ? `scale(${1 - (1 - KIT.lift.bgScale) * blurA})` : undefined,
            transformOrigin: `${W.x + W.w / 2}px ${g.cy0}px`,
          }}>
            <AppWindow title="Max" tabs={["Chat", "Files"]} win={W} z={cam.z}
              composer={<div className="st-compose-box"><span className="st-ph">Type a message</span></div>}>
              <div style={feedStyle(g.reqTop)}><OwnMsg time="10:14">{REQUEST}</OwnMsg></div>
              {/* Max's message row: avatar and name; the card itself is drawn above (it lifts out of the chat) */}
              <div style={feedStyle(g.msgTop)}><Msg who="M" name="Max · 10:14"><div style={{ height: 4 }} /></Msg></div>
            </AppWindow>

            {/* fade-through to Sales › General: her chat turns white, the channel comes in (from 0.92), clipped to it */}
            {cover > 0 && (
              <>
                <div className="c11-cover" style={{ left: g.MAIN.x, top: g.MAIN.y, width: g.MAIN.w, height: g.MAIN.h, opacity: cover }} />
                {chIn > 0 && (
                  <div className="c11-clip" style={{ left: g.MAIN.x, top: g.MAIN.y, width: g.MAIN.w, height: g.MAIN.h }}>
                    <div style={{ position: "absolute", inset: 0, opacity: chIn, transformOrigin: "50% 50%",
                      transform: `scale(${mix(KIT.fadeThrough.scaleFrom, 1, chIn)})` }}>
                      <AppWindow team="Sales" title="General" win={{ ...W, x: -W.rail, y: 0 }} z={cam.z}>
                        <div style={feedStyle(g.dayTop)}><DayLine>Today</DayLine></div>
                        <div style={feedStyle(g.omarTop)}><Msg who="O" name="Omar Haddad · 09:10"><Bubble>{OMAR}</Bubble></Msg></div>
                        <div style={feedStyle(g.postTop)}>
                          <Msg who="M" name="Max · 10:15"><C11Post post={POST} asker="Rachitaa" hlFoot={hlFoot} /></Msg>
                        </div>
                      </AppWindow>
                    </div>
                  </div>
                )}
                {/* the rail: Chat goes off, Teams comes on */}
                <span className="c11-rail" style={{ ...railIcon(1), background: railP < 1 ? "var(--orange)" : RAIL_OFF }}>
                  <span className="c11-rail" style={{ left: 0, top: 0, width: 26, height: 26, borderRadius: 9, background: RAIL_OFF, opacity: railP }} />
                </span>
                <span className="c11-rail" style={{ ...railIcon(2), background: railP < 1 ? RAIL_OFF : "var(--orange)" }}>
                  <span className="c11-rail" style={{ left: 0, top: 0, width: 26, height: 26, borderRadius: 9, background: "var(--orange)", opacity: railP }} />
                </span>
              </>
            )}
          </div>

          {/* dim behind the lifted card */}
          {dimA > 0.001 && <div className="st-abs" style={{ left: -2000, top: -2000, width: 5000, height: 5000, background: "var(--ink)", opacity: KIT.lift.bgDim * dimA }} />}

          {/* Max's card: lifts out of the chat, turns into "Posted" after her click, leaves with her chat */}
          {cardA > 0 && (
            <div className="st-abs" style={{
              width: CW, height: h, zIndex: 5, transformOrigin: "50% 50%", opacity: cardA,
              transform: `translate(${g.card0.x}px, ${cyc - h / 2}px) scale(${s})`,
            }}>
              <div style={{ position: "absolute", inset: 0, transformOrigin: "50% 100%",
                transform: rx > 0.001 ? `perspective(${KIT.lift.perspective}px) rotateX(${rx}deg)` : undefined }}>
                {shadowA > 0 && <div className="st-lift-shadow" style={{ opacity: shadowA }} />}
                <div className="st-morph" style={{ width: CW, height: h, borderRadius: 16, overflow: "hidden",
                  boxShadow: `0 1px 2px rgb(20 22 27 / ${0.07 * flat}), 0 10px 26px -16px rgb(20 22 27 / ${0.4 * flat})` }}>
                  {askA > 0 && (
                    <div className="st-morph-c" style={{ width: CW, top: (h - askH) / 2, opacity: askA,
                      filter: askA < 1 ? `blur(${2 * (1 - askA)}px)` : undefined }}>
                      <C11Ask t={t} d={ASK} hlWhere={hlWhere} hlWhat={hlWhat} hlFade={hlFade} approveAt={T.PRESS}
                        low={defocus(lowSoft, cam.z * s)} />
                    </div>
                  )}
                  {t >= T.APPROVED && (
                    <div className="st-morph-c" style={{ width: CW, top: (h - doneH) / 2 }}>
                      <C11Done t={t} d={ASK} by={APPROVED.by} at={APPROVED.at} tickAt={T.APPROVED + 160} groups={doneGroups} />
                    </div>
                  )}
                </div>
              </div>
            </div>
          )}

          <Cursor p={cur} t={t} pressAt={[T.PRESS]} opacity={curA} />
        </Camera>

        {/* the small logo, top left of the frame (top right is the voice label's), held on the stage as C6 */}
        {logoA > 0 && <Logo x={22} y={19} track="control" style={{ transform: "scale(1.2)", transformOrigin: "0 0", opacity: logoA }} />}
        {chip > 0 && (
          <p className="st-when c11-when" style={{ left: 108, top: 21, opacity: chip, transform: `translateY(${-6 * (1 - chip)}px)` }}>
            {DAY}<Roll t={t} at={T.APPROVED} from="4" to="5" />
          </p>
        )}
      </div>

      <Captions t={t} cues={CUES} stage={stage} />
      <EndCard t={t} start={T.END} track="control" line="Nothing goes out without your yes." />
      <VoiceNote stage={stage} />

      {/* layout probe: every block in its final state, measured once */}
      <div ref={m.root} className="st-probe" aria-hidden="true" style={{ width: COL }}>
        <div ref={m.mark("req")} style={{ width: COL }}><OwnMsg time="10:14">{REQUEST}</OwnMsg></div>
        <div ref={m.mark("ask")} style={{ width: CW }}>
          <C11Ask t={0} d={ASK} boxRef={m.mark("box")} approveRef={m.mark("ok")} />
        </div>
        <div ref={m.mark("done")} style={{ width: CW }}><C11Done t={0} d={ASK} by={APPROVED.by} at={APPROVED.at} /></div>
        <div ref={m.mark("omar")} style={{ width: COL }}><Msg who="O" name="Omar Haddad · 09:10"><Bubble>{OMAR}</Bubble></Msg></div>
        <div ref={m.mark("post")} style={{ width: COL }}>
          <Msg who="M" name="Max · 10:15"><C11Post post={POST} asker="Rachitaa" /></Msg>
        </div>
      </div>
    </>
  );
}

export const C11: ClipDef = {
  id: "C11",
  title: "Share it in another channel, after your yes",
  track: "control",
  formats: ["16x9"],
  duration: DURATION,
  audio: cuesOf(V, LINES),
  beats: [
    { at: 0, name: "Her request + the approval card" },
    { at: T.LIFT, name: "Lift" },
    { at: T.CAM_B, name: "Camera: where, and what" },
    { at: T.HL_WHERE, name: "Marker: Sales > General" },
    { at: T.HL_WHAT, name: "Marker: the post" },
    { at: T.CAM_C, name: "Camera: the whole card" },
    { at: T.CUR_GO, name: "Cursor to Approve and post" },
    { at: T.PRESS, name: "Approve and post" },
    { at: T.APPROVED, name: "Posted in Sales > General" },
    { at: T.FADE, name: "Fade-through: Sales › General" },
    { at: T.HL_FOOT, name: "Marker: Posted by Max for Rachitaa" },
    { at: T.PUSH, name: "Slow push in" },
    { at: T.END, name: "End card" },
  ],
  sheet: [0, 2000, 4000, 5000, 6300, 8200, 10250, 11100, 12800, 14200, 15900, 18100],
  poster: 6300,
  Scene: C11Scene,
};
