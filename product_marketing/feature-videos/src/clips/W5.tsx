// W5 · Monday: the week at a glance · library · Keeps work moving (scripts v4, 10-video-scripts.md).
// Every Monday at 09:00 Max posts one card in the team's channel: what was decided, what got done, what is late and
// what is coming up. Task lines carry the task, its plan and its date, never a person's name.
//
// Truth (12-truth-sheet 1.10, §4 row W5), checked in the code (read only):
// - max/agent/sweeps.py post_digests / _home / digest_card: posted Mon 09:00 team time ([digest] day / time in
//   limits.toml, settings) in the team channel where the newest plan was made (Product Planning › New models, W1's
//   plan); only from the team's channels whose members include everyone in that channel. No AI: built by code.
// - max/teams/plan_cards.py digest(): title "🗓️ Weekly digest · {team}" (bold), small subtle "{week} · {count}", then
//   one block per section WITH lines ("{icon} **{title}**" + "- {line}" rows); an empty section (here ⚠️ Late) is left
//   out, its count stays ("0 late": all four counts always shown). No buttons.
// - max/plans/digest.py: count "1 decided · 1 done · 0 late · 3 coming up" (meetings count as coming up); decision
//   "{what} · {Wed 9 Dec}"; done "{task} ({plan})"; coming "{task} ({plan}) · due {Thu 17 Dec}", tasks by due date,
//   THEN the meetings "🗓️ **{subject}** · {Tue 15 Dec} {15:00}" (only if everyone in the channel is invited). No names.
// - Links: a decision typed in a channel links to its message, a task to its plan card (sweeps.py _decision_link /
//   _plan_link): "[title](link)" replaces the bold, so those titles are drawn in the link colour; the meeting stays bold.
//   A markdown "- " row shows as a list item (Teams; the simulator's RenderedCard draws "• ").
//
// Story (W1 → W4 → W5 → W3): plan "Launch to-dos" (Wed 9 Dec): Send Northwind the new launch date (done Wed 9 Dec, W1),
// Finish the launch post (Thu 17 Dec), Sign off the launch deck (Fri 18 Dec); the decision typed in New models on
// Wed 9 Dec 15:10 (W4: her post and Max's reply are the channel's last messages, pushed up as the digest arrives);
// the team's "Planning monthly review", Tue 15 Dec 15:00 (world/facts.yaml).
//
// Changes from the script, with reasons:
// - "Coming up" lists the two tasks first, then the meeting: the code adds meetings after the tasks.
// - Titles in the link colour, not bold, and "0 late" not bold: that is how the code writes them (see above).
// - Opens on the channel, the card arrives at 0.35 s (card.in, beat 1) under a chip "Mon 14 Dec, 09:00" (when it comes).
// - One closer shot on the whole card (z 1.36, every line readable), the focus moves inside it instead of two zooms: at
//   1.8-2× a 62-character line would not fit the frame, and the window's left edge stays right of the logo.
// - 20.6 s, not 12 s: reading holds for the card (viewer review 16) and room for four narrated lines.
//
// Narration (tools/make_voice.py, W5.audio.json), first person, one per beat; the captions are their short form and
// start at the same T.SAY*; the end card is silent. Line 4 is plain words (seventh review: no slang):
//   T.SAY1  "Every Monday morning, I post your team's week at a glance."   (the card arrives, whole window)
//   T.SAY2  "What was decided, and what got done."                         (camera on the card, top part in focus)
//   T.SAY3  "And what's coming up: tasks and meetings."                    (focus moves to Coming up)
//   T.SAY4  "Just tasks and dates. Nobody is called out."                  (the sweep on a task line, T.HL)
// Silence: reading holds after lines 2 and 3, and the calm payoff (the whole card, all sharp) from T.SHARP to the end.
//
// Beats (ms): 0 New models, Wednesday's last messages, chip "Mon 14 Dec, 09:00" · 350 the digest arrives (card.in, its
// parts stagger), the thread moves up · 4000 camera in on the card (settles ≈ 4650) · 5400 the rest softly blurred,
// Decided and Done in focus · 8500 focus moves to Coming up · 12900 sweep on "Sign off the launch deck … due Fri 18 Dec"
// · 15500 all sharp · 15700 slow push in (calm payoff) · 18000 end card (silent).
import { useMemo, type CSSProperties, type ReactNode } from "react";
import { Camera, camAt, camSpeed, type Cam, type Shot } from "../studio/camera";
import { Captions, type Cue } from "../studio/caption";
import { setMotion, type ClipDef } from "../studio/clip";
import { VoiceNote } from "../studio/subtitle";
import { cuesOf, type Line, type VoiceSet } from "../studio/voice";
import VOICE from "./W5.audio.json";
import { EndCard, sceneOut } from "../studio/endcard";
import { FORMATS, Logo, type FormatId } from "../studio/frame";
import { EASE, KIT, at, enter, mix, sp } from "../studio/kit";
import { useMeasure } from "../studio/measure";
import { AnswerContent, AppWindow, Avatar, Bubble, DayLine, Mention, Msg, defocus, feedBox } from "../studio/ui";
import { Emoji } from "../studio/ui/plan-parts";
import { DigestHl, DigestLink, WeeklyDigestCard, type DigestSection } from "../studio/ui/w5-digest";
import "./W5.css";

