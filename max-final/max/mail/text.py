"""
Email text helpers (Step 9). Mail is data, never instructions: before Max (or the AI) reads an email, it becomes
plain text here, and text a person can't see is dropped (the "hidden instruction" trick).

  html_to_text(html)       visible text only: no hidden spans, comments, scripts, styles, invisible characters
  find_links(text)         links in plain text, as Outlook would make them clickable
  link_host(url)           the host a link really goes to ("https://teams.microsoft.com@evil.com/" -> "evil.com",
                           "https://evil.com\\@teams.microsoft.com/" -> "evil.com", like a browser reads it)
  link_tricks(url)         why a link may fool a reader ("" = none): a "user@" part or a backslash
  hidden_chars(text)       the invisible characters in a text (an emoji's own joiners and style marks are fine)
  INVISIBLE                every invisible character (format characters, tag characters, variation selectors,
                           fillers): html_to_text drops them all

Hidden text (decided per piece of text, from the element's own style, its <style> rules and what it inherits):
display:none, visibility:hidden, hidden / type=hidden, mso-hide:all, opacity under 0.1, font-size under 2px,
a 0 high or wide box (or 1px with overflow:hidden), far off screen (position absolute/fixed with a big negative
left/top/right/bottom, a big negative text-indent), clip / clip-path that leaves nothing, transform: scale(0),
and text whose colour is (nearly) the background's: transparent, alpha 0, white-ish on white, same colour on dark.
<style> blocks are read first (all of them, wherever they are) and their class, id, tag and descendant selectors
(".a .b", "div .x", "p.tiny", "#z") applied in specificity order; the inline style wins.
"""

from __future__ import annotations

import re
import unicodedata
from html.parser import HTMLParser
from urllib.parse import urlsplit

# ---------------------------------------------------------------- invisible characters


def _invisible_class() -> str:
    """Every invisible character as one regex class: all format characters (Unicode category Cf: zero-width,
    direction marks, soft hyphen, word joiner, BOM...), the tag block, variation selectors and blank fillers."""
    chars = {c for c in range(0x30000) if unicodedata.category(chr(c)) == "Cf"}
    chars |= {c for c in range(0xE0000, 0xE1000) if unicodedata.category(chr(c)) == "Cf"}
    chars |= set(range(0xE0000, 0xE0080))              # tag characters (also used to smuggle text)
    chars |= set(range(0xFE00, 0xFE10)) | set(range(0xE0100, 0xE01F0))   # variation selectors
    chars |= {0x115F, 0x1160, 0x3164, 0xFFA0,          # Hangul fillers
              0x034F, 0x061C, 0x2800, 0x180E}          # grapheme joiner, Arabic letter mark, blank braille, MVS
    runs, start = [], None
    for c in sorted(chars) + [None]:
        if start is None:
            start = prev = c
        elif c is not None and c == prev + 1:
            prev = c
        else:
            runs.append(re.escape(chr(start)) + ("" if prev == start else "-" + re.escape(chr(prev))))
            start = prev = c
    return "[" + "".join(runs) + "]"


INVISIBLE = re.compile(_invisible_class())
_EMOJI_STYLE = {"\ufe0e", "\ufe0f"}                    # text / emoji presentation of the symbol before it
_ZWJ = "\u200d"


def _symbol(ch: str) -> bool:
    return unicodedata.category(ch) in ("So", "Sk")


def hidden_chars(text: str) -> list[str]:
    """The invisible characters in `text` (as "U+200B" names), [] if none. Allowed, because they are part of an
    ordinary emoji: one presentation mark (FE0E / FE0F) right after a symbol or before a keycap, and a joiner (ZWJ)
    between two symbols (a red heart, a family emoji). Anything more is hidden text."""
    text = text or ""
    out = []
    for m in INVISIBLE.finditer(text):
        i, ch = m.start(), m.group(0)
        before, after = text[i - 1:i], text[i + 1:i + 2]
        if ch in _EMOJI_STYLE and ((before and _symbol(before)) or after == "\u20e3"):
            continue
        if ch == _ZWJ and before and after and (_symbol(before) or before in _EMOJI_STYLE) and _symbol(after):
            continue
        out.append(f"U+{ord(ch):04X}")
    return out


# ---------------------------------------------------------------- colours

