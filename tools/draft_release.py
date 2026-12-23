#!/usr/bin/env python3
"""Turn one submission into a clean draft release with a private preview link.

Usage:
  python3 tools/draft_release.py submission.json [--date YYYY-MM-DD] [--image images/file.jpg]

submission.json holds one row from the "Asset Arena Wire Submissions" sheet, keyed by the
sheet's column names (Headline, Subheadline, Organization, Website, Category, Dateline,
Requested date, Body, About, Media contact, Plan, Contact name, Email, Image caption).

What it does:
  - strips press release boilerplate from the body (FOR IMMEDIATE RELEASE, the media
    contact block, a repeated headline and subheadline, ### end marks)
  - pulls the dateline out of the first paragraph ("TAMPA, Fla., Dec. 2, 2026, ...")
  - rejoins hard-wrapped lines into paragraphs and keeps bullet points
  - replaces em and en dashes (house style) and turns bare URLs into links
  - writes releases/<date>-<slug>.json with status "draft" and a random preview_token

Standard library only. Read the draft before sending it: this cleans the text, it does
not check facts or add the links a company's own site has. See docs/RELEASE_WORKFLOW.md.
"""
import json
import re
import secrets
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RELEASES = ROOT / "releases"
CONFIG = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))

BOILERPLATE = re.compile(
    r"^(for immediate release|media contact:?|press contact:?|contact:?|###|-30-|# # #|ends)\s*$", re.I)
CONTACT_LINE = re.compile(r"(@|\b(c|m|p|t|tel|phone|cell)\.?\s*:?\s*\+?\d[\d .()-]{6,})", re.I)
DATELINE = re.compile(
    r"^\s*([A-Z][A-Za-z .'-]{1,40}?(?:,\s*[A-Z][A-Za-z.]{1,15})?)\s*[\u2013\u2014,-]+\s*"
    r"((?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec)[a-z]*\.?\s+\d{1,2},\s+\d{4})\s*[\u2013\u2014,-]+\s*")
URL = re.compile(r"(?<![\(\[/])\b(?:https?://|www\.)[^\s)\]]+")
BULLET = re.compile(r"^\s*[•●▪◦\-\*]\s+")


def slugify(s):
    s = s.lower().replace("&", "and")
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-")[:80].strip("-")


def no_dashes(s):
    s = re.sub(r"\s*[\u2013\u2014]\s*", ", ", s)
    return re.sub(r",\s*,", ",", s)


def linkify(s):
    def rep(m):
        url = m.group(0).rstrip(".,;")
        tail = m.group(0)[len(url):]
        label = re.sub(r"^https?://(www\.)?", "", url).rstrip("/")
        href = url if url.startswith("http") else "https://" + url
        return f"[{label}]({href}){tail}"
    return URL.sub(rep, s)


def norm(s):
    return re.sub(r"[^a-z0-9]+", " ", str(s or "").lower()).strip()


END_MARK = re.compile(r"^\s*(###|# # #|-30-|ends)\s*$", re.I)
ABOUT_HEAD = re.compile(r"^about\s+(.{2,80})$", re.I)
TERMINAL = ('.', '!', '?', ':', '"', '”', "'", '’', ')')


def strip_header(text, headline, subheadline):
    """Drop the release header line by line: FOR IMMEDIATE RELEASE, the media contact block,
    and the headline and subheadline repeated at the top of the text."""
    skip = {norm(headline), norm(subheadline)} - {""}
    keep, in_contact = [], False
    for raw in str(text or "").replace("\r\n", "\n").replace("\r", "\n").split("\n"):
        line = raw.strip()
        if BOILERPLATE.match(line):
            in_contact = line.lower().startswith(("media contact", "press contact", "contact"))
            continue
        if line and norm(line) in skip:
            in_contact = False
            continue
        if in_contact and line and len(line) < 80:
            continue
        if line:
            in_contact = False
        keep.append(raw)
    return "\n".join(keep)


def lines_to_paragraphs(text):
    """Rejoin hard-wrapped lines. A line that ends a sentence ends its paragraph."""
    text = str(text or "").replace("\r\n", "\n").replace("\r", "\n")
    out, cur = [], ""
    for raw in text.split("\n"):
        line = raw.strip()
        if not line:
            if cur:
                out.append(cur)
            cur = ""
            continue
        starts_new = BULLET.match(line) or ABOUT_HEAD.match(line) or END_MARK.match(line) or BOILERPLATE.match(line)
        if cur and not starts_new and not cur.endswith(TERMINAL) and not ABOUT_HEAD.match(cur) and not BOILERPLATE.match(cur):
            cur = cur + line if cur.endswith("-") and not cur.endswith(" -") else cur + " " + line
        else:
            if cur:
                out.append(cur)
            cur = "• " + BULLET.sub("", line) if BULLET.match(line) else line
    if cur:
        out.append(cur)
    return out