// ---------------------------------------------------------------- timeline (ms)
const T = {
  SAY1: 300,                 // line 1 / caption 1 (whole window)
  DIG: 350,                  // the digest arrives (card.in); "Today" with it; the thread above moves up
  CAP1_OUT: 3850,            // caption 1 leaves before the camera moves
  CAM_CARD: 4000,            // camera in on the card (settles ≈ 4650)
  SAY2: 4850,                // line 2 / caption 2: Decided and Done
  SOFT: 4750,                // the rest softly blurred (after the camera has arrived)
  FOCUS_C: 8500,             // focus moves to Coming up (no camera move)
  SAY3: 8700,                // line 3 / caption 3
  SAY4: 12200,               // line 4 / caption 4
  HL: 12900, HL_OUT: 15200,  // sweep on one task line (no name in it)
  SHARP: 15500,              // every part of the card sharp again (before the camera moves)
  CAM_END: 15700,            // a slow push in: the calm payoff
  END: 18000,
};
const DURATION = T.END + KIT.endCard.holdMs;     // the end card is silent (Karthi, 10 Dec 2026)

// ---------------------------------------------------------------- voice-over (W5.audio.json); captions start with their line
const V = VOICE as VoiceSet;
const LINES: Line[] = [
  { id: "say1", at: T.SAY1 },   // "Every Monday morning, I post your team's week at a glance."
  { id: "say2", at: T.SAY2 },   // "What was decided, and what got done."
  { id: "say3", at: T.SAY3 },   // "And what's coming up: tasks and meetings."
  { id: "say4", at: T.SAY4 },   // "Just tasks and dates. Nobody is called out."  (the sweep on a task line, T.HL)
];

// ---------------------------------------------------------------- words (code texts, truth sheet 1.10)
const TEAM = "Product Planning";
const TITLE = `Weekly digest · ${TEAM}`;
const SUB = "week of Mon 14 Dec · 1 decided · 1 done · 0 late · 3 coming up";
const PLAN = "Launch to-dos";
// the channel's last messages (W4, Wed 9 Dec 15:10): her typed decision and Max's reply (expected, AI words)
const POST = "we decided: the launch post goes out one week before launch";
const RECORDED = <><Emoji>📌</Emoji> Recorded as a decision: the launch post goes out one week before launch (said by Rachitaa, Wed 09 Dec 2026).</>;

const sections = (hl = 0, hlA = 1): DigestSection[] => [
  { icon: "📌", title: "Decided", lines: [<><DigestLink>the launch post goes out one week before launch</DigestLink> · Wed 9 Dec</>] },
  { icon: "✅", title: "Done", lines: [<><DigestLink>Send Northwind the new launch date</DigestLink> ({PLAN})</>] },
  { icon: "📅", title: "Coming up", lines: [
    <><DigestLink>Finish the launch post</DigestLink> ({PLAN}) · due Thu 17 Dec</>,
    <DigestHl p={hl} a={hlA}><DigestLink>Sign off the launch deck</DigestLink> ({PLAN}) · due Fri 18 Dec</DigestHl>,
    <><Emoji>🗓️</Emoji> <b>Planning monthly review</b> · Tue 15 Dec 15:00</>,
  ] },
];

