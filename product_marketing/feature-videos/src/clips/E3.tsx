// HOLD (Karthi, 10 Dec 2026): built in full, but RENDERED AND PUBLISHED ONLY AFTER Step 14's tests pass
// (test_summary_after_call_e2e; Save decisions and the meeting's quiet plan are what the email is drawn from) AND this
// exact flow has been rehearsed once in the simulator as a test (the follow-up email from a call has no test yet).
//
// E3 · The follow-up email after the meeting · best-of · Email & calendar (scripts v4, 10-video-scripts.md).
// Right after the meeting, Max drafts the follow-up email in Rachitaa's name from what the meeting decided; she
// changes what she likes, checks the new copy and presses send herself. Prince gets it in his inbox, signed by her,
// with "— Written with Max" at the end.
//
// Truth (12-truth-sheet 1.5, 3.11-3.12, §2 "email", §4 row E3, §5; checked in the code, read only):
// - max/teams/mail_cards.py email() / sending() / handed_over() (texts: see studio/ui/e3-email.tsx). Only the asker
//   sees the buttons and only she can approve, always (max/agent/mail_cards.py mail_card_action: "Only Rachitaa can
//   approve this." for anyone else; Setup can't change it). Approvals stay open 24 h: "open until Thu 10 Dec, 14:25".
// - Edit → the same card with inputs; "Check the new copy" runs every check again and shows the new copy frozen, with
//   the note "This is the new copy, exactly as it will be sent. Check it, then press Approve and send."
//   (mail_cards.py _mail_new_copy); only Approve and send on that copy sends it. Then "Sending… approved by Rachitaa,
//   14:26" and "✅ Handed to Outlook · approved by Rachitaa, 14:26" (never "Delivered": Outlook still delivers it).
// - The text that is sent: the body (AI words), the asker's name, then "— Written with Max" (mail_tools.py
//   body_with_footer(); limits.toml [mail] footer), as plain text from her own mailbox (max/mail/outlook.py). Inside the
//   company only (the foot says so). Names only on screen (rule): the card's real From / To show addresses.
// - The draft's facts: decisions from the decisions log after Save (source "Decision: Northwind keeps the old price",
//   place Pricing weekly), next steps from the meeting's quiet plan (source "Plan: Pricing weekly · 2026-12-09", the
//   ISO day is the plan's real title, max/agent/plan_cards.py tasks_from_call). Call tasks are never OK'd by silence,
//   so Prince's still reads "not confirmed yet" (the reason the draft may carry it, and the line she removes).
// - Email by voice is not possible (voice answers only: max/agent/service.py): she types the request in the meeting
//   chat. "Still open" items live only on the summary card (truth rule 10): the email has decisions and next steps.
// - The summary card above her request (Step 14, after Save): ✅ Decided / 📌 Next steps What · Who · By with the
//   "14:03 ▸" links, ❓ Still open, "✅ Saved by Rachitaa at 14:23 (1 decision)", Forget a part (max/teams/
//   call_cards.py summary()): M6's card (studio/ui/m6-summary.tsx, imported, not edited) with M6's data, scrolled so
//   only its end shows.
// - Story day Wed 9 Dec 2026 (the corner chip): Pricing weekly 14:00-14:20, saved 14:23, her request 14:25, approved
//   14:26. Prince's inbox is a plain mail app (no brand), as E4 draws one; its other two rows are sample mail.
//
// Changes from the script, with reasons:
// - 27.0 s + the silent end card, not 20 s (the ✅ card holds while "from your mailbox" is said over its "Sent from" line): the edit (select, remove, check the new copy) and the new-copy note need
//   real reading holds (viewer review 16), and the inbox gets two short lines.
// - The removed words are SELECTED (a drag, the field's blue selection) and then collapse, not struck through: a text
//   field can't show a strike, and the selection shows exactly what she removes.
// - After Check the camera holds on the real note "⚠️ This is the new copy, exactly as it will be sent. …" (marker on
//   "exactly as it will be sent") and on the edited line, as the truth sheet asks.
// - The body is laid out as an email (paragraphs, "- " lines: it is sent as plain text); the words are the script's.
// - "Sending…" is a short real state before "✅ Handed to Outlook"; the box closes around the spot she pressed, so
//   the camera never has to chase the card. Then the card's box becomes the reading pane of Prince's inbox
//   (screen.morph); a tag "Prince's inbox" (an annotation outside the app, as E4) says whose it is.
// - The ✅ is drawn without the kit's tick bounce (this clip keeps zero bounce).
// - The Max logo is held on the frame (as C6, E4), top left; the corner chip "Wed 9 Dec, 14:25" shows on the opening
//   wide shot only (so "open until Thu 10 Dec, 14:25" reads as tomorrow).
//
// Narration (research 19; E3.audio.json, tools/make_voice.py E3; "Rachitaa" via RACHITAA_PHONEMES). Max, first
// person, one short line per beat; starts = AT below (timed to the real files). The end card is silent: no end line.
//   open    (300)   "Meeting's done. Rachitaa asks me for the follow-up."        (her request and the card coming in)
//   draft   (4250)  "I draft it from what you decided."                          ("decided" ≈ the marker on Decided, 5400)
//   edit    (9550)  "Change anything before it goes."                            ("Change" ≈ her click in the field, 9650)
//   send    (15750) "You press send, not me."                                    ("press send" ≈ the press, 16250)
//   mailbox (18100) "It comes from your mailbox,"            (on the ✅ card: "Sent from Rachitaa's mailbox" lights, 18600;
//                                                             not over "Prince's inbox": eleventh review)
//   name    (22850) "in your name,"                          ("name" ≈ the marker on the sender "Rachitaa", 23300)
//   written (24230) "and it says it was written with me."    ("written with me" ≈ the marker on the footer, 25300)
// Silence: the draft read (≈6.5-7.0 s), the new copy and its note (≈12.1-15.7 s), "Handed to Outlook" (≈17.3-19 s).
//
// Beats (ms): 0 the meeting chat: the summary card's end (decisions saved) and her request · 800 Max's email card
// slides in · 3200 lift.up (the chat blurs) · 3300 camera on the top of the card · 5400 markers: Decided, the next
// steps · 7000 camera down to the buttons · 8350 Edit · 8500 the edit view · 8600 camera on "The email" and Check ·
// 9650 click into the text · 9800 drag-select ", not confirmed yet" · 10700 Backspace: the words collapse · 11900
// Check the new copy · 12050 the new copy · 12150 camera on its top · 13050 marker on "exactly as it will be sent" ·
// 13650 marker on the edited line · 14800 camera down to Approve and send · 16250 pressed · 16400 "Sending…" (the box
// closes around the button) · 17300 "✅ Handed to Outlook" · 18600 marker on "Sent from Rachitaa's mailbox" · 20600 the
// box becomes Prince's reading pane (screen.morph), camera out to his inbox · 23300 marker on "Rachitaa" · 24200 slow
// push in · 25300 marker on "— Written with Max" · 27000 end card (silent).
import { useMemo, type CSSProperties } from "react";
import { Camera, camAt, camSpeed, frameBox, type Box, type Cam, type Shot } from "../studio/camera";
import { Captions, type Cue } from "../studio/caption";
import { setMotion, type ClipDef } from "../studio/clip";
import { Cursor, cursorAt } from "../studio/cursor";
import { EndCard, sceneOut } from "../studio/endcard";
import { FORMATS, Logo, type FormatId } from "../studio/frame";
import { EASE, KIT, at, caretOn, clamp, enter, minJerk, mix, sp } from "../studio/kit";
import { useMeasure } from "../studio/measure";
import { VoiceNote } from "../studio/subtitle";
import { cuesOf, type Line, type VoiceSet } from "../studio/voice";
import VOICE from "./E3.audio.json";
import { AppWindow, Avatar, Mention, Msg, feedBox } from "../studio/ui";
import { OwnMsg } from "../studio/ui/dm";
import { E3Ask, E3Done, E3Edit, E3Sending, type E3Mail } from "../studio/ui/e3-email";
import { SummaryCard, useSummaryLayout, type SummaryData, type SummaryState } from "../studio/ui/m6-summary";
import { E3List, E3Read, type InboxRow } from "../studio/ui/e3-inbox";
import "./E3.css";

