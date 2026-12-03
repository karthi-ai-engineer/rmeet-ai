"""
Who an email may go to, and the checks on the email itself (Step 9; decisions 7 and 8). Plain code, no AI: the AI
never writes an address, code turns names into addresses here.

  resolve(["Praga", "omar@thirdwave.example"], directory, company_domains)   one Recipient per item, in order
  check_email(draft, settings, sent_today_by_person, sent_today_company, directory=None)
                                                                             problems in plain words ([] = OK)

Inside the company only (R1): an address must be (1) plain ASCII, (2) on one of the company domains EXACTLY
("thirdwave.example.evil.com" and "thirdwave-example.com" are outside), and (3) a member user in the directory.
Guests, contacts, groups and lists, switched-off accounts and unknown addresses are blocked, each with a reason.
A name that fits two people is "ambiguous": Max asks which one.

`directory` = Graph directory objects (GET /users, ideally with $select=id,displayName,mail,userPrincipalName,
userType,accountEnabled; groups and contacts may be in the same list, told apart by "@odata.type").
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass

from max.mail.text import find_links, hidden_chars, link_host, link_tricks

ADDRESS = re.compile(r"[a-z0-9.!#$%&'*+/=?^_`{|}~-]+@[a-z0-9-]+(\.[a-z0-9-]+)+")
HTML_TAG = re.compile(r"<\s*/?\s*[a-z!][^>]*>", re.IGNORECASE)

REASONS = {
    "outside": "is outside the company (R1 emails go only to people inside the company)",
    "guest": "is a guest, not a member of the company",
    "group": "is a group or mailing list (it could include people outside the company)",
    "disabled": "is an account that is switched off",
    "unknown": "is not in the company directory",
    "invalid": "is not a plain email address",
    "ambiguous": "fits more than one person",
}


@dataclass(frozen=True)
class Recipient:
    """One asked-for name or address. problem "" = OK (address + name filled); else one of REASONS' keys, `reason`
    in plain words, and for "ambiguous" the (name, address) candidates."""
    asked: str
    address: str = ""
    name: str = ""
    problem: str = ""
    reason: str = ""
    candidates: tuple = ()

    @property
    def ok(self) -> bool:
        return not self.problem


def _norm(s: str) -> str:
    return re.sub(r"\s+", " ", unicodedata.normalize("NFKC", s or "")).strip().casefold()


def _domain_ok(address: str, company_domains) -> bool:
    return address.isascii() and address.rsplit("@", 1)[-1] in {d.lower() for d in company_domains}


def _kind(entry: dict) -> str:
    t = (entry.get("@odata.type") or "").lower()
    if t.endswith(".group") or "grouptypes" in {k.lower() for k in entry}:
        return "group"
    if t.endswith(".orgcontact") or t.endswith(".contact"):
        return "contact"
    return "user"


def _addresses(entry: dict) -> set[str]:
    return {a.strip().lower() for a in (entry.get("mail"), entry.get("userPrincipalName")) if a}


def _check(asked: str, entry: dict, company_domains) -> Recipient:
    """Is this directory entry someone an email may go to?"""
    name = entry.get("displayName") or ""
    address = (entry.get("mail") or entry.get("userPrincipalName") or "").strip().lower()
    kind = _kind(entry)
    upn = (entry.get("userPrincipalName") or "").lower()
    if kind == "group":
        problem = "group"
    elif kind == "contact":
        problem = "outside"
    elif (entry.get("userType") or "Member").lower() == "guest" or "#ext#" in upn:
        problem = "guest"
    elif entry.get("accountEnabled") is False:
        problem = "disabled"
    elif not address or not _domain_ok(address, company_domains):
        problem = "outside"
    else:
        return Recipient(asked, address, name)
    return Recipient(asked, address, name, problem, f"{name or address} {REASONS[problem]}")


def _blocked(asked: str, problem: str, who: str = "") -> Recipient:
    return Recipient(asked, problem=problem, reason=f"{who or asked} {REASONS[problem]}")


def _one(item: str, directory: list[dict], company_domains) -> Recipient:
    asked = item
    text = (item or "").strip()
    m = re.search(r"<([^<>]*@[^<>]*)>", text)             # "Praga Sundar <praga@thirdwave.example>"
    if m:
        text = m.group(1).strip()
    if "@" in text:
        address = text.lower()
        if not address.isascii() or not ADDRESS.fullmatch(address):
            return _blocked(asked, "invalid")
        if not _domain_ok(address, company_domains):
            return _blocked(asked, "outside", address)
        found = [e for e in directory if address in _addresses(e)]
        if not found:
            return _blocked(asked, "unknown", address)
        return _check(asked, found[0], company_domains)

    q = _norm(text)
    if not q:
        return _blocked(asked, "invalid")
    exact = [e for e in directory if _norm(e.get("displayName")) == q]
    if not exact:
        exact = [e for e in directory if q in _norm(e.get("displayName")).split(" ")
                 or any(a.split("@")[0] == q for a in _addresses(e))]
    if not exact:
        return _blocked(asked, "unknown")
    if len(exact) > 1:
        people = tuple((e.get("displayName") or "", (e.get("mail") or e.get("userPrincipalName") or "").lower())
                       for e in exact)
        return Recipient(asked, problem="ambiguous", reason=f'"{text}" {REASONS["ambiguous"]}: '
                         + ", ".join(n for n, _ in people), candidates=people)
    return _check(asked, exact[0], company_domains)


def resolve(names_or_addresses: list[str], directory: list[dict], company_domains) -> list[Recipient]:
    """Each name or address -> a Recipient (in the same order): an inside address, or a clear problem."""
    return [_one(item, directory, company_domains) for item in names_or_addresses]


# ---------------------------------------------------------------- the email itself

@dataclass(frozen=True)
class Draft:
    """The email as shown on the card (addresses already resolved). Plain text body, without the footer."""
    to: tuple = ()
    cc: tuple = ()
    subject: str = ""
    body: str = ""
    bcc: tuple = ()
    attachments: tuple = ()


def check_email(draft: Draft | dict, settings, sent_today_by_person: int, sent_today_company: int,
                directory: list[dict] | None = None) -> list[str]:
    """Every rule the email breaks, in plain words ([] = it may go on the card / be sent). `settings` = the limits
    (uses [mail]); the two counts = emails already sent through Max today by the asker / by everyone. With
    `directory` (Graph directory objects, as for resolve), every To / Cc address must also be a member there: a
    guest, group, switched-off or unknown address is a problem."""
    d = Draft(**draft) if isinstance(draft, dict) else draft
    m = settings.mail
    out = []
    people = {a.strip().lower() for a in (*d.to, *d.cc) if a and a.strip()}
    if not people:
        out.append("Add at least one person to send it to.")
    if len(people) > m.max_recipients:
        out.append(f"Too many people: at most {m.max_recipients} on one email (this one has {len(people)}).")
    for a in sorted(people):
        if not ADDRESS.fullmatch(a) or not _domain_ok(a, m.company_domains):
            out.append(f"{a} {REASONS['outside']}.")
        elif directory is not None:
            r = _one(a, directory, m.company_domains)
            if not r.ok:
                out.append(f"{a} {REASONS[r.problem]}.")
    if d.bcc:
        out.append("No BCC: everyone on the email is shown on the card.")
    if d.attachments:
        out.append("No attachments: share a link to the file in Teams instead.")
    if not (d.subject or "").strip():
        out.append("The subject is empty.")
    if not (d.body or "").strip():
        out.append("The email is empty.")
    if len(d.body or "") > m.max_body_chars:
        out.append(f"The email is too long: at most {m.max_body_chars} characters (this one has {len(d.body)}).")
    if HTML_TAG.search(d.body or "") or HTML_TAG.search(d.subject or ""):
        out.append("Plain text only (no HTML).")
    if hidden_chars(d.body) or hidden_chars(d.subject):
        out.append("The text has hidden characters in it.")
    for link in find_links(f"{d.subject}\n{d.body}"):
        host = link_host(link)
        scheme = link.split("://")[0].lower() if "://" in link else "http"
        trick = link_tricks(link)
        if trick:
            out.append(f"Links may only go to company sites, written plainly ({trick}): {link}")
        elif scheme not in ("http", "https") or host not in m.allowed_link_hosts:
            out.append(f"Links may only go to company sites: {link}")
    if m.per_person_per_day == 0 or m.company_per_day == 0:
        out.append("Sending email through Max is turned off in the settings.")
    else:
        if sent_today_by_person >= m.per_person_per_day:
            out.append(f"You've sent {sent_today_by_person} emails through Max today; the most is "
                       f"{m.per_person_per_day} a day.")
        if sent_today_company >= m.company_per_day:
            out.append(f"The company has sent {sent_today_company} emails through Max today; the most is "
                       f"{m.company_per_day} a day.")
    return out
