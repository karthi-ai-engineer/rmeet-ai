// C1 · Answer with a source you can click · best-of · ~13 s (scripts v4, 10-video-scripts.md; viewer review 16).
// Ask in a channel; the answer comes first, with a source that opens the exact message.
// Texts: truth sheet 12 (1.1 answer + popover, 1.2 Working card, §2 status texts, §4 row C1). Answer words are
// "expected, AI words" from the script. Sample names per the script (Hannah, not Hannah Weiss).
//
// Viewer review 16: the answer must be there by ~3 s (a 6 s spinner is where people scroll away). So the Working card
// comes in already on its search step (the real card's first text "thinking…" is optional per truth §4 row C1; the
// clip starts a moment after the post) with the real small line "Step 1 of about 8", for 2.2 s only.
//
// Voice-over (research 19): Max narrates, first person (tools/make_voice.py, C1.audio.json); each caption is the short
// form of its line. "Ask me anything…" over the Working card · "You get the answer first," as it lands · "…with its
// source." as the popover opens · "One click…" with "click" on Open, "yourself" on the highlight · end line on the card.
// Silence while the viewer reads the popover (≈1.4 s) and Omar's post (2.5 s).
//
// Beats (ms):  0 question already posted · 400 Working card "searching" · 1300 camera frames the answer's place ·
// 2600 the card turns into the answer · 3300 cursor → [1] · 4350 popover opens from [1] · 4750 lift ·
// 7100 Open pressed · 7250 popover settles · 7500 the channel cross-fades to Omar's post (a calm swap: a fast
// scroll showed doubled, stepped text inside the motion blur) · 7950 camera frames it · 8750 highlight · 11250 end card.
import { useMemo, type CSSProperties } from "react";
import { Camera, camAt, camSpeed, unionBox, type Box, type Cam } from "../studio/camera";
import { Captions, type Cue } from "../studio/caption";
import { setMotion, type ClipDef } from "../studio/clip";
import { VoiceNote } from "../studio/subtitle";
import { cuesOf, type Line, type VoiceSet } from "../studio/voice";
import VOICE from "./C1.audio.json";
import { Cursor, cursorAt } from "../studio/cursor";
import { EndCard, sceneOut } from "../studio/endcard";
import { FORMATS, Logo, type FormatId } from "../studio/frame";
import { EASE, KIT, at, clamp, mix, sp } from "../studio/kit";
import { useMeasure } from "../studio/measure";
import {
  AnswerContent, AppWindow, Bubble, Cite, DayLine, Mention, Msg, SourcePopover, WIN, WorkingCard, defocus, feedBox,
  type Source, type WorkStep,
} from "../studio/ui";

// ---------------------------------------------------------------- timeline (ms)
const T = {
  WORK_IN: 400,
  CAM_C: 1300, ANSWER: 2600, CAP3: 2750,
  CUR_IN: 3250, CUR_GO: 3300, HOVER: 4200, POP: 4350,
  LIFT: 4750, CUR_GO2: 6300, PRESS: 7100, RESULT: 7250,
  JUMP: 7500, CAM_D: 7950, HL: 8750,
  END: 11250,
};
const DURATION = T.END + KIT.endCard.voiceHoldMs;   // end card: Max waves and says the end line; the line, the call to action

// ---------------------------------------------------------------- voice-over (C1.audio.json)
const V = VOICE as VoiceSet;
const LINES: Line[] = [
  { id: "ask", at: 300 },                        // "Ask me anything, right in your channel." (ends before the answer lands)
  { id: "answer", at: T.ANSWER + 150 },          // "You get the answer first,"
  { id: "source", at: T.POP + 100 },             // "with its source."  (the popover has just opened)
  { id: "check", at: T.PRESS - 400 },            // "One click, and you can check it yourself."  ("click" on Open)
  { id: "end", at: T.END + KIT.endCard.sayMs },  // "Max. Your AI teammate in Teams."
];
const AT = Object.fromEntries(LINES.map((l) => [l.id, l.at]));