// ---------------------------------------------------------------- timeline (ms)
const T = {
  CARD_IN: 800,                                     // Max's email card slides in (the chat scrolls up with it)
  LIFT: 3200, CAM_B: 3300,                          // lift.up; camera on the card's top (settles ≈ 4100)
  HL_DEC: 5400, HL_S1: 5750, HL_S2: 5950, HL_OFF: 6700,
  CAM_C: 7000,                                      // down to the buttons (settles ≈ 7800)
  CUR_IN: 7300, CUR_GO: 7350, EDIT: 8350,           // cursor to Edit, pressed
  EDIT_V: 8500, CAM_D: 8600,                        // the edit view; camera on "The email" and Check (settles ≈ 9400)
  CUR2_GO: 8700, CLICK_IN: 9650, DRAG: 9800, DEL: 10700,   // click into the text, drag-select, Backspace
  CUR3_GO: 11050, CHECK: 11900,                     // to Check the new copy, pressed
  COPY_V: 12050, CAM_F: 12150,                      // the new copy; camera on its top (settles ≈ 12950)
  HL_WARN: 13050, HL_EDITED: 13650, HL2_OFF: 14450,
  CAM_G: 14800,                                     // down to Approve and send (settles ≈ 15600)
  CUR4_IN: 15100, CUR4_GO: 15150, SEND: 16250,
  SENDING: 16400, CAM_H: 16450, DONE: 17300,        // "Sending…" (the box closes around the button), then handed over
  HL_SENT: 18600,                                   // marker on "Sent from Rachitaa's mailbox" ("your mailbox")
  MORPH: 20600, TAG: 21100,                         // the box becomes Prince's reading pane; camera out to his inbox
  HL_FROM: 23300, PUSH: 24200, HL_FOOT: 25300,
  END: 27000,
};
const DURATION = T.END + KIT.endCard.holdMs;   // the end card is silent (Karthi, 10 Dec 2026)

// narration starts (E3.audio.json, tools/make_voice.py), each placed so its key word lands on its visual (word times
// read from the files' level envelopes): "decided" ≈ +1270 ms (5520, the Decided marker 5400) · "Change" ≈ +50 ms
// (9600, her click 9650) · "send" ≈ +550 ms (16300, the press 16250) · "from your mailbox" ≈ +540-1490 ms (18640-19590,
// the marker on "Sent from Rachitaa's mailbox" 18600) · "name" ≈ +450 ms (23300, the marker on "Rachitaa") · "written
// with" ≈ +1070 ms (25300, the footer marker). Captions start with their line.
const AT = { open: 300, draft: 4250, edit: 9550, send: 15750, mailbox: 18100, name: 22850, written: 24230 };
const V = VOICE as VoiceSet;
const LINES: Line[] = (Object.keys(AT) as (keyof typeof AT)[]).map((id) => ({ id, at: AT[id] }));

