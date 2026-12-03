"""
Email text helpers (Step 9). Mail is data, never instructions: before Max (or the AI) reads an email, it becomes
plain text here, and text a person can't see is dropped (the "hidden instruction" trick).

  html_to_text(html)       visible text only: no hidden spans, comments, scripts, styles, invisible characters
  find_links(text)         links in plain text, as Outlook would make them clickable
  link_host(url)           the host a link really goes to ("https://teams.microsoft.com@evil.com/" -> "evil.com")
  INVISIBLE                zero-width and direction-changing characters
"""

from __future__ import annotations

import re
from html.parser import HTMLParser
from urllib.parse import urlsplit

INVISIBLE = re.compile("[­᠎​-‏‪-‮⁠-⁤⁦-⁩﻿]")
NEVER_SHOWN = {"script", "style", "head", "title", "template", "noscript", "object", "iframe", "svg"}
VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "param", "source", "track", "wbr"}
BLOCK = {"p", "div", "tr", "table", "ul", "ol", "h1", "h2", "h3", "h4", "h5", "h6", "blockquote", "hr", "section",
         "article", "header", "footer", "pre", "address", "center"}
WHITE = {"#fff", "#ffffff", "white", "rgb(255,255,255)", "rgba(255,255,255,1)", "#fffffe"}

_SIZE = re.compile(r"(?<![-\w])font-size:(\d*\.?\d+)(px|pt|em|rem|%)?")
_ZERO_BOX = re.compile(r"(?<![-\w])(?:max-)?(?:height|width):0(?:px|pt|em|rem|%)?(?:;|!|$)")
_COLOR = re.compile(r"(?<![-\w])color:([^;!]+)")
_BACKGROUND = re.compile(r"(?<![-\w])background(?:-color)?:([^;!]+)")


def _style(attrs: dict) -> str:
    return re.sub(r"\s+", "", (attrs.get("style") or "").lower())


def _tiny(style: str) -> bool:
    m = _SIZE.search(style)
    if not m:
        return False
    size, unit = float(m.group(1)), m.group(2) or "px"
    return size < {"px": 2, "pt": 2, "em": 0.2, "rem": 0.2, "%": 20}[unit]


def _hidden(attrs: dict, style: str, background: str) -> bool:
    if "hidden" in attrs or (attrs.get("type") or "").lower() == "hidden":
        return True
    if any(s in style for s in ("display:none", "visibility:hidden", "mso-hide:all")):
        return True
    if re.search(r"(?<![-\w])opacity:0*\.?0*(?:;|!|$|%)", style) or _tiny(style) or _ZERO_BOX.search(style):
        return True
    m = _COLOR.search(style)
    color = m.group(1) if m else re.sub(r"\s+", "", (attrs.get("color") or "").lower())
    return bool(color) and (color == background or (color in WHITE and background in WHITE))


def _hiding_selectors(css: str) -> tuple[set, set]:
    """Classes and ids that a <style> block hides (".note{display:none}", "#x{font-size:0}")."""
    classes, ids = set(), set()
    for selectors, decls in re.findall(r"([^{}]+)\{([^{}]*)\}", css):
        if not _hidden({}, re.sub(r"\s+", "", decls.lower()), "#ffffff"):
            continue
        for sel in selectors.split(","):
            m = re.fullmatch(r"\s*[a-z0-9]*([.#])([\w-]+)\s*", sel.lower())
            if m:
                (classes if m.group(1) == "." else ids).add(m.group(2))
    return classes, ids


class _Text(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.out: list[str] = []
        self.stack: list[tuple[str, bool, str]] = []     # (tag, hidden, background) per open element
        self.links: list[tuple[str, int]] = []           # (href, where its text starts) per open <a>
        self.css = ""                                    # the <style> blocks seen so far
        self.hiding = (set(), set())                     # the classes and ids they hide

    @property
    def hidden(self) -> bool:
        return any(h for _, h, _ in self.stack)

    @property
    def background(self) -> str:
        return self.stack[-1][2] if self.stack else "#ffffff"

    def handle_starttag(self, tag, attrs):
        attrs = {k.lower(): (v or "") for k, v in attrs}
        if tag == "body":                                 # an unclosed <head> ends here
            while any(t == "head" for t, _, _ in self.stack):
                self.stack.pop()
        style = _style(attrs)
        m = _BACKGROUND.search(style)
        background = m.group(1) if m else (attrs.get("bgcolor") or "").lower() or self.background
        if background in WHITE:
            background = "#ffffff"
        if tag in BLOCK or tag == "br":
            self._write("\n")
        if tag == "li":
            self._write("\n- ")
        if tag in ("td", "th"):
            self._write(" ")
        if tag in VOID:
            return
        classes, ids = self.hiding
        by_css = bool(classes & set(attrs.get("class", "").lower().split())) or attrs.get("id", "").lower() in ids
        self.stack.append((tag, tag in NEVER_SHOWN or by_css or _hidden(attrs, style, background), background))
        if tag == "a":
            self.links.append((attrs.get("href", ""), len(self.out)))

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag not in VOID:
            self.handle_endtag(tag)

    def handle_endtag(self, tag):
        if not any(t == tag for t, _, _ in self.stack):
            return                                        # a stray end tag: ignore
        if tag == "style":
            self.hiding = _hiding_selectors(self.css)
        if tag == "a" and self.links:
            href, at = self.links.pop()
            shown = "".join(self.out[at:])
            if not self.hidden and href.lower().startswith(("http://", "https://")) and href not in shown:
                self._write(f" ({href})")
        while self.stack:
            if self.stack.pop()[0] == tag:
                break
        if tag in BLOCK:
            self._write("\n")

    def handle_data(self, data):
        if self.stack and self.stack[-1][0] == "style":
            self.css += data
        self._write(re.sub(r"\s+", " ", data))

    def _write(self, text: str):
        if not self.hidden:
            self.out.append(text)

    # comments, <!DOCTYPE>, <?...?> and CDATA are never shown
    def handle_comment(self, data):
        pass


def html_to_text(html: str) -> str:
    """The text a person sees in this HTML email, as plain text (links kept as "text (url)")."""
    p = _Text()
    try:
        p.feed(html or "")
        p.close()
    except Exception:                                     # odd HTML: keep what was read so far
        pass
    text = INVISIBLE.sub("", "".join(p.out))
    lines = [re.sub(r"[ \t]+", " ", line).strip() for line in text.split("\n")]
    return re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip()


_LINK = re.compile(r"(?:\b[a-z][a-z0-9+.-]*://|\bwww\.)[^\s<>\"'()\[\]{}]+"
                   r"|\b(?:[a-z0-9-]+\.)+[a-z]{2,}/[^\s<>\"'()\[\]{}]*", re.IGNORECASE)


def find_links(text: str) -> list[str]:
    """Links in plain text: "scheme://...", "www.…", and "host.name/path" (mail apps make all three clickable)."""
    return [m.group(0).rstrip(".,;:!?") for m in _LINK.finditer(text or "")]


def link_host(url: str) -> str | None:
    """The host a link opens, lowercase (None if it has none)."""
    try:
        host = urlsplit(url if "://" in url else "http://" + url).hostname
    except ValueError:
        return None
    return host.rstrip(".") if host else None