def clean_body(sub):
    """Returns body paragraphs, a dateline found in the text, about sections and warnings."""
    paras = lines_to_paragraphs(strip_header(sub.get("Body"), sub.get("Headline"), sub.get("Subheadline")))
    skip = {norm(sub.get("Headline")), norm(sub.get("Subheadline"))}
    body, abouts, warnings = [], [], []
    in_contact, dateline, about = False, "", None
    for i, p in enumerate(paras):
        if END_MARK.match(p):
            tail = " ".join(paras[i + 1:])
            if re.search(r"\bLINK\b", tail):
                warnings.append("The text after ### has LINK placeholders (media assets). Ask the company for the real links.")
            elif tail.strip():
                warnings.append("Dropped text after the ### end mark: " + tail[:200])
            break
        if BOILERPLATE.match(p):
            in_contact = p.strip().lower().startswith(("media contact", "press contact", "contact"))
            continue
        if norm(p) in skip:
            in_contact = False
            continue
        if in_contact and (CONTACT_LINE.search(p) or len(p) < 60):
            continue  # name, email and phone lines under "Media contact"
        in_contact = False
        head = ABOUT_HEAD.match(p)
        if head and not p.endswith("."):
            about = {"name": no_dashes(head.group(1).strip()), "text": ""}
            abouts.append(about)
            continue
        if about is not None:
            about["text"] = (about["text"] + " " + linkify(no_dashes(p))).strip()
            continue
        if not body and not dateline:
            m = DATELINE.match(p)
            if m:
                dateline = m.group(1).strip()
                p = p[m.end():]
        body.append(linkify(no_dashes(p)).strip())
    return body, dateline, [a for a in abouts if a["text"]], warnings


def about_sections(text, org):
    """Turn the About column into sections. "About X" lines start a new section."""
    sections, cur = [], None
    for para in lines_to_paragraphs(text):
        head = ABOUT_HEAD.match(para)
        if head and not para.endswith("."):
            cur = {"name": no_dashes(head.group(1).strip()), "text": ""}
            sections.append(cur)
            continue
        if cur is None:
            cur = {"name": org, "text": ""}
            sections.append(cur)
        cur["text"] = (cur["text"] + " " + linkify(no_dashes(para))).strip()
    return [x for x in sections if x["text"]]


def contact_from(sub):
    media = str(sub.get("Media contact") or "")
    lines = [l.strip() for l in media.splitlines() if l.strip() and not re.match(r"^(media|press)?\s*contacts?:?$", l.strip(), re.I)]
    email = re.search(r"[^\s@,;<>]+@[^\s@,;<>]+\.[^\s@,;<>]+", media)
    phone = re.search(r"\+?\d[\d .()-]{6,}\d", media)
    name = ""
    for i, line in enumerate(lines):
        if email and email.group(0) in line:
            name = line.replace(email.group(0), " ")
            if phone:
                name = name.replace(phone.group(0), " ")
            name = re.sub(r"\b[CMPT]\.\s*$", "", re.sub(r"[,;|]+", " ", name)).strip()
            if not name and i > 0 and "@" not in lines[i - 1]:
                name = lines[i - 1]
            break
    return {
        "name": name or str(sub.get("Contact name") or ""),
        "organization": str(sub.get("Organization") or ""),
        "email": email.group(0) if email else str(sub.get("Email") or ""),
        "phone": phone.group(0) if phone else "",
    }


def main(argv):
    if not argv or argv[0].startswith("-"):
        print(__doc__)
        return 1
    sub = json.loads(Path(argv[0]).read_text(encoding="utf-8"))
    opts = dict(zip(argv[1::2], argv[2::2]))
    if not str(sub.get("Headline") or "").strip() or not str(sub.get("Body") or "").strip():
        print("This submission has no headline or no release text yet. Nothing to draft.", file=sys.stderr)
        return 1
    body, found_dateline, found_abouts, warnings = clean_body(sub)
    req = str(sub.get("Requested date") or "")
    when = opts.get("--date") or (req if re.match(r"^\d{4}-\d{2}-\d{2}$", req) else date.today().isoformat())
    headline = no_dashes(str(sub.get("Headline") or "").strip())
    category = str(sub.get("Category") or "")
    if category not in CONFIG["categories"]:
        print(f"Warning: category '{category}' is not in config.json. Fix it in the draft.", file=sys.stderr)
    org = str(sub.get("Organization") or "").strip()
    about = about_sections(sub.get("About"), org)
    release = {
        "slug": slugify(headline),
        "status": "draft",
        "preview_token": secrets.token_hex(12),
        "date": when,
        "dateline": (str(sub.get("Dateline") or "").strip() or found_dateline).upper(),
        "category": category,
        "organization": {"name": org, "url": str(sub.get("Website") or "").strip()},
        "founding_member": "founding" in str(sub.get("Plan") or "").lower(),
        "headline": headline,
        "subheadline": no_dashes(str(sub.get("Subheadline") or "").strip()),
        "body": body,
        "about": about or found_abouts,
        "contact": contact_from(sub),
        "tags": [],
    }
    if opts.get("--image"):
        release["image"] = {"src": opts["--image"], "alt": headline,
                            "caption": no_dashes(str(sub.get("Image caption") or ""))}
    used = {json.loads(f.read_text(encoding="utf-8")).get("slug") for f in RELEASES.glob("*.json")}
    if release["slug"] in used:
        release["slug"] = (release["slug"][:69] + "-" + when.replace("-", "")).strip("-")
    path = RELEASES / f"{when}-{release['slug']}.json"
    if path.exists():
        print(f"{path.relative_to(ROOT)} already exists. Edit it instead.", file=sys.stderr)
        return 1
    path.write_text(json.dumps(release, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    base = CONFIG["base_url"].rstrip("/")
    print(f"Wrote {path.relative_to(ROOT)}")
    print(f"Preview link: {base}/preview/{release['preview_token']}/")
    print("NOT LIVE YET. This link is a 404 until the draft is committed and merged (step 5).")
    print("Merge it now, open the link and see the release, and only then email it.")
    for w in warnings:
        print("Check: " + w)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