// ---------------------------------------------------------------- words
const REQUEST_TAIL = "email Prince and Karthi the decisions and next steps from today's call";
const MAIL: E3Mail = {
  asker: "Rachitaa", from: "Rachitaa", to: "Prince, Karthi", subject: "Pricing weekly: decisions and next steps",
  expires: "until Thu 10 Dec, 14:25", approvedAt: "14:26",
  sources: "1. Decision: Northwind keeps the old price (Pricing weekly) · 2. Plan: Pricing weekly · 2026-12-09 (Pricing weekly)",
  // the draft: AI words (expected, as the script)
  intro: "Hi Prince, hi Karthi, here is what we agreed in today's Pricing weekly.",
  decided: "Decided: Northwind keeps the old price.",
  next: "Next steps:",
  step1: "- Send Northwind the quote (Rachitaa, by Fri 11 Dec)",
  step2: ["- Update the price list slides (Prince, by Mon 14 Dec", ", not confirmed yet", ")"],
  sign: ["Thanks,", "Rachitaa"],
  footer: "Written with Max",
};
const NOTE = "This is the new copy, exactly as it will be sent. Check it, then press Approve and send.";
const NOTE_KEY = "exactly as it will be sent";
// the summary card above her request: M6's data (the same meeting), after Save decisions (recap and items: AI words)
const SUMMARY: SummaryData = {
  subject: "Pricing weekly",
  sub: "Wed 9 Dec · 14:00–14:20 · 3 people",
  recap: "The team went through the new price list. Northwind stays on its old price; Rachitaa sends the quote and Prince updates the slides.",
  decided: [{ text: "Northwind keeps the old price.", at: "14:03" }],
  steps: [
    { text: "Send Northwind the quote", who: "Rachitaa", by: "Fri 11 Dec", at: "14:04" },
    { text: "Update the price list slides", who: "Prince", by: "Mon 14 Dec", at: "14:09" },
  ],
  open: [{ text: "Who checks the new price list?", at: "14:12" }],
  saved: "Saved by Rachitaa at 14:23 (1 decision)",
  save: true,
  forget: true,
};
const SUM_S: SummaryState = { saved: 1, saveGone: 1 };   // saved: Save decisions is gone, Forget a part stays
const INBOX: InboxRow[] = [
  { from: "Rachitaa", subject: MAIL.subject, preview: "Hi Prince, hi Karthi, here is what we agreed…", when: "14:26", unread: true },
  { from: "Omar Haddad", subject: "Pipeline numbers for this week", preview: "Here are the numbers from the review…", when: "11:02" },
  { from: "Praga", subject: "Samples shipped", preview: "The 12 engineering samples left today…", when: "Tue" },
];
const TODAY = "Wed 9 Dec, 14:25";

// captions: the short form of each planned line ("I" in the voice, "Max" in the captions); each leaves with its screen,
// and changes only while the camera is still
const CUES: Cue[] = [
  { text: "Meeting done. Rachitaa asks for the follow-up.", from: AT.open, to: AT.draft },
  { text: "Max drafts it from what you decided.", from: AT.draft, to: T.CAM_C - 320 },
  { text: "Change anything before it goes.", from: AT.edit, to: AT.send },
  { text: "You press send. Not Max.", from: AT.send, to: AT.mailbox },
  { text: "From your mailbox…", from: AT.mailbox, to: T.MORPH - 320 },   // leaves with the ✅ card
  { text: "…in your name, and it says “Written with Max”.", from: AT.name, to: T.END },
];

// ---------------------------------------------------------------- layout (units)
const W0 = { x: 150, y: 52, w: 660, h: 416, rail: 58, top: 48, composer: 56, pad: 22 };   // the meeting chat
const FEED = feedBox(W0);
const PADX = 22;
const COL = W0.w - W0.rail - PADX * 2;
const BODY_X = 40;               // message body x inside a block (avatar 30 + gap 10)
const CW = 500;                  // Max's card
const NAME_H = 20;
const GAP = 12;
const VIS = 150;                 // how much of the card shows in the chat before it lifts
const LIFT_S = 1.03;             // the lifted card's size
const LIFT_TOP = 70;             // the lifted card's top edge (world)
const IW = { x: 170, y: 72, w: 620, h: 380, rail: 0, top: 48, composer: 0, pad: 18 };    // Prince's inbox
const LIST_W = 206;
const PANE: Box = { x: IW.x + LIST_W, y: IW.y + IW.top, w: IW.w - LIST_W, h: IW.h - IW.top };
const TAG_H = 30;
const TOP_Y = 66;                // stage y of the lifted card's top edge in the shots on its top (below the logo)
const CAP_Y = 456;               // stage y the shots keep their point above (the caption pill starts at 468)
const CX0 = FEED.x + PADX + BODY_X + CW / 2;      // the card's centre x (it lifts straight up)

