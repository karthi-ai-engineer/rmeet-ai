// UI design: all of Max's cards, drawn by Microsoft's Adaptive Cards renderer (the same card JSON Teams receives).
import { useEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";
import * as AC from "adaptivecards";
import { Badge, Text, makeStyles, shorthands, tokens } from "@fluentui/react-components";
import { CARDS, teamsHostConfig, type CardDemo } from "./cards";
import { MaxAvatar } from "./ui";
import { MOMENTS, MaxMomentTile, type MaxMoment } from "./avatar/MaxMoment";

// Simple markdown for card text (Teams supports a small subset: bold, lists, line breaks).
AC.AdaptiveCard.onProcessMarkdown = (text, result) => {
  const esc = text.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
  result.outputHtml = esc
    .replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>")
    .split("\n")
    .map((l) => (l.startsWith("- ") ? `• ${l.slice(2)}` : l))
    .join("<br/>");
  result.didProcess = true;
};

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
    "& .ac-pushButton": {
      fontFamily: tokens.fontFamilyBase, fontSize: tokens.fontSizeBase300, fontWeight: tokens.fontWeightSemibold, padding: "5px 14px",
      borderRadius: tokens.borderRadiusMedium, border: `1px solid ${tokens.colorNeutralStroke1}`, cursor: "pointer",
      backgroundColor: tokens.colorNeutralBackground1, color: tokens.colorNeutralForeground1, minHeight: "32px",
      transitionProperty: "background-color, opacity, transform", transitionDuration: tokens.durationFaster,
    },
    "& .ac-pushButton:hover:enabled": { backgroundColor: tokens.colorNeutralBackground1Hover },
    "& .ac-pushButton.style-positive, & .ac-pushButton.primary": {
      backgroundColor: tokens.colorBrandBackground, color: tokens.colorNeutralForegroundOnBrand, ...shorthands.borderColor(tokens.colorBrandBackground),
    },
    "& .ac-pushButton.style-positive:hover:enabled, & .ac-pushButton.primary:hover:enabled": { backgroundColor: tokens.colorBrandBackgroundHover },
    "& .ac-pushButton.style-destructive": { color: tokens.colorPaletteRedForeground1 },
    "& .ac-pushButton:active:enabled": { transform: "scale(0.98)" },
    "& .ac-pushButton:focus-visible": { outline: `2px solid ${tokens.colorStrokeFocus2}`, outlineOffset: "1px" },
    // while Max answers a button press (Teams: the buttons are disabled, a spinner sits on the pressed one)
    "& .ac-pushButton:disabled": { cursor: "default", opacity: 0.55 },
    "& .ac-pushButton.ac-busy": { opacity: 1, position: "relative", color: "transparent !important" },
    "& .ac-pushButton.ac-busy::after": {
      content: '""', position: "absolute", left: "50%", top: "50%", width: "14px", height: "14px", marginTop: "-9px", marginLeft: "-9px",
      borderRadius: "50%", ...shorthands.border("2px", "solid", tokens.colorNeutralStroke1), borderTopColor: tokens.colorBrandForeground1,
      animationName: { to: { transform: "rotate(360deg)" } }, animationDuration: "0.8s", animationIterationCount: "infinite", animationTimingFunction: "linear",
    },
    "& .ac-pushButton.style-positive.ac-busy::after, & .ac-pushButton.primary.ac-busy::after": {
      ...shorthands.borderColor("rgba(255, 255, 255, 0.35)"), borderTopColor: tokens.colorNeutralForegroundOnBrand,
    },
    "& .ac-pushButton.expanded": { backgroundColor: tokens.colorNeutralBackground1Selected },
    "& .ac-input, & .ac-textInput": {
      fontFamily: tokens.fontFamilyBase, fontSize: tokens.fontSizeBase300, padding: "6px 8px", borderRadius: tokens.borderRadiusMedium,
      border: `1px solid ${tokens.colorNeutralStroke1}`, backgroundColor: tokens.colorNeutralBackground1, color: tokens.colorNeutralForeground1, width: "100%", boxSizing: "border-box",
    },
  },
  toast: { marginTop: "8px", fontSize: tokens.fontSizeBase200, color: tokens.colorNeutralForeground3 },
});

