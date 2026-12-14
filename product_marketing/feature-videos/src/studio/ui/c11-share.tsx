// C11's cards, "post in another place" (truth sheet 1.4; max/teams/cards.py approval(), approved()): the approval card
// the asker sees (personal view: "⚠️ Post this in {place}?", "{asker} asked me to post this.", the post in a grey
// box, "Only {asker} can approve · open until …", Approve and post · Edit · Deny), the same card after Approve in its
// three lines ("✅ Posted in {place}" / the text / "Approved by {name}, {at}"), and the post as it lands in the other
// place (max/agent/service.py _footer(): "_Posted by Max for {asker}._", added by code; answer_activity(...,
// feedback=False): Teams' "AI generated" label, no 👍 / 👎). Only the content: the clip draws the boxes, so one
// message can change height between states. Built from the approval-card kit; nothing here animates on its own.
// Prefix: c11-
import type { CSSProperties, ReactNode, Ref } from "react";
import { Btn } from "./card";
import { AcActions, AcFoot, AcHead, AcHl, AcWhy, Tick } from "./approval-card";
import "./c11-share.css";

/** The marker colour (the kit's yellow), faded by `a`. */
const yellow = (a: number) => `rgb(255 197 49 / ${0.6 * a})`;

/** What the card says (cards.py approval(): place, asker, expires; the post text is the model's, AI words). */
export interface ShareAsk { place: string; asker: string; expires: string; post: ReactNode }

/** The approval card, personal view. `hlWhere` / `hlWhat` 0..1 sweep a marker over the place and over the post,
 *  `hlFade` 1..0 fades both out; `low` styles the foot and the buttons (soft focus while the camera is on the top). */
export function C11Ask({ t, d, hlWhere = 0, hlWhat = 0, hlFade = 1, low, approveAt, approveRef, boxRef, style }: {
  t: number; d: ShareAsk; hlWhere?: number; hlWhat?: number; hlFade?: number; low?: CSSProperties;
  approveAt?: number; approveRef?: Ref<HTMLSpanElement>; boxRef?: Ref<HTMLDivElement>; style?: CSSProperties;
}) {
  return (
    <div className="ac-in c11-ask" style={style}>
      <AcHead icon="⚠️">Post this in <AcHl p={hlWhere} color={yellow(hlFade)}>{d.place}</AcHl>?</AcHead>
      <AcWhy>{d.asker} asked me to post this.</AcWhy>
      <div ref={boxRef} className="c11-box"><p><AcHl p={hlWhat} color={yellow(hlFade)}>{d.post}</AcHl></p></div>
      <div style={low}>
        <AcFoot>Only {d.asker} can approve · open {d.expires}</AcFoot>
        <AcActions>
          <Btn t={t} at={approveAt} primary innerRef={approveRef}>Approve and post</Btn>
          <Btn t={t}>Edit</Btn>
          <Btn t={t}>Deny</Btn>
        </AcActions>
      </div>
    </div>
  );
}

/** After Approve (cards.py approved()): three lines, no buttons. `groups` styles them (card.in stagger); the ✅ is the
 *  kit's success.tick at `tickAt`. */
export function C11Done({ t, d, by, at: when, tickAt, groups = [], style }: {
  t: number; d: ShareAsk; by: string; at: string; tickAt?: number; groups?: (CSSProperties | undefined)[]; style?: CSSProperties;
}) {
  return (
    <div className="ac-in c11-done" style={style}>
      <div style={groups[0]}><AcHead icon={<Tick t={t} atMs={tickAt} size={15} />}>Posted in {d.place}</AcHead></div>
      <p className="c11-done-txt" style={groups[1]}>{d.post}</p>
      <div style={groups[2]}><AcFoot>Approved by {by}, {when}</AcFoot></div>
    </div>
  );
}

/** The post in the other place: the text, then the footer line Max's code adds (italic, its own paragraph), then
 *  Teams' "AI generated" label (no 👍 / 👎 on a post made for someone). `hlFoot` 0..1 sweeps a marker over the footer. */
export function C11Post({ post, asker, hlFoot = 0, footRef, style }: {
  post: ReactNode; asker: string; hlFoot?: number; footRef?: Ref<HTMLSpanElement>; style?: CSSProperties;
}) {
  return (
    <div className="c11-post" style={style}>
      <div className="st-answer">
        <p>{post}</p>
        <p className="c11-by"><span ref={footRef}><AcHl p={hlFoot} color={yellow(1)}><i>Posted by Max for {asker}.</i></AcHl></span></p>
        <p className="st-ai"><span>AI generated</span></p>
      </div>
    </div>
  );
}