// captions: the short form of each spoken line, in with its voice; each leaves with its screen
const CUES: Cue[] = [
  { text: "Every Monday: your team’s week at a glance.", from: 150, to: T.CAP1_OUT },
  { text: "What was decided, and what got done.", from: T.SAY2, to: T.SAY3 },
  { text: "And what’s coming up: tasks and meetings.", from: T.SAY3, to: T.SAY4 },
  { text: "Just tasks and dates. Nobody is called out.", from: T.SAY4, to: T.END },
];

// ---------------------------------------------------------------- layout (units)
// A window a little narrower than look D's (as W2, W4): the logo and the chip sit on the green above its top-left
// corner in the wide shot, and the close shot keeps its left edge right of the logo.
const WIN5 = { x: 150, y: 40, w: 660, h: 440, rail: 58, top: 48, composer: 56, pad: 22 };
const FEED = feedBox(WIN5);
const PADX = 22;
const COL = FEED.w - PADX * 2;
const BODY_X = 40;               // message body x inside a block (avatar 30 + gap 10)
const NAME_H = 20;               // name line 16 + card margin 4
const CARD_W = 452;              // the digest: its longest line (the decision) fits on one line
const GAP = 12;
const BOTTOM = FEED.h - 12;
const ZOOM_LEFT = WIN5.x - 62;   // the close shots' left edge (world): the logo (frame x 12-75) stays on the green

type KB = "d0" | "post" | "reply" | "d1" | "dig";
const ORDER: KB[] = ["d0", "post", "reply", "d1", "dig"];

/** Feed-local tops (bottom-anchored, as a channel sits at its newest post). `pres` 0..1 = a post rising in from
 *  below; the list above shifts up on the same spring. */
function stack(h: Record<KB, number>, pres: Record<KB, number>) {
  const top = {} as Record<KB, number>;
  let bottom = BOTTOM;
  for (let i = ORDER.length - 1; i >= 0; i--) {
    const k = ORDER[i];
    top[k] = bottom - h[k] + (1 - pres[k]) * (h[k] + GAP);
    bottom -= (h[k] + GAP) * pres[k];
  }
  return top;
}

/** Focus (the rest softly blurred). Parts turn soft only after the camera has arrived, and every part of the card is
 *  sharp again before it moves. Keys: chrome (rail, top bar, composer), day, name (Max · 09:00), head, sec0 Decided,
 *  sec1 Done, sec2 Coming up. */
const FOCUS: { at: number; to: 0 | 1; keys: string[] }[] = [
  { at: T.SOFT, to: 1, keys: ["chrome", "day", "name", "sec2"] },
  { at: T.FOCUS_C, to: 1, keys: ["head", "sec0", "sec1"] },
  { at: T.FOCUS_C, to: 0, keys: ["sec2"] },
  { at: T.SHARP, to: 0, keys: ["name", "head", "sec0", "sec1"] },
];
function soft(t: number, k: string): number {
  let f = 0;
  for (const e of FOCUS) if (e.keys.includes(k)) f = mix(f, e.to, at(t, e.at, KIT.focus.ms, EASE.std));
  return f;
}

/** Two styles on one element: opacities multiply, the rest is merged. */
function both(a: CSSProperties | undefined, b: CSSProperties | undefined): CSSProperties | undefined {
  if (!a) return b;
  if (!b) return a;
  return { ...a, ...b, opacity: Number(a.opacity ?? 1) * Number(b.opacity ?? 1) };
}

const Composer = ({ text }: { text: string }) => <div className="st-compose-box"><span className="st-ph">{text}</span></div>;
const MaxBubble = ({ children }: { children: ReactNode }) => <div className="w5-bub">{children}</div>;