const relBox = (b: Box, r: Box): Box => ({ x: b.x - r.x, y: b.y - r.y, w: b.w, h: b.h });
/** While the card unfolds out of the chat: everything below `visible` is hidden, with a soft edge `soft` units tall. */
const fadeEdge = (visible: number, soft: number): CSSProperties => {
  const m = `linear-gradient(#000 0, #000 ${Math.max(0, visible - soft)}px, transparent ${visible}px)`;
  return { maskImage: m, WebkitMaskImage: m };
};

function E3Scene({ t, format }: { t: number; format: FormatId }) {
  const F = FORMATS[format];
  const stage = { uw: F.uw, uh: F.uh };
  const m = useMeasure();
  const sum = useSummaryLayout(SUMMARY, CW);
  const sumGeo = sum.geo(SUM_S);

  // ------------------------------------------------ measured sizes (once, after fonts load)
  const reqH = m.get("req", { x: 0, y: 0, w: COL, h: 60 }).h;
  const tailH = sumGeo.h;
  const ask = m.get("ask", { x: 0, y: 0, w: CW, h: 470 });
  const edit = m.get("edit", { x: 0, y: 0, w: CW, h: 560 });
  const copy = m.get("copy", { x: 0, y: 0, w: CW, h: 490 });
  const hSend = m.get("send", { x: 0, y: 0, w: CW, h: 72 }).h;
  const hDone = m.get("done", { x: 0, y: 0, w: CW, h: 150 }).h;
  const aSteps = relBox(m.get("a_steps", { x: 15, y: 200, w: 450, h: 52 }), ask);
  const aFeet = relBox(m.get("a_feet", { x: 15, y: 370, w: 470, h: 40 }), ask);
  const aEdit = relBox(m.get("a_edit", { x: 150, y: 430, w: 46, h: 26 }), ask);
  const eCut = relBox(m.get("e_cut", { x: 300, y: 330, w: 110, h: 18 }), edit);
  const eField = relBox(m.get("e_field", { x: 15, y: 200, w: 470, h: 200 }), edit);
  const eCheck = relBox(m.get("e_check", { x: 15, y: 520, w: 140, h: 26 }), edit);
  const cNote = relBox(m.get("c_note", { x: 15, y: 60, w: 470, h: 32 }), copy);
  const cSteps = relBox(m.get("c_steps", { x: 15, y: 230, w: 450, h: 52 }), copy);
  const cFeet = relBox(m.get("c_feet", { x: 15, y: 390, w: 470, h: 40 }), copy);
  const cApp = relBox(m.get("c_app", { x: 15, y: 450, w: 130, h: 26 }), copy);
  const cActsB = relBox(m.get("c_acts", { x: 0, y: 440, w: 470, h: 40 }), copy);
  const pane = m.get("pane", { x: 0, y: 0, w: PANE.w, h: 300 });
  const pFrom = relBox(m.get("p_from", { x: 60, y: 50, w: 60, h: 17 }), pane);
  const pFoot = relBox(m.get("p_foot", { x: 20, y: 270, w: 140, h: 19 }), pane);

  // ------------------------------------------------ fixed geometry (not from t)
  const g = useMemo(() => {
    // the chat, feed-local: after the card has come in (final) and before (everything lower by `shift0`)
    const msgTop = FEED.h - VIS - NAME_H;
    const reqTop = msgTop - GAP - reqH;
    const tailTop = reqTop - GAP - tailH;
    const shift0 = (FEED.h - 14 - reqH) - reqTop;
    const preTop = FEED.y + msgTop + NAME_H;          // the card's top in the chat (world), once in
    /** a card-local point of the lifted card, in the world (scaled about its top centre) */
    const L = (x: number, y: number, top = LIFT_TOP) => ({ x: CX0 + (x - CW / 2) * LIFT_S, y: top + y * LIFT_S });
    const LB = (b: Box, top = LIFT_TOP): Box => { const p = L(b.x, b.y, top); return { x: p.x, y: p.y, w: b.w * LIFT_S, h: b.h * LIFT_S }; };
    const cardX = CX0 - (CW * LIFT_S) / 2;

    // A: the whole meeting chat, readable (its top edge below the logo, its composer above the caption)
    const camA: Cam = { z: 1, cx: 480, cy: 270 };
    const camA0: Cam = { ...camA, z: 0.965 };
    // B: the card's top: head, why, facts and the email down to its next steps
    // (the card's top edge at stage y TOP_Y, below the logo; the next steps' last line above the caption)
    const camTop = (bottom: number): Cam => {
      const z = clamp(1.15, 1.6, (CAP_Y - TOP_Y) / ((bottom + 8) * LIFT_S));
      return { z, cx: CX0, cy: LIFT_TOP - (TOP_Y - stage.uh / 2) / z };
    };
    const camB = camTop(aSteps.y + aSteps.h);
    // C: the card's bottom: sources, foot, the buttons (the cursor comes to Edit)
    const camC = frameBox(LB({ x: 0, y: aFeet.y - 70, w: CW, h: ask.h - aFeet.y + 70 + 8 }), stage, { fill: 0.94, maxZ: 1.6, screenY: 0.53 });
    // D: the edit view, from the line she changes down to Check the new copy
    const camD = frameBox(LB({ x: 0, y: eField.y - 10, w: CW, h: eCheck.y + eCheck.h + 12 - (eField.y - 10) }), stage,
      { fill: 0.94, maxZ: 1.75, screenY: 0.46, freeH: CAP_Y - 40 });
    // F: the new copy's top: the note, the facts and the email down to the edited line
    const camF = camTop(cSteps.y + cSteps.h);
    // G: the new copy's bottom: sources, foot, Approve and send
    const camG = frameBox(LB({ x: 0, y: cFeet.y - 70, w: CW, h: copy.h - cFeet.y + 70 + 8 }), stage, { fill: 0.94, maxZ: 1.6, screenY: 0.53 });
    // the "Sending…" / handed-over box closes around the spot she pressed: its centre stays at Yc (G's 0.44 line)
    const Yc = camG.cy + (0.44 * stage.uh - stage.uh / 2) / camG.z;
    const doneBox: Box = { x: cardX, y: Yc - (hDone * LIFT_S) / 2, w: CW * LIFT_S, h: hDone * LIFT_S };
    const camH = frameBox(doneBox, stage, { fill: 0.9, maxZ: 1.75, screenY: 0.44 });
    // I: Prince's inbox, whole (the tag above it, the window above the caption); then a slow push in about the email
    const camI: Cam = { z: 1, cx: 480, cy: 270 };
    const fa = { x: PANE.x + PANE.w / 2, y: PANE.y + pFoot.y };
    const zJ = 1.045;
    const camJ: Cam = { z: zJ, cx: fa.x - (fa.x - camI.cx) / zJ, cy: fa.y - (fa.y - camI.cy) / zJ };

    // cursor targets (world)
    const editP = L(aEdit.x + aEdit.w * 0.5, aEdit.y + aEdit.h * 0.6);
    const cutA = L(eCut.x + 1, eCut.y + eCut.h * 0.55);
    const cutB = L(eCut.x + eCut.w - 1, eCut.y + eCut.h * 0.55);
    const checkP = L(eCheck.x + eCheck.w * 0.5, eCheck.y + eCheck.h * 0.6);
    const appP = L(cApp.x + cApp.w * 0.5, cApp.y + cApp.h * 0.6);
    return { msgTop, reqTop, tailTop, shift0, preTop, cardX, camA, camA0, camB, camC, camD, camF, camG, camH, camI, camJ,
      Yc, doneBox, editP, cutA, cutB, checkP, appP };
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [m.ready, sum.ready, format]);

  // ------------------------------------------------ the camera
  const shots: Shot[] = [
    { at: 0, cam: g.camA, s: { vd: 1.6, bounce: 0 } },        // a held shot settling in
    { at: T.CAM_B, cam: g.camB, s: { vd: 0.75, bounce: 0 } },
    { at: T.CAM_C, cam: g.camC },
    { at: T.CAM_D, cam: g.camD },
    { at: T.CAM_F, cam: g.camF },
    { at: T.CAM_G, cam: g.camG },
    { at: T.CAM_H, cam: g.camH, s: { vd: 0.8, bounce: 0 } },
    { at: T.MORPH, cam: g.camI, s: { vd: 0.8, bounce: 0 } },
    { at: T.PUSH, cam: g.camJ, s: { vd: 2.6, bounce: 0 } },   // a held shot that breathes in
  ];
  const cam: Cam = camAt(t, g.camA0, shots);
  setMotion((tt) => camSpeed(tt, g.camA0, shots, stage));

  // ------------------------------------------------ the chat: the card comes in, the chat scrolls up with it
  const pIn = sp(t, T.CARD_IN, { vd: 0.55, bounce: 0 });
  const shift = g.shift0 * (1 - pIn);
  const inA = at(t, T.CARD_IN, 260, EASE.out);
  const feedStyle = (y: number, extra?: CSSProperties): CSSProperties => ({
    position: "absolute", left: PADX, top: 0, width: COL, ...extra, transform: `translateY(${y}px)`,
  });

  // ------------------------------------------------ the card: lift, the views, the box closing, the morph
  const up = sp(t, T.LIFT, KIT.lift.up);
  const lifted = t >= T.LIFT;
  const mo = sp(t, T.MORPH, { vd: 0.6, bounce: 0 });           // the box becomes Prince's reading pane
  const shadowA = at(t, T.LIFT, KIT.lift.shadowMs) * (1 - at(t, T.MORPH, 300, EASE.std));
  const bgIn = at(t, T.LIFT + KIT.lift.bgDelayMs, KIT.lift.bgMs);
  const chatOut = at(t, T.MORPH, 320, EASE.std);
  const rx = (KIT.lift.tiltRest * up + (KIT.lift.tiltFrom - KIT.lift.tiltRest) * Math.sin(Math.PI * clamp(0, 1, up))) * (1 - mo);
  const s = mix(1, LIFT_S, up);
  // heights: open → edit → new copy → sending → handed over (screen.morph, decel)
  const mE = at(t, T.EDIT_V, KIT.morph.ms, EASE.decel);
  const mC = at(t, T.COPY_V, KIT.morph.ms, EASE.decel);
  const mS = at(t, T.SENDING, 520, EASE.inOut);
  const mD = at(t, T.DONE, KIT.morph.ms, EASE.decel);
  const h = mix(mix(mix(mix(ask.h, edit.h, mE), copy.h, mC), hSend, mS), hDone, mD);
  // top edge: from the chat up to LIFT_TOP; while sending, the box closes around Yc (the button she pressed)
  const topOpen = mix(g.preTop, LIFT_TOP, up);
  const top = mix(topOpen, g.Yc - (h * s) / 2, mS);
  // the part under the composer unfolds as the card rises
  const visPre = FEED.y + FEED.h - g.preTop;
  const vis = mix(visPre, ask.h + 40, clamp(0, 1, up * 1.08));
  // contents
  const askA = 1 - at(t, T.EDIT_V, 150, EASE.std);
  const editA = at(t, T.EDIT_V + 120, 240, EASE.out) * (1 - at(t, T.COPY_V, 150, EASE.std));
  const copyA = at(t, T.COPY_V + 120, 240, EASE.out) * (1 - at(t, T.SENDING, 150, EASE.std));
  const sendA = at(t, T.SENDING + 220, 240, EASE.out) * (1 - at(t, T.DONE, 150, EASE.std));
  const doneOut = 1 - at(t, T.MORPH, 160, EASE.std);
  const doneGroups = [0, 1, 2, 3].map((i) => enter(t, T.DONE + 140 + i * KIT.cardIn.staggerMs));
  // markers: what the draft is made from; then the new-copy note and the edited line
  const hl = {
    dec: at(t, T.HL_DEC, 520, EASE.inOut), s1: at(t, T.HL_S1, 520, EASE.inOut), s2: at(t, T.HL_S2, 600, EASE.inOut),
    fade: 1 - at(t, T.HL_OFF, KIT.highlight.outMs, EASE.std),
  };
  const hl2fade = 1 - at(t, T.HL2_OFF, KIT.highlight.outMs, EASE.std);
  const noteHl = at(t, T.HL_WARN, 650, EASE.inOut);
  const hlEdited = { s2: at(t, T.HL_EDITED, 600, EASE.inOut), fade: hl2fade };
  // the edit: click into the text, drag over ", not confirmed yet", Backspace (the words collapse), the caret
  const focus = at(t, T.CLICK_IN, 160, EASE.out);
  const DRAG_MS = 600;
  const sel = t < T.DRAG ? 0 : minJerk((t - T.DRAG) / DRAG_MS);
  const gone = at(t, T.DEL, 200, EASE.std);
  const caret: "start" | "end" | undefined =
    t >= T.CLICK_IN && t < T.DRAG ? "start" : t >= T.DEL ? (caretOn(t, T.DEL) ? "end" : undefined) : undefined;

  // the floating box (world units, not scaled): the card's box, then (morph) the reading pane
  const boxW: Box = {
    x: mix(CX0 - (CW * s) / 2, PANE.x, mo), y: mix(top, PANE.y, mo), w: mix(CW * s, PANE.w, mo), h: mix(h * s, PANE.h, mo),
  };
  const flat = (1 - shadowA) * (1 - mo);                         // the card's own soft shadow while it sits in the chat
  const boxR = mix(16, 0, mo);
  // the box fades as it lands: the inbox's own pane (white, under it) takes over and its email comes in at once
  const boxA = 1 - at(t, T.MORPH + 300, 260, EASE.std);

  // ------------------------------------------------ cursors
  const cur1 = cursorAt(t, { x: g.editP.x + 150, y: g.editP.y + 80 }, [
    { at: T.CUR_GO, dur: 800, to: g.editP },
    { at: T.CUR2_GO, dur: 800, to: g.cutA },
    { at: T.DRAG, dur: DRAG_MS, to: g.cutB },
    { at: T.CUR3_GO, dur: 700, to: g.checkP },
    { at: T.CHECK + 350, dur: 600, to: { x: g.checkP.x + 50, y: g.checkP.y + 46 } },
  ]);
  const cur1A = at(t, T.CUR_IN, KIT.cursor.fadeMs) * (1 - at(t, T.CHECK + 380, 220, EASE.std));
  const cur2 = cursorAt(t, { x: g.appP.x + 150, y: g.appP.y + 70 }, [
    { at: T.CUR4_GO, dur: 800, to: g.appP },
    { at: T.SEND + 350, dur: 600, to: { x: g.appP.x + 50, y: g.appP.y + 46 } },
  ]);
  const cur2A = at(t, T.CUR4_IN, KIT.cursor.fadeMs) * (1 - at(t, T.SEND + 380, 220, EASE.std));

  // ------------------------------------------------ Prince's inbox
  const inboxA = at(t, T.MORPH + 100, 380, EASE.out);
  const paneIn = at(t, T.MORPH + 320, 320, EASE.out);
  const tagA = at(t, T.TAG, 320, EASE.out);
  const hlFrom = at(t, T.HL_FROM, 520, EASE.inOut);
  const hlFoot = at(t, T.HL_FOOT, 620, EASE.inOut);

  // ------------------------------------------------ the corner chip (today), on the opening wide shot only
  const chip = at(t, 150, 300, EASE.decel) * (1 - at(t, T.LIFT, 250, EASE.std));
  // the logo steps away while the card floats (zoomed in, it would sit on the card's text) and is back for the inbox
  const logoA = 1 - at(t, T.LIFT, 300, EASE.std) * (1 - at(t, T.MORPH + 700, 350, EASE.out));

  const blur = bgIn * (1 - chatOut);
  return (
    <>
      <div className="st-abs" style={{ width: stage.uw, height: stage.uh, ...sceneOut(t, T.END) }}>
        <Camera cam={cam} stage={stage}>
          {/* Prince's inbox: under everything, comes in as the meeting chat goes */}
          {inboxA > 0 && (
            <div className="st-abs e3-mail" style={{ width: stage.uw, height: stage.uh, opacity: inboxA,
              transformOrigin: `${IW.x + IW.w / 2}px ${IW.y + IW.h / 2}px`, transform: `scale(${mix(0.98, 1, inboxA)})` }}>
              {tagA > 0 && (
                <p className="e3-who" style={{ left: IW.x, top: IW.y - TAG_H - 8, width: IW.w, height: TAG_H, opacity: tagA,
                  transform: `translateY(${6 * (1 - tagA)}px)` }}><Avatar who="P" />Prince's inbox</p>
              )}
              <AppWindow title="Inbox" tabs={[]} win={IW} z={cam.z} composer={<></>}>
                <E3List rows={INBOX} style={{ width: LIST_W }} />
                <div className="e3-pane" style={{ left: LIST_W, width: PANE.w }}>
                  <E3Read m={MAIL} who="R" color="var(--t-memory)" when="Wed 9 Dec, 14:26" hlFrom={hlFrom} hlFoot={hlFoot}
                    style={{ opacity: paneIn, transform: `translateY(${6 * (1 - paneIn)}px)` }} />
                </div>
              </AppWindow>
            </div>
          )}

          {/* the meeting chat: blurred and pushed back while the card floats; leaves with the morph */}
          {chatOut < 1 && (
            <div className="st-abs" style={{
              width: stage.uw, height: stage.uh, opacity: 1 - chatOut,
              filter: blur > 0.001 ? `blur(${(KIT.lift.bgBlurPx * blur) / cam.z}px)` : undefined,
              transform: blur > 0.001 ? `scale(${1 - (1 - KIT.lift.bgScale) * blur})` : undefined,
              transformOrigin: `${CX0}px ${g.preTop}px`,
            }}>
              <AppWindow title="Pricing weekly" tabs={["Chat", "Files"]} win={W0} z={cam.z}
                composer={<div className="st-compose-box"><span className="st-ph">Type a message</span></div>}>
                {/* the end of the summary card (Max's, after the call; Save decisions already pressed) */}
                <div style={feedStyle(g.tailTop + shift)}><div style={{ marginLeft: BODY_X, width: CW }}><SummaryCard t={t} d={SUMMARY} width={CW} geo={sumGeo} s={SUM_S} /></div></div>
                <div style={feedStyle(g.reqTop + shift)}>
                  <OwnMsg time="14:25"><Mention /> {REQUEST_TAIL}</OwnMsg>
                </div>
                {t >= T.CARD_IN && (
                  <div style={feedStyle(g.msgTop + shift, { opacity: inA })}>
                    <Msg who="M" name="Max · 14:25">
                      {/* in the chat until it lifts (the feed clips it under the composer); then it floats, drawn above */}
                      {!lifted
                        ? <div className="ac-card e3-float" style={{ marginTop: 4, width: CW, height: ask.h }}><E3Ask t={t} m={MAIL} /></div>
                        : <div style={{ height: 4 }} />}
                    </Msg>
                  </div>
                )}
              </AppWindow>
            </div>
          )}

          {/* dim behind the floating card */}
          {bgIn * (1 - chatOut) > 0.001 && (
            <div className="st-abs" style={{ left: -2000, top: -2000, width: 5000, height: 5000, background: "var(--ink)",
              opacity: KIT.lift.bgDim * bgIn * (1 - chatOut) }} />
          )}

          {/* the card: lifts out of the chat, edit, new copy, sending, handed over; then its box becomes the pane */}
          {lifted && boxA > 0 && (
            <div className="st-abs" style={{ width: boxW.w, height: boxW.h, zIndex: 5, opacity: boxA,
              transform: `translate(${boxW.x}px, ${boxW.y}px)` }}>
              <div style={{ position: "absolute", inset: 0, transformOrigin: "50% 100%",
                transform: rx > 0.001 ? `perspective(${KIT.lift.perspective}px) rotateX(${rx}deg)` : undefined }}>
                {shadowA > 0 && <div className="st-lift-shadow" style={{ opacity: shadowA * clamp(0, 1, up * 3), borderRadius: boxR,
                  bottom: "auto", height: Math.min(boxW.h, vis * s) }} />}
                <div className="ac-card e3-float" style={{ position: "absolute", inset: 0, borderRadius: boxR, overflow: "hidden",
                  boxShadow: `0 1px 2px rgb(20 22 27 / ${0.06 * flat}), 0 10px 26px -16px rgb(20 22 27 / ${0.4 * flat})`, ...(vis < ask.h + 39 ? fadeEdge(vis * s, 26 * clamp(0, 1, up * 4)) : null) }}>
                  <div style={{ position: "absolute", left: 0, top: 0, width: CW, transformOrigin: "0 0", transform: `scale(${s})` }}>
                    {askA > 0 && (
                      <div className="st-morph-c" style={{ width: CW, opacity: askA, filter: askA < 1 ? `blur(${2 * (1 - askA)}px)` : undefined }}>
                        <E3Ask t={t} m={MAIL} hl={hl} editAt={T.EDIT} />
                      </div>
                    )}
                    {editA > 0 && (
                      <div className="st-morph-c" style={{ width: CW, opacity: editA }}>
                        <E3Edit t={t} m={MAIL} sel={sel} gone={gone} cutW={eCut.w} caret={caret} focus={focus} checkAt={T.CHECK} />
                      </div>
                    )}
                    {copyA > 0 && (
                      <div className="st-morph-c" style={{ width: CW, opacity: copyA }}>
                        <E3Ask t={t} m={MAIL} note={NOTE} noteKey={NOTE_KEY} noteHl={noteHl} noteFade={hl2fade} cut={false}
                          hl={hlEdited} approveAt={T.SEND} />
                      </div>
                    )}
                    {sendA > 0 && (
                      <div className="st-morph-c" style={{ width: CW, opacity: sendA }}><E3Sending m={MAIL} /></div>
                    )}
                    {t >= T.DONE && doneOut > 0 && (
                      <div className="st-morph-c" style={{ width: CW, opacity: doneOut, filter: doneOut < 1 ? `blur(${2 * (1 - doneOut)}px)` : undefined }}>
                        <E3Done t={t} m={MAIL} tickAt={T.DONE + 160} groups={doneGroups} hlSent={at(t, T.HL_SENT, 650, EASE.inOut)} />
                      </div>
                    )}
                  </div>
                </div>
              </div>
            </div>
          )}

          <Cursor p={cur1} t={t} pressAt={[T.EDIT, T.CLICK_IN, T.CHECK]} opacity={cur1A} />
          <Cursor p={cur2} t={t} pressAt={[T.SEND]} opacity={cur2A} />
        </Camera>

        {/* the small logo, top left of the frame (top right is the voice label's), held on the frame as C6 */}
        {logoA > 0 && <Logo x={22} y={19} track="mail" style={{ transform: "scale(1.2)", transformOrigin: "0 0", opacity: logoA }} />}
        {chip > 0 && (
          <p className="st-when e3-when" style={{ opacity: chip, transform: `translateY(${-6 * (1 - chip)}px)` }}>{TODAY}</p>
        )}
      </div>

      <Captions t={t} cues={CUES} stage={stage} />
      <EndCard t={t} start={T.END} track="mail" line="No more writing up the meeting." />
      <VoiceNote stage={stage} />

      {sum.probe}
      {/* layout probe: every block in its final state, measured once */}
      <div ref={m.root} className="st-probe" aria-hidden="true" style={{ width: stage.uw }}>
        <div ref={m.mark("req")} style={{ width: COL }}><OwnMsg time="14:25"><Mention /> {REQUEST_TAIL}</OwnMsg></div>
        <div ref={m.mark("ask")} className="ac-card e3-float" style={{ width: CW }}>
          <E3Ask t={0} m={MAIL} refs={{ steps: m.mark("a_steps"), feet: m.mark("a_feet"), edit: m.mark("a_edit") }} />
        </div>
        <div ref={m.mark("edit")} className="ac-card e3-float" style={{ width: CW }}>
          <E3Edit t={0} m={MAIL} refs={{ cut: m.mark("e_cut"), field: m.mark("e_field"), check: m.mark("e_check") }} />
        </div>
        <div ref={m.mark("copy")} className="ac-card e3-float" style={{ width: CW }}>
          <E3Ask t={0} m={MAIL} note={NOTE} noteKey={NOTE_KEY} cut={false}
            refs={{ note: m.mark("c_note"), steps: m.mark("c_steps"), feet: m.mark("c_feet"), approve: m.mark("c_app"), acts: m.mark("c_acts") }} />
        </div>
        <div ref={m.mark("send")} className="ac-card e3-float" style={{ width: CW }}><E3Sending m={MAIL} /></div>
        <div ref={m.mark("done")} className="ac-card e3-float" style={{ width: CW }}><E3Done t={0} m={MAIL} /></div>
        <div ref={m.mark("pane")} className="e3-pane" style={{ width: PANE.w, height: PANE.h }}>
          <E3Read m={MAIL} who="R" color="var(--t-memory)" when="Wed 9 Dec, 14:26" fromRef={m.mark("p_from")} footRef={m.mark("p_foot")} />
        </div>
      </div>
    </>
  );
}

export const E3: ClipDef = {
  id: "E3",
  title: "The follow-up email after the meeting",
  track: "mail",
  formats: ["16x9"],
  duration: DURATION,
  audio: cuesOf(V, LINES),
  beats: [
    { at: 0, name: "Meeting chat: decisions saved, her request" },
    { at: T.CARD_IN, name: "Send this email? card slides in" },
    { at: T.LIFT, name: "Lift" },
    { at: T.CAM_B, name: "Camera: the draft" },
    { at: T.HL_DEC, name: "Markers: decided, next steps" },
    { at: T.CAM_C, name: "Camera: the buttons" },
    { at: T.EDIT, name: "Edit" },
    { at: T.CAM_D, name: "Camera: The email" },
    { at: T.DRAG, name: "Select , not confirmed yet" },
    { at: T.DEL, name: "Backspace" },
    { at: T.CHECK, name: "Check the new copy" },
    { at: T.CAM_F, name: "The new copy, exactly as sent" },
    { at: T.CAM_G, name: "Camera: Approve and send" },
    { at: T.SEND, name: "Approve and send" },
    { at: T.SENDING, name: "Sending…" },
    { at: T.DONE, name: "Handed to Outlook" },
    { at: T.HL_SENT, name: "Marker: Sent from Rachitaa's mailbox" },
    { at: T.MORPH, name: "Morph: Prince's inbox" },
    { at: T.HL_FROM, name: "Marker: from Rachitaa" },
    { at: T.HL_FOOT, name: "Marker: Written with Max" },
    { at: T.END, name: "End card" },
  ],
  sheet: [400, 2200, 4600, 6200, 8400, 10200, 11200, 13800, 16300, 19000, 22000, 25800],
  poster: 13800,
  Scene: E3Scene,
};