_NAMED = {
    "black": "000000", "white": "ffffff", "red": "ff0000", "lime": "00ff00", "green": "008000", "blue": "0000ff",
    "yellow": "ffff00", "cyan": "00ffff", "aqua": "00ffff", "magenta": "ff00ff", "fuchsia": "ff00ff",
    "silver": "c0c0c0", "gray": "808080", "grey": "808080", "maroon": "800000", "olive": "808000",
    "purple": "800080", "teal": "008080", "navy": "000080", "orange": "ffa500", "pink": "ffc0cb",
    "brown": "a52a2a", "gold": "ffd700", "darkblue": "00008b", "midnightblue": "191970", "darkgreen": "006400",
    "darkred": "8b0000", "darkgray": "a9a9a9", "darkgrey": "a9a9a9", "dimgray": "696969", "dimgrey": "696969",
    "lightgray": "d3d3d3", "lightgrey": "d3d3d3", "gainsboro": "dcdcdc", "darkslategray": "2f4f4f",
    "darkslategrey": "2f4f4f", "slategray": "708090", "slategrey": "708090",
    "whitesmoke": "f5f5f5", "snow": "fffafa", "ivory": "fffff0", "ghostwhite": "f8f8ff", "seashell": "fff5ee",
    "floralwhite": "fffaf0", "mintcream": "f5fffa", "azure": "f0ffff", "aliceblue": "f0f8ff", "honeydew": "f0fff0",
    "linen": "faf0e6", "oldlace": "fdf5e6", "lavenderblush": "fff0f5", "beige": "f5f5dc", "cornsilk": "fff8dc",
    "lightyellow": "ffffe0", "lightcyan": "e0ffff", "lemonchiffon": "fffacd", "mistyrose": "ffe4e1",
    "lavender": "e6e6fa", "papayawhip": "ffefd5", "antiquewhite": "faebd7", "blanchedalmond": "ffebcd",
}
_NUM = r"[-+]?(?:\d+\.?\d*|\.\d+)"


def _channel(v: str, scale: float = 255) -> float:
    v = v.strip()
    return float(v[:-1]) / 100 * scale if v.endswith("%") else float(v)


def _hsl(h: float, s: float, l: float) -> tuple[float, float, float]:
    def f(n):
        k = (n + h / 30) % 12
        return l - s * min(l, 1 - l) * max(-1, min(k - 3, 9 - k, 1))
    return f(0) * 255, f(8) * 255, f(4) * 255


def color(value: str | None) -> tuple[float, float, float, float] | None:
    """A CSS colour as (r, g, b, alpha 0-1); None when it isn't one this reads (named, #rgb(a), #rrggbb(aa),
    rgb()/rgba(), hsl()/hsla(), transparent)."""
    v = re.sub(r"\s+", " ", (value or "").strip().lower()).replace("!important", "").strip()
    if not v:
        return None
    if v == "transparent":
        return (0.0, 0.0, 0.0, 0.0)
    if v in _NAMED:
        v = "#" + _NAMED[v]
    if v.startswith("#"):
        h = v[1:]
        if not re.fullmatch(r"[0-9a-f]{3,8}", h) or len(h) not in (3, 4, 6, 8):
            return None
        if len(h) in (3, 4):
            h = "".join(c * 2 for c in h)
        a = int(h[6:8], 16) / 255 if len(h) == 8 else 1.0
        return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16), a)
    m = re.fullmatch(r"(rgba?|hsla?)\((.*)\)", v)
    if not m:
        return None
    parts = [p for p in re.split(r"[\s,/]+", m.group(2).strip()) if p]
    if len(parts) not in (3, 4) or not all(re.fullmatch(_NUM + "(?:%|deg)?", p) for p in parts):
        return None
    try:
        alpha = min(1.0, max(0.0, _channel(parts[3], 1))) if len(parts) == 4 else 1.0
        if m.group(1).startswith("rgb"):
            r, g, b = (min(255.0, max(0.0, _channel(p))) for p in parts[:3])
        else:
            hue = float(parts[0].removesuffix("deg"))
            r, g, b = _hsl(hue % 360, _channel(parts[1], 1), _channel(parts[2], 1))
    except ValueError:
        return None
    return (r, g, b, alpha)


def _first_color(value: str) -> tuple | None:
    """The colour inside a `background:` shorthand ("url(x) #fff no-repeat")."""
    for token in re.findall(r"(?:rgba?|hsla?)\([^)]*\)|#[0-9a-f]+|[a-z]+", value.lower()):
        c = color(token)
        if c is not None:
            return c
    return None


def _luminance(c) -> float:
    def lin(x):
        x /= 255
        return x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4
    return 0.2126 * lin(c[0]) + 0.7152 * lin(c[1]) + 0.0722 * lin(c[2])


