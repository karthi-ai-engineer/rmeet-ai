// One of Max's cards in a real message, working like Teams (Adaptive Cards 1.5 + Universal Actions):
// - Action.Execute buttons go to Max (POST /api/card-action, Teams' adaptiveCard/action invoke). While Max answers,
//   the buttons are disabled and the pressed one spins. Max's answer is a card (shown to the presser in place of
//   this one) or a short message (shown under the card).
// - A card with refresh.userIds: for the people listed, Teams asks Max for their own view when they see the message
//   (and again whenever the message changes). Everyone else sees the card as posted.
import { createContext, useContext, useEffect, useRef, useState } from "react";
import { makeStyles, mergeClasses, tokens } from "@fluentui/react-components";
import { ErrorCircle16Regular, Info16Regular } from "@fluentui/react-icons";
import { CARD_TYPE, api } from "./api";
import { CardFrame } from "./CardsGallery";
import type { CardActionInfo } from "./RenderedCard";
import { OpenLinkContext } from "./ui";

/** The Teams id ("29:…") of the person being played: whom a card's refresh.userIds is for. */
export const TeamsIdContext = createContext("");

const NOTICE_MS = 10_000;

const useStyles = makeStyles({
  swap: { animationName: { from: { opacity: 0.4 }, to: { opacity: 1 } }, animationDuration: tokens.durationNormal, animationTimingFunction: tokens.curveEasyEase },
  notice: {
    display: "flex", alignItems: "flex-start", gap: "6px", marginTop: "6px", maxWidth: "520px", padding: "6px 10px",
    borderRadius: tokens.borderRadiusMedium, fontSize: tokens.fontSizeBase200, lineHeight: tokens.lineHeightBase200,
    backgroundColor: tokens.colorNeutralBackground3, color: tokens.colorNeutralForeground2,
    animationName: { from: { opacity: 0, transform: "translateY(-3px)" }, to: { opacity: 1, transform: "none" } },
    animationDuration: tokens.durationNormal, animationTimingFunction: tokens.curveDecelerateMid,
  },
  noticeIcon: { flexShrink: 0, marginTop: "1px", color: tokens.colorNeutralForeground3 },
  error: { backgroundColor: tokens.colorPaletteRedBackground1, color: tokens.colorPaletteRedForeground1 },
  errorIcon: { color: tokens.colorPaletteRedForeground1 },
});

/** Does this card refresh by itself for this person (Teams: only the people in refresh.userIds, at most 60)? */
export function refreshesFor(card: object, teamsId: string): boolean {
  const r = (card as { refresh?: { action?: { type?: string }; userIds?: unknown } }).refresh;
  return !!teamsId && r?.action?.type === "Action.Execute" && Array.isArray(r.userIds) && r.userIds.slice(0, 60).includes(teamsId);
}

export function LiveCard({ me, messageId, card, version, dark, onOther }: {
  me: string; messageId: string; card: object;
  version: string;                                       // changes when Max updates the message (edited time)
  dark: boolean;
  onOther?: (title: string, action: CardActionInfo) => void; // buttons that don't go to Max (open a page, messageBack)
}) {
  const s = useStyles();
  const teamsId = useContext(TeamsIdContext);
  const openLink = useContext(OpenLinkContext);
  const key = `${version}|${JSON.stringify(card)}`; // this version of the message
  const keyRef = useRef(key);
  keyRef.current = key;
  const [mine, setMine] = useState<{ key: string; card: object } | null>(null); // Max's card for this person
  const [notice, setNotice] = useState<{ key: string; text: string; error: boolean; n: number } | null>(null);
  const [busy, setBusy] = useState(false);
  const seq = useRef(0);
  const refreshes = refreshesFor(card, teamsId);

  // Teams refreshes when the person sees the message: wait until the card is on screen
  const wrap = useRef<HTMLDivElement>(null);
  const [seen, setSeen] = useState(false);
  useEffect(() => {
    const el = wrap.current;
    if (!el || seen) return;
    if (typeof IntersectionObserver === "undefined") { setSeen(true); return; }
    const io = new IntersectionObserver((es) => { if (es.some((e) => e.isIntersecting)) setSeen(true); });
    io.observe(el);
    return () => io.disconnect();
  }, [seen]);

  const ask = async (trigger: "manual" | "automatic", verb = "", data: Record<string, unknown> = {}) => {
    const n = ++seq.current; // the newest request wins
    if (trigger === "manual") { setBusy(true); setNotice(null); }
    try {
      const r = await api.cardAction({ as: me, message_id: messageId, trigger, ...(trigger === "manual" ? { verb, data } : {}) });
      if (n !== seq.current) return;
      if (r.type === CARD_TYPE) setMine({ key: keyRef.current, card: r.value });
      else setNotice({ key: keyRef.current, text: r.value, error: false, n });
    } catch {
      // a refresh that fails shows the card as posted; a failed button press says so, like Teams
      if (n === seq.current && trigger === "manual") setNotice({ key: keyRef.current, text: "Something went wrong. Please try again.", error: true, n });
    } finally {
      if (trigger === "manual") setBusy(false);
    }
  };

  useEffect(() => {
    if (refreshes && seen) void ask("automatic");
  }, [refreshes, seen, key]); // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => { // Teams' answer notes go away by themselves
    if (!notice) return;
    const t = window.setTimeout(() => setNotice((x) => (x?.n === notice.n ? null : x)), NOTICE_MS);
    return () => window.clearTimeout(t);
  }, [notice]);

  const press = (title: string, action: CardActionInfo) => {
    if (busy) return;
    if (action.type === "Action.Execute") { void ask("manual", action.verb, action.data); return; }
    if (onOther) { onOther(title, action); return; }
    if (action.type === "Action.OpenUrl" && action.url) openLink?.(action.url);
  };

  const shown = mine?.key === key ? mine.card : card;
  const note = notice?.key === key || notice?.error ? notice : null;
  return (
    <div ref={wrap} data-testid="live-card" data-refreshed={mine?.key === key ? "yes" : "no"} data-busy={busy ? "yes" : "no"}>
      <div key={JSON.stringify(shown)} className={s.swap}>
        <CardFrame json={shown} dark={dark} onAction={press} busy={busy} />
      </div>
      {note && (
        <div className={mergeClasses(s.notice, note.error && s.error)} role="status" data-testid="card-notice">
          {note.error ? <ErrorCircle16Regular className={mergeClasses(s.noticeIcon, s.errorIcon)} /> : <Info16Regular className={s.noticeIcon} />}
          <span>{note.text}</span>
        </div>
      )}
    </div>
  );
}