// ---------------------------------------------------------------- words (truth sheet + script)
const QUESTION = "when does Northwind want their delivery?";
const STEPS: WorkStep[] = [
  { at: T.WORK_IN, doing: "searching “Northwind delivery”…", n: 1 },
];
const SOURCE: Source = {
  n: 1, icon: "💬",
  title: "Sales > Big accounts: thread started by Omar Haddad on 2026-11-24",
  quote: "Northwind's buyer is Hannah; she wants delivery by Wed 3 Feb 2027.",
  chips: ["Sales > Big accounts", "Tue 24 Nov 2026"],
  open: true,
};
// captions: the short form of each spoken line, in with its voice
const CUES: Cue[] = [
  { text: "Ask Max anything.", from: 200, to: AT.answer },
  { text: "The answer comes first…", from: AT.answer, to: AT.source },
  { text: "…with its source.", from: AT.source, to: AT.check },
  { text: "One click to check it yourself.", from: AT.check, to: T.END },
];

// ---------------------------------------------------------------- layout (units)
const FEED = feedBox(WIN);
const PADX = 22;                 // feed side padding
const COL = FEED.w - PADX * 2;   // content column
const BODY_X = PADX + 40;        // message body x (avatar 30 + gap 10)
const NAME_H = 20;               // name line 16 + bubble margin 4
const CARD_W = 436;              // Max's message box (Working card and answer: the same message)
const GAP = 12;
const BOTTOM = FEED.h - 12;      // feed bottom padding
const POP_W = 372;
const WIN_BOTTOM = WIN.y + WIN.h;

// The channel's posts (world data, simple names): e401 the Northwind order; e403 Omar's source; m704 / m705 the Harbor handover
// (Rachitaa's line without the city: no city names on screen).
const POSTS = {
  old: { who: "R" as const, name: "Rachitaa · 11:00", text: "Big one: Northwind wants 300 of the new laptop for their gaming lounges. Order NW-26-0418, we offered an 8% volume discount." },
  omar: { who: "O" as const, name: "Omar Haddad · 10:15", text: SOURCE.quote },
  rach: { who: "R" as const, name: "Rachitaa · 10:30", text: "From today I'm taking over Harbor University from Omar." },
  notes: { who: "O" as const, name: "Omar Haddad · 10:41", text: "Yes, thanks Rachitaa. All my notes on Harbor University are in the pipeline sheet." },
};

type K = "d0" | "old" | "d1" | "omar" | "d2" | "rach" | "notes" | "d3" | "q" | "slot";
const ORDER: K[] = ["d0", "old", "d1", "omar", "d2", "rach", "notes", "d3", "q", "slot"];

/** Tops (feed-local y) of every block, given the slot's presence, its box height and the scroll. */
function stack(h: Record<K, number>, presence: number, boxH: number, scroll: number) {
  const top = {} as Record<K, number>;
  let bottom = BOTTOM + scroll;
  for (let i = ORDER.length - 1; i >= 0; i--) {
    const k = ORDER[i];
    const hk = k === "slot" ? NAME_H + boxH : h[k];
    // the new message rises in with the stack (it sits just below the question, never on top of it)
    top[k] = bottom - hk + (k === "slot" ? (1 - presence) * (hk + GAP) : 0);
    bottom -= (hk + GAP) * (k === "slot" ? presence : 1);
  }
  return top;
}

const world = (x: number, y: number) => ({ x: FEED.x + x, y: FEED.y + y });

/** Focus timeline: which blocks are sharp. The others fade to soft over KIT.focus.ms. */
// (Omar's post turns sharp just before the swap, so nothing blurred moves)
const FOCUS: { at: number; sharp: string[]; ms?: number }[] = [
  { at: 0, sharp: ["q", "slot", "chrome"] },
  { at: T.ANSWER, sharp: ["slot"] },
  { at: T.JUMP - 100, sharp: ["d1", "omar", "chrome"], ms: 250 },
];
function soft(t: number, k: string): number {
  let f = FOCUS[0].sharp.includes(k) ? 0 : 1;
  for (let i = 1; i < FOCUS.length; i++) f = mix(f, FOCUS[i].sharp.includes(k) ? 0 : 1, at(t, FOCUS[i].at, FOCUS[i].ms ?? KIT.focus.ms, EASE.std));
  return f;
}