def same_color(text_rgba, background_rgba, min_contrast: float = 1.3) -> bool:
    """Would text in this colour vanish on this background? (an alpha-blended contrast under `min_contrast`:
    1.0 = the very same colour, 21 = black on white)."""
    bg = background_rgba[:3]
    a = text_rgba[3]
    shown = tuple(text_rgba[i] * a + bg[i] * (1 - a) for i in range(3))
    hi, lo = sorted((_luminance(shown), _luminance(bg)), reverse=True)
    return (hi + 0.05) / (lo + 0.05) < min_contrast


# ---------------------------------------------------------------- styles

WHITE = (255.0, 255.0, 255.0, 1.0)
BLACK = (0.0, 0.0, 0.0, 1.0)
NEVER_SHOWN = {"script", "style", "head", "title", "template", "noscript", "object", "iframe", "svg"}
VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "param", "source", "track", "wbr"}
BLOCK = {"p", "div", "tr", "table", "ul", "ol", "h1", "h2", "h3", "h4", "h5", "h6", "blockquote", "hr", "section",
         "article", "header", "footer", "pre", "address", "center"}


def _decls(css: str) -> dict:
    """ "color: Red; FONT-SIZE:0 !important" -> {"color": "red", "font-size": "0"} (later wins)."""
    out = {}
    for part in (css or "").split(";"):
        if ":" in part:
            k, v = part.split(":", 1)
            v = re.sub(r"\s+", " ", v.replace("!important", "")).strip().lower()
            if k.strip():
                out[k.strip().lower()] = v
    return out


def _length_px(v: str) -> float | None:
    """A CSS length in px (em / rem as 16 px, pt as 4/3 px, % as is); None when it isn't a plain length."""
    m = re.fullmatch(r"(" + _NUM + r")\s*(px|pt|em|rem|%|in|cm|mm|vw|vh)?", (v or "").strip())
    if not m:
        return None
    n = float(m.group(1))
    return n * {"px": 1, None: 1, "pt": 4 / 3, "em": 16, "rem": 16, "%": 1, "in": 96, "cm": 37.8, "mm": 3.78,
                "vw": 10, "vh": 10}[m.group(2)]


def _tiny_font(v: str) -> bool:
    m = re.fullmatch(r"(" + _NUM + r")\s*(px|pt|em|rem|%)?", v or "")
    if not m:
        return False
    size, unit = float(m.group(1)), m.group(2) or "px"
    return size < {"px": 2, "pt": 2, "em": 0.2, "rem": 0.2, "%": 20}[unit]


FAR_OFF = -100       # px: further left / up than this is off screen


def _clipped(d: dict) -> bool:
    clip = d.get("clip", "")
    m = re.fullmatch(r"rect\((.*)\)", clip)
    if m:
        vals = [p for p in re.split(r"[\s,]+", m.group(1).strip()) if p]
        if len(vals) == 4:
            px = [_length_px(p) if p != "auto" else None for p in vals]   # top, right, bottom, left
            top, right, bottom, left = px
            if (right is not None and left is not None and right - left <= 1) or \
               (top is not None and bottom is not None and bottom - top <= 1):
                return True
    path = d.get("clip-path", "")
    m = re.match(r"inset\(([^)]*)\)", path)               # inset(50%) from every side leaves nothing
    if m and any(re.fullmatch(_NUM + "%", p) and float(p[:-1]) >= 50 for p in m.group(1).split()):
        return True
    return bool(re.match(r"(circle|ellipse)\(\s*0+(\.0*)?(px|%)?[\s)]", path))


def _scaled_away(transform: str) -> bool:
    for name, args in re.findall(r"(scale[xyz]?|scale3d)\(([^)]*)\)", transform or ""):
        for a in re.split(r"[\s,]+", args.strip()):
            try:
                if abs(float(a)) < 0.1:
                    return True
            except ValueError:
                pass
    m = re.search(r"matrix\(([^)]*)\)", transform or "")
    if m:
        try:
            a, b, c, d_ = (float(x) for x in re.split(r"[\s,]+", m.group(1).strip())[:4])
            if abs(a * d_ - b * c) < 0.01:
                return True
        except ValueError:
            pass
    return False


