// UI design: all of Max's cards, drawn by Microsoft's Adaptive Cards renderer (the same card JSON Teams receives).
import { useState } from "react";
import { Badge, Text, makeStyles, tokens } from "@fluentui/react-components";
import { CARDS, type CardDemo } from "./cards";
import { MaxAvatar } from "./ui";
import { RenderedCard, type CardActionInfo } from "./RenderedCard";

const useStyles = makeStyles({
  page: { flex: 1, overflowY: "auto", padding: "24px 28px 40px", backgroundColor: tokens.colorNeutralBackground3 },
  inner: { maxWidth: "1240px", margin: "0 auto" },
  head: { marginBottom: "18px" },
  item: { backgroundColor: tokens.colorNeutralBackground1, borderRadius: tokens.borderRadiusXLarge, boxShadow: tokens.shadow4, padding: "18px 20px", marginBottom: "18px" },
  itemHead: { display: "flex", alignItems: "baseline", gap: "10px", flexWrap: "wrap", marginBottom: "12px" },
  pair: { display: "grid", gridTemplateColumns: "repeat(2, minmax(0, 1fr))", gap: "20px", alignItems: "start" },
  label: { fontSize: tokens.fontSizeBase200, color: tokens.colorNeutralForeground3, fontWeight: tokens.fontWeightSemibold, marginBottom: "6px", display: "block" },
  msg: { display: "flex", gap: "10px" },
  msgMeta: { display: "flex", gap: "8px", alignItems: "baseline", marginBottom: "4px" },
  frame: {
    borderRadius: tokens.borderRadiusLarge, border: `1px solid ${tokens.colorNeutralStroke2}`, overflow: "hidden", maxWidth: "520px",
    "& .ac-adaptiveCard": { borderRadius: tokens.borderRadiusLarge },
  },
  toast: { marginTop: "8px", fontSize: tokens.fontSizeBase200, color: tokens.colorNeutralForeground3 },
});

/** A card with Teams-like buttons and inputs (used in the gallery and inside chat messages). */
export function CardFrame({ json, dark, onAction, busy }: { json: object; dark: boolean; onAction?: (verb: string, action: CardActionInfo) => void; busy?: boolean }) {
  const s = useStyles();
  return <div className={s.frame} data-testid="card"><RenderedCard json={json} dark={dark} onAction={onAction} busy={busy} /></div>;
}

function MaxMessage({ children, time = "10:41", system }: { children: React.ReactNode; time?: string; system?: boolean }) {
  const s = useStyles();
  return (
    <div className={s.msg}>
      <MaxAvatar size={32} />
      <div style={{ flex: 1, minWidth: 0 }}>
        <div className={s.msgMeta}>
          <Text weight="semibold" style={{ color: "#F7630C" }}>Max</Text>
          <Text size={200} style={{ color: tokens.colorNeutralForeground3 }}>{time}</Text>
          {!system && <Badge appearance="tint" color="informative" size="small">AI generated</Badge>}
        </div>
        {children}
      </div>
    </div>
  );
}

function Demo({ c, dark }: { c: CardDemo; dark: boolean }) {
  const s = useStyles();
  const [clicked, setClicked] = useState<string | null>(null);
  return (
    <div className={s.item}>
      <div className={s.itemHead}>
        <Text size={500} weight="semibold">{c.name}</Text>
        <Text size={200} style={{ color: tokens.colorNeutralForeground3 }}>{c.where}</Text>
      </div>
      <div className={s.pair}>
        <div>
          <span className={s.label}>As posted (buttons work: try them)</span>
          <MaxMessage system={c.system}><div className={s.frame}><RenderedCard json={c.before} dark={dark} onAction={setClicked} /></div></MaxMessage>
          {clicked && <div className={s.toast}>→ Button "{clicked}" sent to Max (Universal Action). Max checks who clicked, acts, and updates the card.</div>}
        </div>
        {c.after && (
          <div>
            <span className={s.label}>{c.afterLabel ?? "After"} (the same card, updated in place)</span>
            <MaxMessage system={c.system}><div className={s.frame}><RenderedCard json={c.after} dark={dark} /></div></MaxMessage>
          </div>
        )}
      </div>
    </div>
  );
}

export function CardsGallery({ dark, only }: { dark: boolean; only?: string[] }) {
  const s = useStyles();
  const list = only?.length ? CARDS.filter((c) => only.includes(c.id)) : CARDS;
  return (
    <div className={s.page}>
      <div className={s.inner}>
        <div className={s.head}>
          <Text size={600} weight="bold" block>Max's cards</Text>
          <Text style={{ color: tokens.colorNeutralForeground3 }}>
            Drawn by Microsoft's Adaptive Cards renderer from the same card data Teams will receive (Teams-like look; meeting cards come with Max Meeting).
          </Text>
        </div>
        {list.map((c) => <Demo key={c.id} c={c} dark={dark} />)}
      </div>
    </div>
  );
}
