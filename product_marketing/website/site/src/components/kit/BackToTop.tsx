// "Back to top": a small round button. Appears after two screens of scrolling and steps aside while the
// sign-up form or the footer is on screen, so it never sits on top of them. On phones and tablets (<= 900 px) it
// also follows the top bar's rule: it shows only while the visitor scrolls up, so it never covers text being read.
// Hidden (and out of the tab order) when off.
import { useEffect, useState } from "react";
import { ArrowUpIcon } from "./Icons";

const NARROW = "(max-width: 900px)";
const JITTER = 4;   // px; smaller moves (rubber-banding, rounding) don't count as a direction change

export default function BackToTop({ href = "#top", avoid = ["#get-max", "footer"] }: { href?: string; avoid?: string[] }) {
  const [far, setFar] = useState(false);
  const [blocked, setBlocked] = useState(false);
  const [narrow, setNarrow] = useState(false);
  const [goingUp, setGoingUp] = useState(false);

  useEffect(() => {
    const mq = window.matchMedia(NARROW);
    const on = () => setNarrow(mq.matches);
    on();
    mq.addEventListener("change", on);
    return () => mq.removeEventListener("change", on);
  }, []);

  useEffect(() => {
    let raf = 0;
    let lastY = window.scrollY;
    const onScroll = () => {
      cancelAnimationFrame(raf);
      raf = requestAnimationFrame(() => {
        const y = window.scrollY;
        setFar(y > window.innerHeight * 2);
        if (y < lastY - JITTER) { setGoingUp(true); lastY = y; }
        else if (y > lastY + JITTER) { setGoingUp(false); lastY = y; }
      });
    };
    onScroll();
    window.addEventListener("scroll", onScroll, { passive: true });
    window.addEventListener("resize", onScroll);
    return () => { window.removeEventListener("scroll", onScroll); window.removeEventListener("resize", onScroll); cancelAnimationFrame(raf); };
  }, []);

  useEffect(() => {
    const els = avoid.flatMap((sel) => Array.from(document.querySelectorAll<HTMLElement>(sel)));
    if (!els.length) return;
    const seen = new Set<Element>();
    const io = new IntersectionObserver((entries) => {
      for (const e of entries) { if (e.isIntersecting) seen.add(e.target); else seen.delete(e.target); }
      setBlocked(seen.size > 0);
    });
    els.forEach((el) => io.observe(el));
    return () => io.disconnect();
  }, [avoid.join("|")]);   // eslint-disable-line react-hooks/exhaustive-deps

  const show = far && !blocked && (!narrow || goingUp);
  return (
    <a className="kit-totop" href={href} data-show={show ? "true" : "false"} aria-hidden={show ? undefined : true}
      tabIndex={show ? undefined : -1} aria-label="Back to top" title="Back to top">
      <ArrowUpIcon size={20} />
    </a>
  );
}