function C1Scene({ t, format }: { t: number; format: FormatId }) {
  const F = FORMATS[format];
  const stage = { uw: F.uw, uh: F.uh };
  const m = useMeasure();

  // ------------------------------------------------ measured sizes (once, after fonts load)
  const H: Record<K, number> = {
    d0: 30, d1: 30, d2: 30, d3: 30,
    old: m.get("old", { x: 0, y: 0, w: COL, h: 80 }).h,
    omar: m.get("omar", { x: 0, y: 0, w: COL, h: 80 }).h,
    rach: m.get("rach", { x: 0, y: 0, w: COL, h: 60 }).h,
    notes: m.get("notes", { x: 0, y: 0, w: COL, h: 60 }).h,
    q: m.get("q", { x: 0, y: 0, w: COL, h: 60 }).h,
    slot: 0,
  };
  const workH = m.get("work", { x: 0, y: 0, w: CARD_W, h: 64 }).h;
  const ansH = m.get("ans", { x: 0, y: 0, w: CARD_W, h: 84 }).h;
  const oBub = m.get("obub", { x: 0, y: 0, w: 400, h: 60 });
  const cite = m.get("cite", { x: 300, y: 10, w: 18, h: 18 });
  const popH = m.get("pop", { x: 0, y: 0, w: POP_W, h: 170 }).h;
  const openB = m.get("open", { x: 290, y: 130, w: 66, h: 30 });

  // ------------------------------------------------ fixed geometry derived from the layout (not from t)
  const g = useMemo(() => {
    const atC = stack(H, 1, ansH, 0);
    // scroll so Omar's post sits just above the middle of the feed
    const scroll = FEED.h * 0.46 - (atC.omar + H.omar / 2);
    const atD = stack(H, 1, ansH, scroll);
    const slotC: Box = { ...world(PADX, atC.slot), w: 40 + CARD_W, h: NAME_H + ansH };
    const ansC: Box = { ...world(BODY_X, atC.slot + NAME_H), w: CARD_W, h: ansH };
    const marker = { x: ansC.x + cite.x + cite.w / 2, y: ansC.y + cite.y + cite.h / 2 };
    const popLeft = clamp(FEED.x + 16, FEED.x + FEED.w - POP_W - 16, marker.x - POP_W * 0.42);
    const pop: Box = { x: popLeft, y: marker.y - cite.h / 2 - 8 - popH, w: POP_W, h: popH };
    const omarD: Box = { ...world(PADX - 8, atD.d1), w: 40 + oBub.w + 16, h: 30 + GAP + H.omar };
    const colX = FEED.x + PADX + (40 + CARD_W) / 2;
    /** a camera at zoom z whose frame shows the window's bottom edge at `edge` of the stage height, so the
     *  caption sits on the track colour below the window (look D) */
    const onEdge = (z: number, cx: number, edge = 0.855): Cam => ({ z, cx, cy: WIN_BOTTOM - (edge * stage.uh - stage.uh / 2) / z });

    // A: the channel, close enough to read; C: the Working card's place, with room above it for the popover
    // (the card becomes the answer there); D: after the jump, Omar's post under the channel's name.
    const camA = onEdge(1.05, 472);
    const popSlot = unionBox(pop, slotC);
    const camC = onEdge(1.32, popSlot.x + popSlot.w / 2);
    // D: the window's top edge at 7 % of the frame, Omar's post below the channel's name
    const zD = 1.6;
    const camD: Cam = { z: zD, cx: omarD.x + omarD.w / 2 + 6, cy: WIN.y + (0.5 - 0.07) * stage.uh / zD };

    // the lift: the popover rises to ~64 % of the frame width, a little towards the middle of the frame
    const liftS = clamp(1.04, 1.18, (KIT.lift.frameWidth * stage.uw) / (POP_W * camC.z));
    const popC = { x: pop.x + pop.w / 2, y: pop.y + pop.h / 2 };
    const liftDx = (camC.cx - popC.x) * 0.5;
    // and a little towards the middle of the free area above the caption
    const liftDy = 0.5 * (camC.cy + (0.45 - 0.5) * stage.uh / camC.z - popC.y) + KIT.lift.dy;
    const openLocal = { x: openB.x + openB.w * 0.52, y: openB.y + openB.h * 0.58 };
    const openLifted = {
      x: popC.x + (pop.x + openLocal.x - popC.x) * liftS + liftDx,
      y: popC.y + (pop.y + openLocal.y - popC.y) * liftS + liftDy,
    };
    return { atC, atD, scroll, ansC, marker, pop, popC, camA, camC, camD, liftS, liftDx, liftDy, openLifted };
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [m.ready, format]);

  // ------------------------------------------------ the camera
  const shots = [
    { at: T.CAM_C, cam: g.camC, s: { vd: 0.8, bounce: 0 } },
    { at: T.CAM_D, cam: g.camD },
  ];
  const cam: Cam = camAt(t, g.camA, shots);
  setMotion((tt) => camSpeed(tt, g.camA, shots, stage));

  // ------------------------------------------------ the feed at time t
  const pIn = sp(t, T.WORK_IN, KIT.cardIn.spring);
  const pM = at(t, T.ANSWER, KIT.morph.ms, EASE.decel);
  const boxH = mix(workH, ansH, pM);
  // the jump: the channel as it was fades out rising a little, the channel at Omar's post fades in from below
  // (a cross-fade with a short slide; the window, its bars and the camera stay still meanwhile)
  const outA = at(t, T.JUMP, 220, EASE.std);
  const inB = at(t, T.JUMP + 120, 380, EASE.out);
  const topA = stack(H, pIn, boxH, 0);
  const topB = stack(H, pIn, boxH, g.scroll);
  let top = topA;
  // Blocks are placed with a transform, not "top": Blink snaps layout positions to whole CSS pixels, which the
  // camera zoom turns into 3-4 px jumps (text stepped and doubled under motion blur while the feed scrolled).
  const ty = (k: K, more = "") => `translateY(${top[k]}px)${more ? " " + more : ""}`;
  const blk = (k: K, extra?: CSSProperties, more = ""): CSSProperties => ({
    position: "absolute", left: PADX, top: 0, width: COL, ...defocus(soft(t, k), cam.z), ...extra, transform: ty(k, more),
  });

  // Max's message: card.in, then the Working card turns into the answer (same message, box morphs)
  const inA = at(t, T.WORK_IN, KIT.cardIn.fadeMs);
  const workOut = 1 - at(t, T.ANSWER, 150, EASE.std);
  const ansIn = at(t, T.ANSWER + 140, 300, EASE.out);
  const aiIn = at(t, T.ANSWER + 195, 300, EASE.out);
  const shadow = `0 ${mix(10, 1, pM)}px ${mix(26, 2, pM)}px ${mix(-16, 0, pM)}px rgb(20 22 27 / ${mix(0.4, 0.07, pM)})`;

  // hover on [1], popover open / close, lift
  const hot = at(t, T.HOVER, 150) * (1 - at(t, T.RESULT, 200, EASE.std));
  const popOpen = at(t, T.POP, KIT.menu.openMs, EASE.out);
  const popA = popOpen * (1 - at(t, T.RESULT + 60, 220, EASE.std));
  const up = sp(t, T.LIFT, KIT.lift.up);
  const down = sp(t, T.RESULT, KIT.lift.settle);
  const lift = up * (1 - down);
  const shadowA = at(t, T.LIFT, KIT.lift.shadowMs) * (1 - at(t, T.RESULT, 200, EASE.std));
  const bg = at(t, T.LIFT + KIT.lift.bgDelayMs, KIT.lift.bgMs) * (1 - at(t, T.RESULT, 250, EASE.std));   // clear before the jump
  const rx = KIT.lift.tiltRest * lift + (KIT.lift.tiltFrom - KIT.lift.tiltRest) * Math.sin(Math.PI * clamp(0, 1, up)) * (1 - down);
  const originX = g.marker.x - g.pop.x;

  // highlight on Omar's post after the jump
  const hl = at(t, T.HL, KIT.highlight.inMs, EASE.out);

  // cursor: to [1] (hover opens the popover), then to Open on the lifted popover, click, hide
  const curStart = { x: g.marker.x + 150, y: g.marker.y + 92 };
  const cur = cursorAt(t, curStart, [
    { at: T.CUR_GO, dur: 650, to: { x: g.marker.x + 1, y: g.marker.y + 2 } },
    { at: T.CUR_GO2, dur: 550, to: g.openLifted },
  ]);
  const curA = at(t, T.CUR_IN, KIT.cursor.fadeMs) * (1 - at(t, T.PRESS + 300, 200, EASE.std));

  const qSoft = defocus(soft(t, "q"), cam.z);
  const slotSoft = defocus(soft(t, "slot"), cam.z);
  /** The channel's blocks at the given tops (the cross-fade draws it twice). */
  const feed = (tops: Record<K, number>, after: boolean) => {
    top = tops;
    return (
      <>
              {/* highlight behind Omar's post */}
              {after && <span className="st-hl" style={{
                left: PADX - 10, top: -7, width: 40 + oBub.w + 22, height: H.omar + 13,
                background: `rgb(47 91 234 / ${KIT.highlight.alpha})`, opacity: hl > 0 ? 1 : 0, transform: ty("omar", `scaleX(${hl})`),
              }} />}
              <div style={blk("d0")}><DayLine>Mon 16 Nov 2026</DayLine></div>
              <div style={blk("old")}><Msg who={POSTS.old.who} name={POSTS.old.name}><Bubble>{POSTS.old.text}</Bubble></Msg></div>
              <div style={blk("d1")}><DayLine>Tue 24 Nov 2026</DayLine></div>
              <div style={blk("omar")}><Msg who={POSTS.omar.who} name={POSTS.omar.name}><Bubble>{POSTS.omar.text}</Bubble></Msg></div>
              <div style={blk("d2")}><DayLine>Fri 4 Dec 2026</DayLine></div>
              <div style={blk("rach")}><Msg who={POSTS.rach.who} name={POSTS.rach.name}><Bubble>{POSTS.rach.text}</Bubble></Msg></div>
              <div style={blk("notes")}><Msg who={POSTS.notes.who} name={POSTS.notes.name}><Bubble>{POSTS.notes.text}</Bubble></Msg></div>
              <div style={blk("d3")}><DayLine>Today</DayLine></div>
              <div style={blk("q", qSoft)}>
                <Msg who="R" name="Rachitaa · 10:02"><Bubble><Mention /> {QUESTION}</Bubble></Msg>
              </div>
              {t >= T.WORK_IN && (
                <div style={blk("slot", {
                  opacity: inA * Number(slotSoft?.opacity ?? 1),
                  transformOrigin: "0 100%",
                }, `translateY(${KIT.cardIn.dy * (1 - pIn)}px) scale(${mix(KIT.cardIn.scaleFrom, 1, pIn)})`)}>
                  <Msg who="M" name="Max · 10:02">
                    <div style={{ position: "relative", marginTop: 4, width: CARD_W, height: boxH }}>
                      <div className="st-morph" style={{ width: CARD_W, height: boxH, borderRadius: mix(16, 14, pM), boxShadow: shadow }} />
                      {workOut > 0 && (
                        <div className="st-morph-c" style={{ width: CARD_W, opacity: workOut, filter: workOut < 1 ? `blur(${2 * (1 - workOut)}px)` : undefined }}>
                          <WorkingCard t={t} steps={STEPS} />
                        </div>
                      )}
                      {ansIn > 0 && (
                        <div className="st-morph-c" style={{ width: CARD_W }}>
                          <AnswerContent
                            textStyle={{ opacity: ansIn, transform: `translateY(${4 * (1 - ansIn)}px)` }}
                            aiStyle={{ opacity: aiIn, transform: `translateY(${4 * (1 - aiIn)}px)` }}>
                            Northwind wants delivery by <b>Wed 3 Feb 2027</b> <Cite n={1} hot={hot} />. Their buyer, Hannah, asked for it.
                          </AnswerContent>
                        </div>
                      )}
                    </div>
                  </Msg>
                </div>
              )}
      </>
    );
  };
  return (
    <>
      <div className="st-abs" style={{ width: stage.uw, height: stage.uh, ...sceneOut(t, T.END) }}>
        <Camera cam={cam} stage={stage}>
          {/* app layer: blurred and pushed back while the popover is lifted */}
          <div className="st-abs" style={{
            width: stage.uw, height: stage.uh,
            filter: bg > 0.001 ? `blur(${(KIT.lift.bgBlurPx * bg) / cam.z}px)` : undefined,
            transform: bg > 0.001 ? `scale(${1 - (1 - KIT.lift.bgScale) * bg})` : undefined,
            transformOrigin: `${g.popC.x}px ${g.popC.y}px`,
          }}>
            <AppWindow team="Sales" title="Big accounts" chrome={soft(t, "chrome")} z={cam.z}>
              {outA < 1 && <div className="st-abs" style={{ width: FEED.w, height: FEED.h, opacity: 1 - outA, transform: `translateY(${-14 * outA}px)` }}>{feed(topA, false)}</div>}
              {inB > 0 && <div className="st-abs" style={{ width: FEED.w, height: FEED.h, opacity: inB, transform: `translateY(${14 * (1 - inB)}px)` }}>{feed(topB, true)}</div>}
            </AppWindow>
            <Logo x={24} y={23} track="answers" />
          </div>
          {/* dim behind the lifted popover */}
          {bg > 0.001 && <div className="st-abs" style={{ left: -2000, top: -2000, width: 5000, height: 5000, background: "var(--ink)", opacity: KIT.lift.bgDim * bg }} />}
          {/* the popover: opens from [1], then lifts */}
          {popA > 0 && (
            <div className="st-abs" style={{
              left: g.pop.x, top: g.pop.y, width: POP_W, height: g.pop.h, zIndex: 5,
              transformOrigin: `${POP_W / 2}px ${g.pop.h / 2}px`,
              transform: `translate(${g.liftDx * lift}px, ${g.liftDy * lift}px) scale(${mix(1, g.liftS, lift)})`,
            }}>
              <div style={{
                position: "absolute", inset: 0, opacity: popA,
                transformOrigin: `${originX}px ${g.pop.h + 8}px`,
                transform: `perspective(${KIT.lift.perspective}px) rotateX(${rx}deg) scale(${mix(KIT.menu.scaleFrom, 1, popOpen)})`,
              }}>
                <div className="st-lift-shadow" style={{ opacity: shadowA }} />
                <SourcePopover t={t} src={SOURCE} pressOpen={T.PRESS} />
              </div>
            </div>
          )}
          <Cursor p={cur} t={t} pressAt={[T.PRESS]} opacity={curA} />
        </Camera>
      </div>

      <Captions t={t} cues={CUES} stage={stage} />
      <EndCard t={t} start={T.END} track="answers" line="Answers you can check." say={{ at: AT.end, file: V.end }} />
      <VoiceNote stage={stage} />

      {/* layout probe: the same blocks in their final states, measured once */}
      <div ref={m.root} className="st-probe" aria-hidden="true" style={{ width: COL }}>
        <div ref={m.mark("old")} style={{ width: COL }}><Msg who={POSTS.old.who} name={POSTS.old.name}><Bubble>{POSTS.old.text}</Bubble></Msg></div>
        <div ref={m.mark("omar")} style={{ width: COL }}>
          <Msg who={POSTS.omar.who} name={POSTS.omar.name}><Bubble innerRef={m.mark("obub")}>{POSTS.omar.text}</Bubble></Msg>
        </div>
        <div ref={m.mark("rach")} style={{ width: COL }}><Msg who={POSTS.rach.who} name={POSTS.rach.name}><Bubble>{POSTS.rach.text}</Bubble></Msg></div>
        <div ref={m.mark("notes")} style={{ width: COL }}><Msg who={POSTS.notes.who} name={POSTS.notes.name}><Bubble>{POSTS.notes.text}</Bubble></Msg></div>
        <div ref={m.mark("q")} style={{ width: COL }}>
          <Msg who="R" name="Rachitaa · 10:02"><Bubble><Mention /> {QUESTION}</Bubble></Msg>
        </div>
        <div ref={m.mark("work")} style={{ width: CARD_W }}><WorkingCard t={T.WORK_IN + 500} steps={STEPS} /></div>
        <div ref={m.mark("ans")} style={{ width: CARD_W }}>
          <AnswerContent>Northwind wants delivery by <b>Wed 3 Feb 2027</b> <Cite n={1} innerRef={m.mark("cite")} />. Their buyer, Hannah, asked for it.</AnswerContent>
        </div>
        <div ref={m.mark("pop")} style={{ width: POP_W }}><SourcePopover t={0} src={SOURCE} openRef={m.mark("open")} style={{ position: "relative" }} /></div>
      </div>
    </>
  );
}

export const C1: ClipDef = {
  id: "C1",
  title: "Answer with a source you can click",
  track: "answers",
  formats: ["16x9"],
  duration: DURATION,
  beats: [
    { at: 0, name: "Question already posted" },
    { at: T.WORK_IN, name: "Working card: searching" },
    { at: T.CAM_C, name: "Camera: answer" },
    { at: T.ANSWER, name: "Card turns into the answer" },
    { at: T.CUR_GO, name: "Cursor to [1]" },
    { at: T.POP, name: "Popover opens" },
    { at: T.LIFT, name: "Lift" },
    { at: T.PRESS, name: "Open" },
    { at: T.JUMP, name: "Swap to Omar's post" },
    { at: T.CAM_D, name: "Camera: Omar's post" },
    { at: T.HL, name: "Highlight" },
    { at: T.END, name: "End card" },
  ],
  sheet: [0, 900, 1900, 3000, 4000, 4600, 5600, 6800, 7600, 9200, 10500, 13000],
  poster: 6000,
  audio: cuesOf(V, LINES),
  Scene: C1Scene,
};
