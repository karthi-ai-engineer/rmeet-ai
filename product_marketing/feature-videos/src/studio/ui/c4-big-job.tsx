// C4's cards, the "big job" family (truth sheet 1.2, 1.3; max/teams/cards.py working(), continue_card(), continued()):
// the Working card that keeps its words when only the step number moves, the Continue card ("⚠️ This is bigger than
// expected") and the "Continued by …" line. Only the content: the clip draws the box, so one message can change
// height between states. Built from the shared parts (Spinner, Swap, Roll, Btn, the approval-card kit); nothing here
// animates on its own. Prefix: c4-
import type { CSSProperties, ReactNode, Ref } from "react";
import { Btn } from "./card";
import { Roll, Spinner, Swap, type WorkStep } from "./status";
import { AcActions, AcFoot, AcHead, AcHl } from "./approval-card";
import "./c4-big-job.css";

/** A press time and a hover amount (0..1) for one button. */
export interface BtnState { at?: number; hover?: number; innerRef?: Ref<HTMLSpanElement> }

const hoverBg = (h = 0, primary = false): CSSProperties | undefined =>
  h > 0.001 && !primary ? { background: `rgb(20 22 27 / ${0.07 * h})` } : undefined;

/** "Working on it: {doing}" + small "Step {n} of about {of}" + Stop (cards.py working()). The words swap only when
 *  they change; a new step with the same words only rolls the number. */
export function BigJobWorking({ t, steps, of = 8, stop = {}, head, style }: {
  t: number; steps: WorkStep[]; of?: number; stop?: BtnState; head?: ReactNode; style?: CSSProperties;
}) {
  let i = 0;
  for (let k = 0; k < steps.length; k++) if (t >= steps[k].at) i = k;
  const texts: { at: number; node: ReactNode }[] = [];
  steps.forEach((s, k) => {
    if (k === 0 || s.doing !== steps[k - 1].doing) texts.push({ at: s.at, node: <>{head ?? "Working on it: "}{s.doing}</> });
  });
  let change = -1;
  for (let k = 1; k <= i; k++) if (steps[k].n !== steps[k - 1].n) change = k;
  const n = change >= 0 ? <Roll t={t} at={steps[change].at} from={steps[change - 1].n} to={steps[change].n} /> : <>{steps[i].n}</>;
  return (
    <div className="st-work" style={style}>
      <Spinner t={t} />
      <div className="st-work-txt">
        <Swap t={t} items={texts} />
        <small>Step {n} of about {of}</small>
      </div>
      <Btn t={t} at={stop.at} innerRef={stop.innerRef} style={hoverBg(stop.hover)}>Stop</Btn>
    </div>
  );
}

/** What the Continue card says (service.py _pause(): done, left, chooser, expires). */
export interface BigJobAsk { done: string; left: string; chooser: string; expires: string }

/** The Continue card the asker sees (cards.py continue_card(), personal view): title · Done so far · To finish ·
 *  foot · Continue / Stop here, post what you have. `groups` styles the five blocks (card.in stagger); `hl` 0..1
 *  sweeps a highlight over the "To finish" line, `hlFade` 1..0 fades it out (it leaves by fading, not by shrinking). */
export function BigJobContinue({ t, d, groups = [], hl = 0, hlFade = 1, cont = {}, wrap = {}, finishRef, style }: {
  t: number; d: BigJobAsk; groups?: (CSSProperties | undefined)[]; hl?: number; hlFade?: number; cont?: BtnState; wrap?: BtnState;
  finishRef?: Ref<HTMLSpanElement>; style?: CSSProperties;
}) {
  return (
    <div className="ac-in c4-ask" style={style}>
      <div style={groups[0]}><AcHead icon="⚠️">This is bigger than expected</AcHead></div>
      <p className="c4-line" style={groups[1]}>Done so far: {d.done}</p>
      <p className="c4-line c4-finish" style={groups[2]}>
        <span ref={finishRef}><AcHl p={hl} color={`rgb(255 197 49 / ${0.6 * hlFade})`}>To finish: {d.left}</AcHl></span>
      </p>
      <div style={groups[3]}><AcFoot>Only {d.chooser} can choose · open {d.expires}</AcFoot></div>
      <div style={groups[4]}>
        <AcActions>
          <Btn t={t} at={cont.at} primary innerRef={cont.innerRef}>Continue</Btn>
          <Btn t={t} at={wrap.at} innerRef={wrap.innerRef} style={hoverBg(wrap.hover)}>Stop here, post what you have</Btn>
        </AcActions>
      </div>
    </div>
  );
}

/** After Continue (cards.py continued(), personal view): "Continued by {name}, {at}. Working on it…" + Stop. */
export function BigJobContinued({ t, by, at: when, spinT, stop = {}, style }: {
  t: number; by: string; at: string; spinT?: number; stop?: BtnState; style?: CSSProperties;
}) {
  return (
    <div className="st-work c4-cont" style={style}>
      <Spinner t={spinT ?? t} />
      <div className="st-work-txt">Continued by {by}, {when}. Working on it…</div>
      <Btn t={t} at={stop.at} innerRef={stop.innerRef} style={hoverBg(stop.hover)}>Stop</Btn>
    </div>
  );
}
