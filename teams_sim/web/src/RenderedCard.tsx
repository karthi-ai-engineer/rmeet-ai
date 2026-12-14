// One Adaptive Card, drawn by Microsoft's Adaptive Cards renderer (the same card JSON Teams receives), with Teams-like
// buttons and inputs. Used everywhere a card shows: chat messages, the cards gallery, Max's feedback dialog.
import { useEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";
import * as AC from "adaptivecards";
import { makeStyles, shorthands, tokens } from "@fluentui/react-components";
import { teamsHostConfig } from "./cards";
import { MOMENTS, MaxMomentTile, type MaxMoment } from "./avatar/MaxMoment";

// Simple markdown for card text (Teams supports a small subset: bold, links, lists, line breaks).
AC.AdaptiveCard.onProcessMarkdown = (text, result) => {
  const esc = text.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
  result.outputHtml = esc
    .replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>")
    .replace(/\[([^\]]+)\]\((https?:[^)\s"]+)\)/g, '<a href="$2" target="_blank" rel="noopener">$1</a>') // source links (the digest)
    .split("\n")
    .map((l) => (l.startsWith("- ") ? `• ${l.slice(2)}` : l))
    .join("<br/>");
  result.didProcess = true;
};

const useStyles = makeStyles({
  // Teams-like buttons and inputs on every rendered card, framed or not (a dialog's card too)
  card: {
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
    "& .ac-input, & .ac-textInput, & textarea.ac-input, & input.ac-input": {
      fontFamily: tokens.fontFamilyBase, fontSize: tokens.fontSizeBase300, padding: "6px 8px", borderRadius: tokens.borderRadiusMedium,
      border: `1px solid ${tokens.colorNeutralStroke1}`, backgroundColor: tokens.colorNeutralBackground1, color: tokens.colorNeutralForeground1, width: "100%", boxSizing: "border-box",
    },
    "& textarea.ac-input, & textarea.ac-textInput": { minHeight: "72px", resize: "vertical", lineHeight: tokens.lineHeightBase300 },
    "& .ac-input::placeholder, & .ac-textInput::placeholder": { fontFamily: tokens.fontFamilyBase, color: tokens.colorNeutralForeground4 },
    "& .ac-input:focus, & .ac-textInput:focus": { outline: "none", borderBottom: `2px solid ${tokens.colorCompoundBrandStroke}` },
    "& .ac-toggleInput input[type=checkbox], & input[type=checkbox].ac-input": { width: "16px", height: "16px", accentColor: tokens.colorBrandBackground, cursor: "pointer" },
    "& .ac-toggleInput": { display: "flex", alignItems: "center", gap: "8px" },
  },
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
  const s = useStyles();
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
      const submit = execute || action instanceof AC.SubmitAction; // Action.Submit (a dialog's form): its inputs too
      const verb = execute ? action.verb ?? action.title ?? "" : action.title ?? "";
      const data = submit && action.data && typeof action.data === "object" ? action.data as Record<string, unknown> : {};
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
  return <><div ref={ref} className={s.card} />{tiles.map((t, i) => createPortal(<MaxMomentTile moment={t.moment} size={t.size} />, t.el, String(i)))}</>;
}