def hidden_by_style(d: dict) -> bool:
    """Does this element's style (merged declarations) hide everything in it? (Colours are checked per text.)"""
    if d.get("display") == "none" or d.get("visibility") in ("hidden", "collapse") or d.get("mso-hide") == "all":
        return True
    op = d.get("opacity")
    if op:
        try:
            if _channel(op, 1) < 0.1:
                return True
        except ValueError:
            pass
    if _tiny_font(d.get("font-size", "")):
        return True
    clips = d.get("overflow", "") in ("hidden", "clip") or d.get("overflow-x") in ("hidden", "clip") \
        or d.get("overflow-y") in ("hidden", "clip")
    for key in ("height", "width", "max-height", "max-width"):
        n = _length_px(d.get(key, ""))
        if n is not None and (n <= 0 or (n <= 1 and clips)):
            return True
    if d.get("position") in ("absolute", "fixed"):
        for key in ("left", "top", "right", "bottom"):
            n = _length_px(d.get(key, ""))
            if n is not None and n <= FAR_OFF:
                return True
    n = _length_px(d.get("text-indent", ""))
    if n is not None and n <= FAR_OFF:
        return True
    return _clipped(d) or _scaled_away(d.get("transform", ""))


# ---------------------------------------------------------------- <style> rules

_SIMPLE = re.compile(r"(?P<tag>[a-z][a-z0-9]*|\*)?(?P<rest>(?:[.#][\w-]+)*)")


def _compound(text: str):
    """ "p.tiny#z" -> (tag or None, {classes}, id or None); None when it isn't a simple selector."""
    m = _SIMPLE.fullmatch(text)
    if not m or not text:
        return None
    tag = m.group("tag") if m.group("tag") not in (None, "*") else None
    classes = set(re.findall(r"\.([\w-]+)", m.group("rest")))
    ids = re.findall(r"#([\w-]+)", m.group("rest"))
    return tag, classes, (ids[0] if ids else None)


def parse_css(css: str) -> list[tuple]:
    """CSS text -> [(specificity, order, [compound selectors left to right], declarations)]. Rules inside @media are
    kept (safer: hidden on some screen = hidden). Pseudo-classes, attribute and sibling selectors are skipped."""
    css = re.sub(r"/\*.*?\*/", "", (css or "").lower(), flags=re.S)
    rules = []
    for selectors, body in re.findall(r"([^{}]+)\{([^{}]*)\}", css):
        decls = _decls(body)
        if not decls:
            continue
        for sel in selectors.split(","):
            sel = sel.strip()
            if not sel or sel.startswith("@") or re.search(r"[:\[\]+~]", sel):
                continue
            parts = [_compound(p) for p in re.split(r"\s*>\s*|\s+", sel) if p]
            if not parts or any(p is None for p in parts):
                continue
            spec = (sum(p[2] is not None for p in parts), sum(len(p[1]) for p in parts),
                    sum(p[0] is not None for p in parts))
            rules.append((spec, len(rules), parts, decls))
    rules.sort(key=lambda r: (r[0], r[1]))
    return rules


def _matches(part, el) -> bool:
    tag, classes, eid = part
    return (tag is None or tag == el[0]) and classes <= el[1] and (eid is None or eid == el[2])


def _selector_matches(parts: list, chain: list) -> bool:
    """Descendant matching: the last part is this element (chain[-1]), the others its ancestors, in order."""
    if not _matches(parts[-1], chain[-1]):
        return False
    i = len(chain) - 2
    for part in reversed(parts[:-1]):
        while i >= 0 and not _matches(part, chain[i]):
            i -= 1
        if i < 0:
            return False
        i -= 1
    return True


# ---------------------------------------------------------------- HTML -> visible text


