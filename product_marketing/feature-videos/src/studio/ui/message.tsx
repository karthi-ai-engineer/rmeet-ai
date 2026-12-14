// Chat pieces: avatars (people in their colours, Max as his character), one message row, a bubble, a day line.
import type { CSSProperties, ReactNode, Ref } from "react";
import { MaxCharacter } from "../../../../website/site/src/components/MaxCharacter";

/** People in the sample team and their avatar colours. */
export const PEOPLE = {
  R: { name: "Rachitaa", color: "var(--t-memory)" },
  P: { name: "Prince", color: "var(--t-follow)" },
  O: { name: "Omar Haddad", color: "var(--t-leads)" },
  G: { name: "Praga", color: "var(--orange-deep)" },
  K: { name: "Karthi", color: "var(--t-answers)" },
} as const;
export type Who = keyof typeof PEOPLE | "M";

export function Avatar({ who }: { who: Who }) {
  if (who === "M") return <span className="cb-av cb-av-max"><MaxCharacter still size={30} /></span>;
  return <span className="cb-av" style={{ background: PEOPLE[who].color }}>{who === "G" ? "P" : who}</span>;
}

/** One message row: avatar, "Name · time" line, then the content. */
export function Msg({ who, name, children, style, className = "", innerRef }: {
  who: Who; name: string; children: ReactNode; style?: CSSProperties; className?: string; innerRef?: Ref<HTMLDivElement>;
}) {
  return (
    <div ref={innerRef} className={`cb-msg ${className}`} style={style}>
      <Avatar who={who} />
      <div className="st-msg-body"><p className="cb-who">{name}</p>{children}</div>
    </div>
  );
}

export function Bubble({ children, style, innerRef }: { children: ReactNode; style?: CSSProperties; innerRef?: Ref<HTMLParagraphElement> }) {
  return <p ref={innerRef} className="cb-bubble" style={style}>{children}</p>;
}

/** "@Max" as Teams shows a mention. */
export const Mention = ({ children = "Max" }: { children?: ReactNode }) => <span className="st-mention">@{children}</span>;

export function DayLine({ children, style }: { children: ReactNode; style?: CSSProperties }) {
  return <p className="st-day" style={style}><span>{children}</span></p>;
}