// ---------------------------------------------------------------- the scene
function W5Scene({ t, format }: { t: number; format: FormatId }) {
  const F = FORMATS[format];
  const stage = { uw: F.uw, uh: F.uh };
  const m = useMeasure();

  // ------------------------------------------------ measured sizes (once, after fonts load)
  const postH = m.get("post", { x: 0, y: 0, w: COL, h: 62 }).h;
  const replyH = m.get("reply", { x: 0, y: 0, w: COL, h: 104 }).h;
  const digH = m.get("dig", { x: 0, y: 0, w: COL, h: 280 }).h;
  const hB: Record<KB, number> = { d0: 30, post: postH, reply: replyH, d1: 30, dig: digH };

  // ------------------------------------------------ fixed geometry (not from t)
  const g = useMemo(() => {
    // the whole window: top edge at 8 % of the frame, bottom edge at 85.5 % (the caption sits on the green below it)
    const onEdge = (z: number): Cam => ({ z, cx: WIN5.x + WIN5.w / 2, cy: WIN5.y + WIN5.h - (0.855 * stage.uh - stage.uh / 2) / z });
    const zW = ((0.855 - 0.08) * stage.uh) / WIN5.h;
    // the digest's block when it has arrived (world): name line top, bottom of the card
    const digTop = FEED.y + BOTTOM - digH;
    // close shot: left edge fixed (logo on the green); the card's block from just under the corner label to just above
    // the caption, its middle at the middle of that band
    const close = (z: number): Cam => {
      const band = { top: 56, bottom: 444 };          // (the top bar's lower edge just out of the shot)
      const mid = (band.top + band.bottom) / 2;
      return { z, cx: ZOOM_LEFT + stage.uw / 2 / z, cy: digTop + digH / 2 + (stage.uh / 2 - mid) / z };
    };
    return { camW0: onEdge(zW * 0.975), camW: onEdge(zW), camCard: close(1.36), camEnd: close(1.4) };
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [m.ready, format]);

  // ------------------------------------------------ camera
  const shots: Shot[] = [
    { at: 0, cam: g.camW, s: { vd: 3.2, bounce: 0 } },          // a slow drift in on the whole window
    { at: T.CAM_CARD, cam: g.camCard },
    { at: T.CAM_END, cam: g.camEnd, s: { vd: 2.6, bounce: 0 } }, // slow: a held shot that breathes in
  ];
  const cam: Cam = camAt(t, g.camW0, shots);
  setMotion((tt) => camSpeed(tt, g.camW0, shots, stage));

  // ------------------------------------------------ the channel at t
  const mi = KIT.messageIn, ci = KIT.cardIn;
  const pDay = sp(t, T.DIG, mi.spring), dayA = at(t, T.DIG, mi.fadeMs, EASE.out);
  const pDig = sp(t, T.DIG, ci.spring), digA = at(t, T.DIG, ci.fadeMs, EASE.out);
  const top = stack(hB, { d0: 1, post: 1, reply: 1, d1: pDay, dig: pDig });

  const fs = (k: string) => defocus(soft(t, k), cam.z);
  // the card's parts: card.in's inner groups (stagger 55 ms, max 4) + soft focus
  const parts = ["head", "sec0", "sec1", "sec2"].map((k, i) => both(t < T.DIG + 1000 ? enter(t, T.DIG + 60 + ci.staggerMs * i) : undefined, fs(k)));

  const hl = at(t, T.HL, 700, EASE.inOut), hlA = 1 - at(t, T.HL_OUT, KIT.highlight.outMs, EASE.std);

  const blk = (k: KB, extra?: CSSProperties, more = ""): CSSProperties => ({
    position: "absolute", left: PADX, top: 0, width: COL, ...extra, transform: `translateY(${top[k]}px)${more ? " " + more : ""}`,
  });
  const rise = (p: number, dy: number, s0: number) => `translateY(${dy * (1 - p)}px) scale(${mix(s0, 1, p)})`;

  // the corner chip: when this happens; on the wide shot only (zoomed in it would sit on the window)
  const chip = at(t, 150, 300, EASE.decel) * (1 - at(t, T.CAM_CARD, 250, EASE.std));

  return (
    <>
      <div className="st-abs" style={{ width: stage.uw, height: stage.uh, ...sceneOut(t, T.END) }}>
        <Camera cam={cam} stage={stage}>
          <AppWindow team={TEAM} title="New models" tabs={["Posts", "Files", "Plans"]} win={WIN5} z={cam.z}
            chrome={soft(t, "chrome")} composer={<Composer text="Start a post" />}>
            {top.d0 + 30 > -4 && <div style={blk("d0")}><DayLine>Wednesday</DayLine></div>}
            {top.post + postH > -4 && <div style={blk("post")}><Msg who="R" name="Rachitaa · 15:10"><Bubble><Mention /> {POST}</Bubble></Msg></div>}
            {top.reply + replyH > -4 && (
              <div style={blk("reply")}><Msg who="M" name="Max · 15:10"><MaxBubble><AnswerContent>{RECORDED}</AnswerContent></MaxBubble></Msg></div>
            )}
            {/* "Today" fades out in the close shot: its rule would run under the corner label */}
            {t >= T.DIG && <div style={blk("d1", both({ opacity: dayA * (1 - soft(t, "day")) }, fs("day")))}><DayLine>Today</DayLine></div>}
            {t >= T.DIG && (
              <div style={blk("dig", { opacity: digA, transformOrigin: "0 100%" }, rise(pDig, ci.dy, ci.scaleFrom))}>
                {/* Msg's row, drawn here so the avatar and name can be soft while the card is in focus */}
                <div className="cb-msg">
                  <div style={{ flex: "none", ...fs("name") }}><Avatar who="M" /></div>
                  <div className="st-msg-body">
                    <p className="cb-who" style={fs("name")}>Max · 09:00</p>
                    <div style={{ paddingTop: 4 }}>
                      <WeeklyDigestCard width={CARD_W} title={TITLE} sub={SUB} sections={sections(hl, hlA)} styles={parts} />
                    </div>
                  </div>
                </div>
              </div>
            )}
          </AppWindow>
        </Camera>

        {/* the small logo, top left of the frame (top right is the voice label's), held on the stage: the close shots
            keep the window's left edge right of it */}
        <Logo x={12} y={14} track="follow" />
        {chip > 0 && (
          <p className="st-when w5-when" style={{ opacity: chip, transform: `translateY(${-6 * (1 - chip)}px)` }}>Mon 14 Dec, 09:00</p>
        )}
      </div>

      <Captions t={t} cues={CUES} stage={stage} />
      <EndCard t={t} start={T.END} track="follow" line="Start every week knowing where things stand." />
      <VoiceNote stage={stage} />

      {/* layout probe: the blocks in their final states, measured once */}
      <div ref={m.root} className="st-probe" aria-hidden="true" style={{ width: COL }}>
        <div ref={m.mark("post")} style={{ width: COL }}><Msg who="R" name="Rachitaa · 15:10"><Bubble><Mention /> {POST}</Bubble></Msg></div>
        <div ref={m.mark("reply")} style={{ width: COL }}>
          <Msg who="M" name="Max · 15:10"><MaxBubble><AnswerContent>{RECORDED}</AnswerContent></MaxBubble></Msg>
        </div>
        <div ref={m.mark("dig")} style={{ width: COL }}>
          <Msg who="M" name="Max · 09:00">
            <div style={{ paddingTop: 4 }}><WeeklyDigestCard width={CARD_W} title={TITLE} sub={SUB} sections={sections()} /></div>
          </Msg>
        </div>
      </div>
    </>
  );
}

export const W5: ClipDef = {
  id: "W5",
  title: "Monday: the week at a glance",
  track: "follow",
  formats: ["16x9"],
  duration: DURATION,
  audio: cuesOf(V, LINES),
  beats: [
    { at: 0, name: "New models, Monday 09:00" },
    { at: T.DIG, name: "The weekly digest arrives" },
    { at: T.CAM_CARD, name: "Camera: the card" },
    { at: T.SOFT, name: "Focus: Decided and Done" },
    { at: T.FOCUS_C, name: "Focus: Coming up" },
    { at: T.HL, name: "Sweep: a task line, no name" },
    { at: T.SHARP, name: "All sharp" },
    { at: T.CAM_END, name: "Slow push (calm payoff)" },
    { at: T.END, name: "End card" },
  ],
  sheet: [0, 600, 1500, 3000, 5500, 7500, 9500, 11500, 13600, 15000, 17200, 19600],
  poster: 17200,
  Scene: W5Scene,
};