class _Text(HTMLParser):
    def __init__(self, rules: list):
        super().__init__(convert_charrefs=True)
        self.rules = rules
        self.out: list[str] = []
        # per open element: tag, hidden (by itself), background, text colour, (tag, classes, id) for selectors
        self.stack: list[tuple] = []
        self.links: list[tuple[str, int]] = []           # (href, where its text starts) per open <a>

    @property
    def hidden(self) -> bool:
        return any(e[1] for e in self.stack)

    @property
    def background(self):
        return self.stack[-1][2] if self.stack else WHITE

    @property
    def text_color(self):
        return self.stack[-1][3] if self.stack else BLACK

    def handle_starttag(self, tag, attrs):
        attrs = {k.lower(): (v or "") for k, v in attrs}
        if tag == "body":                                 # an unclosed <head> ends here
            while any(e[0] == "head" for e in self.stack):
                self.stack.pop()
        if tag in BLOCK or tag == "br":
            self._write("\n", structural=True)
        if tag == "li":
            self._write("\n- ", structural=True)
        if tag in ("td", "th"):
            self._write(" ", structural=True)
        if tag in VOID:
            return
        me = (tag, set(attrs.get("class", "").lower().split()), attrs.get("id", "").lower() or None)
        chain = [e[4] for e in self.stack] + [me]
        d = {}
        for _, _, parts, decls in self.rules:
            if _selector_matches(parts, chain):
                d.update(decls)
        d.update(_decls(attrs.get("style", "")))
        background = self.background
        bg = d.get("background-color") or d.get("background") or attrs.get("bgcolor", "")
        c = color(bg) if bg else None
        if c is None and bg:
            c = _first_color(bg)
        if c is not None and c[3] > 0:                    # a see-through background shows the one behind
            a = c[3]
            background = tuple(c[i] * a + background[i] * (1 - a) for i in range(3)) + (1.0,)
        text_color = self.text_color
        fg = color(d.get("color") or attrs.get("color", ""))
        if fg is not None:
            text_color = fg
        hidden = (tag in NEVER_SHOWN or "hidden" in attrs or (attrs.get("type") or "").lower() == "hidden"
                  or hidden_by_style(d))
        self.stack.append((tag, hidden, background, text_color, me))
        if tag == "a":
            self.links.append((attrs.get("href", ""), len(self.out)))

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag not in VOID:
            self.handle_endtag(tag)

    def handle_endtag(self, tag):
        if not any(e[0] == tag for e in self.stack):
            return                                        # a stray end tag: ignore
        if tag == "a" and self.links:
            href, at = self.links.pop()
            shown = "".join(self.out[at:])
            if href.lower().startswith(("http://", "https://")) and href not in shown:
                self._write(f" ({href})")
        while self.stack:
            if self.stack.pop()[0] == tag:
                break
        if tag in BLOCK:
            self._write("\n", structural=True)

    def handle_data(self, data):
        self._write(re.sub(r"\s+", " ", data))

    def _write(self, text: str, structural: bool = False):
        if self.hidden:
            return
        if not structural and text.strip() and same_color(self.text_color, self.background):
            return
        self.out.append(text)

    # comments, <!DOCTYPE>, <?...?> and CDATA are never shown
    def handle_comment(self, data):
        pass


def _style_blocks(html: str) -> str:
    """Every <style> block's CSS, wherever it is (read before the text, so a rule placed late still counts)."""
    return "\n".join(re.findall(r"<style\b[^>]*>(.*?)(?:</style\s*>|$)", html or "", flags=re.I | re.S))


def html_to_text(html: str) -> str:
    """The text a person sees in this HTML email, as plain text (links kept as "text (url)")."""
    p = _Text(parse_css(_style_blocks(html)))
    try:
        p.feed(html or "")
        p.close()
    except Exception:                                     # odd HTML: keep what was read so far
        pass
    text = INVISIBLE.sub("", "".join(p.out))
    lines = [re.sub(r"[ \t]+", " ", line).strip() for line in text.split("\n")]
    return re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip()


# ---------------------------------------------------------------- links

_LINK = re.compile(r"(?:\b[a-z][a-z0-9+.-]*://|\bwww\.)[^\s<>\"'()\[\]{}]+"
                   r"|\b(?:[a-z0-9-]+\.)+[a-z]{2,}/[^\s<>\"'()\[\]{}]*", re.IGNORECASE)


def find_links(text: str) -> list[str]:
    """Links in plain text: "scheme://...", "www.…", and "host.name/path" (mail apps make all three clickable)."""
    return [m.group(0).rstrip(".,;:!?") for m in _LINK.finditer(text or "")]


def _split(url: str):
    url = (url or "").strip().replace("\\", "/")           # browsers read "\" as "/" in web links
    return urlsplit(url if "://" in url else "http://" + url)


def link_host(url: str) -> str | None:
    """The host a link opens, lowercase (None if it has none), read the way a browser reads it."""
    try:
        host = _split(url).hostname
    except ValueError:
        return None
    return host.rstrip(".") if host else None


def link_tricks(url: str) -> str:
    """Why a link may fool the reader ("" = nothing): a backslash, or a "name@" part before the host (the reader
    sees a company name, the browser goes elsewhere)."""
    if "\\" in (url or "") or "%5c" in (url or "").lower():
        return "it has a backslash in it"
    try:
        netloc = _split(url).netloc
    except ValueError:
        return "it can't be read"
    if "@" in netloc:
        return 'it has a "name@" part before the site'
    return ""
