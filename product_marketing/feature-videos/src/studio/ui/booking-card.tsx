// The meeting-booking card (truth sheet 1.6; max/teams/meeting_cards.py ask() / record()), in the order Teams lays
// the Adaptive Card out: head · why · Who / Topic / Length · Agenda (numbered) · Pick a time (numbered) · the time
// buttons (first one primary) · foot · card actions Other time / Deny. After the click: "Checking the calendars
// again…", then the record "✅ Meeting booked" · When / Who / Topic · foot · Join meeting.
// Only the content: the clip draws the box (so the box can change height between states).
import type { CSSProperties, Ref } from "react";
import { AcActions, AcFacts, AcFoot, AcHead, AcHl, AcLabel, AcLine, AcRow, AcWhy, Tick } from "./approval-card";
import { Btn } from "./card";

export interface MeetingSlot { day: string; time: string; label: string }
export interface BookingAsk {
  asker: string; who: string; topic: string; length: string; agenda: string[]; slots: MeetingSlot[]; foot: string;
}

/** The ask view the asker sees (with buttons). `groups` styles the four blocks (card.in stagger); `dayHl` 0..1 per
 *  slot sweeps a highlight over its day; `pressAt` presses a time button (index → ms). */
export function BookAskContent({ t, d, groups = [], dayHl = [], pressAt = {}, slotRef, pickRef, rowRef, footRef }: {
  t: number; d: BookingAsk; groups?: (CSSProperties | undefined)[]; dayHl?: number[]; pressAt?: Record<number, number>;
  slotRef?: (i: number) => Ref<HTMLSpanElement> | undefined; pickRef?: Ref<HTMLSpanElement>; rowRef?: Ref<HTMLDivElement>;
  footRef?: Ref<HTMLParagraphElement>;
}) {
  return (
    <div className="ac-in">
      <div style={groups[0]}>
        <AcHead icon="📅">Book this meeting?</AcHead>
        <AcWhy>{d.asker} asked me to set this up. The invite goes out from {d.asker}'s calendar, with a Teams link.</AcWhy>
      </div>
      <div style={groups[1]}>
        <AcFacts rows={[["Who", d.who], ["Topic", d.topic], ["Length", d.length]]} />
        <AcLabel>Agenda</AcLabel>
        {d.agenda.map((a, i) => <AcLine key={a}>{i + 1}. {a}</AcLine>)}
      </div>
      <div style={groups[2]}>
        <AcLabel><span ref={pickRef}>Pick a time</span></AcLabel>
        {d.slots.map((s, i) => (
          <AcLine key={s.label}>{i + 1}. <AcHl p={dayHl[i] ?? 0}>{s.day}</AcHl> {s.time}</AcLine>
        ))}
        <AcRow innerRef={rowRef}>
          {d.slots.map((s, i) => <Btn key={s.label} t={t} at={pressAt[i]} primary={i === 0} innerRef={slotRef?.(i)}>{s.label}</Btn>)}
        </AcRow>
      </div>
      <div style={groups[3]}>
        <AcFoot innerRef={footRef}>{d.foot}</AcFoot>
        <AcActions><Btn t={t}>Other time</Btn><Btn t={t}>Deny</Btn></AcActions>
      </div>
    </div>
  );
}

export interface BookingDone { when: string; who: string; topic: string; foot: string }

/** The record after the click. `tickAt` draws the ✅ (success.tick); `groups` styles head / facts / foot+button. */
export function BookDoneContent({ t, d, tickAt, groups = [] }: {
  t: number; d: BookingDone; tickAt?: number; groups?: (CSSProperties | undefined)[];
}) {
  return (
    <div className="ac-in">
      <div style={groups[0]}><AcHead icon={<Tick t={t} atMs={tickAt} size={16} />}>Meeting booked</AcHead></div>
      <div style={groups[1]}><AcFacts rows={[["When", d.when], ["Who", d.who], ["Topic", d.topic]]} /></div>
      <div style={groups[2]}>
        <AcFoot>{d.foot}</AcFoot>
        <AcActions style={{ borderTop: "none", paddingTop: 0, marginTop: 10 }}><Btn t={t}>Join meeting</Btn></AcActions>
      </div>
    </div>
  );
}