// In the simulator, Max's tile images (id "maxTile-<moment>") are drawn by the live character instead of the GIF/PNG.
const BLANK = "data:image/gif;base64,R0lGODlhAQABAAAAACH5BAEKAAEALAAAAAABAAEAAAICTAEAOw==";
function simTiles(node: unknown): unknown {
  if (Array.isArray(node)) return node.map(simTiles);
  if (node && typeof node === "object") {
    const o = node as Record<string, unknown>;
    const out: Record<string, unknown> = {};
    for (const k in o) out[k] = simTiles(o[k]);
    if (o.type === "Image" && typeof o.id === "string" && o.id.startsWith("maxTile-")) out.url = BLANK; // no request to the (real) image URL
    return out;
  }
  return node;
}

/** A pressed button: Action.Execute carries its verb and data (with the card's input values merged in, like Teams). */
export interface CardActionInfo { type: string; verb: string; data: Record<string, unknown>; url?: string }

export function RenderedCard({ json, dark, onAction, busy }: { json: object; dark: boolean; onAction?: (verb: string, action: CardActionInfo) => void; busy?: boolean }) {
  const ref = useRef<HTMLDivElement>(null);
  const actionRef = useRef(onAction);
  actionRef.current = onAction;
  const pressed = useRef<HTMLElement | null>(null);
  const [tiles, setTiles] = useState<{ el: HTMLElement; moment: MaxMoment; size: number }[]>([]);
  const key = JSON.stringify(json); // re-draw only when the card really changes (keeps what someone typed in it)
  useEffect(() => {
    const ac = new AC.AdaptiveCard();
    ac.hostConfig = new AC.HostConfig(teamsHostConfig(dark));
    ac.onExecuteAction = (action) => {
      const execute = action instanceof AC.ExecuteAction;
      const verb = execute ? action.verb ?? action.title ?? "" : action.title ?? "";
      const data = execute && action.data && typeof action.data === "object" ? action.data as Record<string, unknown> : {};
      pressed.current = action.renderedElement ?? null;
      const url = action instanceof AC.OpenUrlAction ? action.url : undefined;
      actionRef.current?.(verb, { type: action.getJsonTypeName(), verb, data, url });
    };
    ac.parse(simTiles(json));
    const el = ac.render();
    const found: { el: HTMLElement; moment: MaxMoment; size: number }[] = [];
    if (ref.current && el) {
      ref.current.innerHTML = "";
      ref.current.appendChild(el);
      el.querySelectorAll<HTMLElement>('[id^="maxTile-"]').forEach((host) => {
        const moment = host.id.slice("maxTile-".length) as MaxMoment;
        if (!(moment in MOMENTS)) return;
        const size = parseInt(host.querySelector("img")?.style.width ?? "", 10) || 96;
        host.innerHTML = "";
        const mount = document.createElement("div");
        host.appendChild(mount);
        found.push({ el: mount, moment, size });
      });
    }
    setTiles(found);
  }, [key, dark]); // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => { // Teams: while the bot answers, the card's buttons can't be pressed; a spinner on the pressed one
    const root = ref.current;
    if (!root) return;
    root.querySelectorAll<HTMLButtonElement>("button.ac-pushButton").forEach((b) => { b.disabled = !!busy; });
    root.querySelectorAll<HTMLElement>(".ac-busy").forEach((b) => b.classList.remove("ac-busy"));
    if (busy && pressed.current && root.contains(pressed.current)) {
      pressed.current.classList.add("ac-busy");
      pressed.current.setAttribute("aria-busy", "true");
    } else root.querySelectorAll("[aria-busy]").forEach((b) => b.removeAttribute("aria-busy"));
    root.setAttribute("aria-busy", busy ? "true" : "false");
  }, [busy, key, dark]);
  return <><div ref={ref} />{tiles.map((t, i) => createPortal(<MaxMomentTile moment={t.moment} size={t.size} />, t.el, String(i)))}</>;
}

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
