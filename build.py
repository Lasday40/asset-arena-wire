#!/usr/bin/env python3
"""Build the Asset Arena Wire static site.

Reads config.json, partners.json and every releases/*.json file, validates
them, and writes the full site into _site/ (homepage, release pages, category,
sport and topic pages, submit page, feeds page, main, category, sport, topic
and per partner RSS feeds, unlisted partner section pages, sitemap, Google
News sitemap). Standard library only.

A release has one main category, up to two more_categories, and optional
sports and topics. It shows up on every page and feed it matches.

Usage:
  python3 build.py            build published releases into _site/
  python3 build.py --drafts   also build releases with status "draft" (local preview)
  python3 build.py --check    validate releases only, write nothing
"""
import hashlib
import html
import json
import re
import shutil
import sys
from datetime import date, datetime, timedelta, timezone
from email.utils import format_datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "_site"
RELEASES_DIR = ROOT / "releases"
IMAGES_DIR = RELEASES_DIR / "images"
IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".webp"}
ASSETS_DIR = ROOT / "assets"
POSTS_DIR = ROOT / "posts"
POST_REQUIRED = ["date", "category", "url", "excerpt"]
LINKEDIN_RE = re.compile(r"^https://(www\.)?linkedin\.com/")

REQUIRED = ["slug", "status", "date", "category", "organization", "headline", "body", "contact"]
STATUSES = {"published", "draft"}
SLUG_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
PREVIEW_RE = re.compile(r"^[a-z0-9]{16,64}$")
PREVIEWS = []  # drafts with a preview_token, built to unlisted /preview/<token>/ pages
FAQ_LIVE = False  # set in main(): True once faq.json has status "published"
BANNED_DASHES = ("\u2013", "\u2014")  # en dash, em dash: house style forbids both
MAX_MORE_CATEGORIES = 2
PARTNERS_FILE = ROOT / "partners.json"
CODE_RE = re.compile(r"^[a-z0-9]{20,64}$")
LIVE = {"sports": set(), "topics": set()}  # sports and topics with a published release get a page and feed
PARTNER_FORMATS = ("RSS feed", "Weekly section", "Pick and post")
SECTION_STYLES = ("full", "compact")
# Partner types for the /partners/ cards: label on the card, the group it sits in once the
# page has PARTNER_SECTIONS_AT or more listed partners, and the line at the bottom of the card.
PARTNER_TYPES = {
    "newsletter": ("Newsletter", "Newsletters", "Read the newsletter"),
    "podcast": ("Podcast", "Podcasts and video", "Watch the show"),
    "site": ("News site", "News sites", "Visit the site"),
    "community": ("Community", "Communities and media", "Visit the community"),
    "media": ("Media brand", "Communities and media", "Visit the site"),
}
PARTNER_SECTIONS_AT = 9  # group the partner cards by type once this many partners are listed
PARTNER_LOGO_STACK = 6  # logos shown in the closing call to action on /partners/
# Line icons for the ground rules on /partners/ (24px grid, drawn in currentColor).
_RULE_SVG = ('<svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" '
             'stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round">{}</svg>')
RULE_ICONS = {
    "tag": _RULE_SVG.format('<path d="M3.5 12.2V4.5a1 1 0 0 1 1-1h7.7l8.3 8.3a1 1 0 0 1 0 1.4l-7.3 7.3a1 1 0 0 1-1.4 0z"/>'
                            '<circle cx="8" cy="8" r="1.4"/>'),
    "link": _RULE_SVG.format('<rect x="2.8" y="11.9" width="12.4" height="6.2" rx="3.1" transform="rotate(-45 9 15)"/>'
                             '<rect x="8.8" y="5.9" width="12.4" height="6.2" rx="3.1" transform="rotate(-45 15 9)"/>'),
    "skip": _RULE_SVG.format('<path d="M5.5 5.5v13l9.5-6.5z"/><path d="M18.5 5.5v13"/>'),
    "check": _RULE_SVG.format('<circle cx="12" cy="12" r="8.6"/><path d="M8.2 12.3l2.6 2.6 5-5.2"/>'),
}
DEFAULT_SECTION_TITLE = "Press releases via Asset Arena Wire"
DEFAULT_SECTION_NOTE = "Press releases supplied by the companies named, via Asset Arena Wire."

# What each partner's newsletter or site runs on. "label" matches the partner form;
# "feed" means the tool can pull an RSS feed on its own; "steps" is the setup on their section page.
PLATFORMS = {
    "beehiiv-pro": {"label": "beehiiv (Pro or Enterprise plan)", "name": "beehiiv Pro", "feed": True, "steps": [
        "In beehiiv, open Settings, then RSS, and add your feed link below as a new external feed under RSS Ingestion.",
        "In each post, type /rss, pick the Asset Arena Wire feed and choose how many releases to show.",
        "Rather pick releases by hand? Tick them below, click Copy HTML and paste into an HTML snippet block.",
    ]},
    "beehiiv": {"label": "beehiiv (another plan)", "name": "beehiiv", "feed": False, "steps": [
        "Tick the releases you want for this issue.",
        "On a paid plan, add an HTML snippet block from the Embeds menu and paste with Copy HTML.",
        "On the free plan, click Copy section and paste straight into your post.",
    ]},
    "substack": {"label": "Substack", "feed": False, "steps": [
        "Tick the releases you want for this issue.",
        "Click Copy section and paste into your post. Headlines and links come with it.",
    ]},
    "mailchimp": {"label": "Mailchimp", "feed": True, "steps": [
        "In a regular campaign, add a Code block where the section should go.",
        "Paste the Mailchimp snippet below into it. Mailchimp fills in the newest releases from your feed when the campaign sends.",
        "Change $count=5 in the snippet to show more or fewer releases.",
    ]},
    "kit": {"label": "Kit", "feed": False, "steps": [
        "Tick the releases you want for this issue.",
        "Click Copy section and paste into your broadcast.",
    ]},
    "ghost": {"label": "Ghost", "feed": False, "steps": [
        "Tick the releases you want for this issue.",
        "Add an HTML card to your post and paste with Copy HTML.",
    ]},
    "wordpress": {"label": "WordPress", "feed": True, "steps": [
        "For a news page or sidebar, add an RSS block with your feed link below. It updates on its own.",
        "To publish releases as posts, use a feed plugin with the same feed link.",
        "For a single roundup post, tick releases below and paste with Copy section.",
    ]},
    "linkedin": {"label": "LinkedIn newsletter", "feed": False, "steps": [
        "Tick the releases you want for this edition.",
        "Click Copy section and paste into your newsletter article.",
    ]},
    "social": {"label": "Social media only", "name": "social media", "feed": False, "steps": [
        "Pick a release below and click Copy link.",
        "Share the link with a line in your own words, and say it's a press release.",
    ]},
    "other": {"label": "Something else", "name": "your newsletter or site", "feed": False, "steps": [
        "Tick the releases you want for this issue.",
        "Click Copy section and paste into your newsletter or site, or use Copy HTML if your tool has an HTML block.",
        "If your tool can read RSS, use your feed link below instead.",
    ]},
}


# ---------------------------------------------------------------- helpers

def esc(s):
    return html.escape(str(s or ""), quote=True)


def slugify(s):
    s = s.lower().replace("&", "and").replace("'", "").replace("\u2019", "")
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-")


def inline(text):
    """Escape text, then allow **bold**, [label](https://url) and [label](mailto:address) only."""
    t = esc(text)
    t = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", t)
    t = re.sub(
        r"\[([^\]]+)\]\((https?://[^)\s]+)\)",
        r'<a href="\2" target="_blank" rel="noopener">\1</a>',
        t,
    )
    t = re.sub(r"\[([^\]]+)\]\((mailto:[^)\s@]+@[^)\s]+)\)", r'<a href="\2">\1</a>', t)
    return t


def contact_list(r):
    """A release's contact is one object or a list of them."""
    c = r["contact"]
    return [x for x in (c if isinstance(c, list) else [c]) if isinstance(x, dict)]


def plain(text):
    """Inline markup stripped back to plain text, for sections partners paste."""
    t = re.sub(r"\*\*(.+?)\*\*", r"\1", str(text or ""))
    return re.sub(r"\[([^\]]+)\]\(((?:https?://|mailto:)[^)\s]+)\)", r"\1", t)


def rel_categories(r):
    """The main category first, then up to two more. A release appears in all of them."""
    return [r["category"]] + [c for c in r.get("more_categories", []) if c != r["category"]]


def nice_date(d):
    return d.strftime("%B %-d, %Y")


def walk_strings(obj):
    if isinstance(obj, str):
        yield obj
    elif isinstance(obj, dict):
        for v in obj.values():
            yield from walk_strings(v)
    elif isinstance(obj, list):
        for v in obj:
            yield from walk_strings(v)


# ---------------------------------------------------------------- loading

def load_config():
    return json.loads((ROOT / "config.json").read_text(encoding="utf-8"))


def load_releases(cfg, include_drafts):
    errors, releases, seen = [], [], {}
    categories = set(cfg["categories"])
    for path in sorted(RELEASES_DIR.glob("*.json")):
        name = path.name
        try:
            r = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as e:
            errors.append(f"{name}: invalid JSON ({e})")
            continue
        missing = [k for k in REQUIRED if not r.get(k)]
        if missing:
            errors.append(f"{name}: missing {', '.join(missing)}")
            continue
        if not SLUG_RE.match(r["slug"]):
            errors.append(f"{name}: slug must be lowercase words joined by hyphens")
        if r["slug"] in seen:
            errors.append(f"{name}: slug '{r['slug']}' already used by {seen[r['slug']]}")
        seen[r["slug"]] = name
        if r["status"] not in STATUSES:
            errors.append(f"{name}: status must be one of {sorted(STATUSES)}")
        if r["category"] not in categories:
            errors.append(f"{name}: category '{r['category']}' is not in config.json")
        errors += check_tags(r, name, cfg)
        try:
            r["_date"] = date.fromisoformat(r["date"])
        except ValueError:
            errors.append(f"{name}: date must be YYYY-MM-DD")
            continue
        if not isinstance(r["body"], list) or not all(isinstance(p, str) for p in r["body"]):
            errors.append(f"{name}: body must be a list of paragraph strings")
        img = r.get("image")
        if img:
            src = img.get("src", "") if isinstance(img, dict) else ""
            if not src.startswith("images/") or Path(src).suffix.lower() not in IMAGE_EXTS:
                errors.append(f"{name}: image.src must be images/<file>.jpg|png|webp")
            elif not (RELEASES_DIR / src).is_file():
                errors.append(f"{name}: image file releases/{src} not found")
            elif not img.get("alt"):
                errors.append(f"{name}: image.alt is required (describe the image)")
        if not r["organization"].get("name"):
            errors.append(f"{name}: organization.name is required")
        for s in walk_strings(r):
            if any(ch in s for ch in BANNED_DASHES):
                errors.append(f"{name}: contains an em or en dash; use a comma, colon or hyphen")
                break
        token = r.get("preview_token")
        if token is not None and not PREVIEW_RE.match(str(token)):
            errors.append(f"{name}: preview_token must be 16 to 64 lowercase letters or digits")
        if r["status"] == "draft" and token:
            PREVIEWS.append(r)
        if r["status"] == "published" or include_drafts:
            releases.append(r)
    releases.sort(key=lambda r: (r["_date"], r["headline"]), reverse=True)
    return releases, errors


def check_list(value, allowed, label, name, most=None):
    """A list of names that must all appear in config.json."""
    if not isinstance(value, list) or not all(isinstance(v, str) for v in value):
        return [f"{name}: {label} must be a list of names"]
    errors = []
    bad = [v for v in value if v not in allowed]
    if bad:
        errors.append(f"{name}: {label} has {', '.join(bad)}, which config.json does not list")
    if len(set(value)) != len(value):
        errors.append(f"{name}: {label} lists the same name twice")
    if most is not None and len(value) > most:
        errors.append(f"{name}: {label} takes at most {most}")
    return errors


def check_tags(r, name, cfg):
    errors = check_list(r.get("more_categories", []), set(cfg["categories"]), "more_categories", name, MAX_MORE_CATEGORIES)
    if r.get("category") in r.get("more_categories", []):
        errors.append(f"{name}: more_categories repeats the main category")
    errors += check_list(r.get("sports", []), set(cfg.get("sports", [])), "sports", name, 3)
    errors += check_list(r.get("topics", []), set(cfg.get("topics", [])), "topics", name, 5)
    return errors


def load_partners(cfg):
    """Distribution partners, from partners.json.

    The repo is public, so this file holds only what a partner shows the world:
    never an email address, a private note or their numbers.
    """
    if not PARTNERS_FILE.exists():
        return [], []
    try:
        data = json.loads(PARTNERS_FILE.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        return [], [f"partners.json: invalid JSON ({e})"]
    if not isinstance(data, list):
        return [], ["partners.json: must be a list of partners"]
    errors, partners, ids, codes = [], [], set(), set()
    for n, p in enumerate(data):
        name = f"partners.json[{n}]"
        if not isinstance(p, dict) or not all(p.get(k) for k in ("id", "name", "code")):
            errors.append(f"{name}: needs id, name and code")
            continue
        name = f"partners.json ({p['name']})"
        if not SLUG_RE.match(p["id"]) or p["id"] in ids:
            errors.append(f"{name}: id must be a unique slug, like suits-and-hoodies")
        if not CODE_RE.match(p["code"]) or p["code"] in codes:
            errors.append(f"{name}: code must be 20 to 64 lowercase letters or digits, unique (tools/add_partner.py makes one)")
        ids.add(p["id"])
        codes.add(p["code"])
        if p.get("url") and not str(p["url"]).startswith("https://"):
            errors.append(f"{name}: url must start with https://")
        if p.get("listed") and not (p.get("url") and p.get("description")):
            errors.append(f"{name}: a listed partner needs a url and a description")
        errors += check_list(p.get("categories", []), set(cfg["categories"]), "categories", name)
        errors += check_list(p.get("sports", []), set(cfg.get("sports", [])), "sports", name)
        errors += check_list(p.get("topics", []), set(cfg.get("topics", [])), "topics", name)
        if p.get("platform", "other") not in PLATFORMS:
            errors.append(f"{name}: platform must be one of {', '.join(PLATFORMS)}")
        if p.get("format", "Weekly section") not in PARTNER_FORMATS:
            errors.append(f"{name}: format must be one of {', '.join(PARTNER_FORMATS)}")
        if p.get("style", "full") not in SECTION_STYLES:
            errors.append(f"{name}: style must be full or compact")
        if p.get("type") and p["type"] not in PARTNER_TYPES:
            errors.append(f"{name}: type must be one of {', '.join(PARTNER_TYPES)}")
        logo = p.get("logo", "")
        if logo and not (logo.startswith("https://") or (ROOT / logo).is_file()):
            errors.append(f"{name}: logo must be an https link or a file in this repo, like assets/partners/{p['id']}.png")
        cadence = p.get("cadence_days", 7)
        if not isinstance(cadence, int) or not 1 <= cadence <= 31:
            errors.append(f"{name}: cadence_days must be a whole number from 1 to 31")
        for s in walk_strings(p):
            if any(ch in s for ch in BANNED_DASHES) or re.search(r"[^\s@]+@[^\s@]+\.[a-z]{2,}", s):
                errors.append(f"{name}: no em or en dashes, and no email addresses (this file is public)")
                break
        partners.append(p)
    return partners, errors


def partner_match(p, r):
    """Does release r belong in partner p's feed and section?

    Any of their categories or topics (neither listed means everything),
    narrowed to their sports when they cover specific sports.
    """
    cats, tops = set(p.get("categories") or []), set(p.get("topics") or [])
    if cats or tops:
        hit = bool(cats & set(rel_categories(r))) or bool(tops & set(r.get("topics", [])))
    else:
        hit = True
    if p.get("sports"):
        hit = hit and bool(set(p["sports"]) & set(r.get("sports", [])))
    return hit


def partner_utm(p):
    return f"utm_source={p['id']}&utm_medium=partner&utm_campaign=asset-arena-wire"


def load_posts(cfg):
    """LinkedIn posts by David, shown as commentary on category pages. Not releases."""
    errors, posts = [], []
    categories = set(cfg["categories"])
    if not POSTS_DIR.is_dir():
        return posts, errors
    for path in sorted(POSTS_DIR.glob("*.json")):
        name = "posts/" + path.name
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as e:
            errors.append(f"{name}: invalid JSON ({e})")
            continue
        for n, p in enumerate(data if isinstance(data, list) else [data]):
            err = check_post(p, f"{name}[{n}]", categories)
            if err:
                errors += err
            else:
                posts.append(p)
    posts.sort(key=lambda p: p["_date"], reverse=True)
    return posts, errors


def check_post(p, name, categories):
    errors = []
    missing = [k for k in POST_REQUIRED if not p.get(k)]
    if missing:
        return [f"{name}: missing {', '.join(missing)}"]
    if p["category"] not in categories:
        errors.append(f"{name}: category '{p['category']}' is not in config.json")
    if not LINKEDIN_RE.match(p["url"]):
        errors.append(f"{name}: url must be a linkedin.com link")
    try:
        p["_date"] = date.fromisoformat(p["date"])
    except ValueError:
        return errors + [f"{name}: date must be YYYY-MM-DD"]
    for s in walk_strings(p):
        if any(ch in s for ch in BANNED_DASHES):
            errors.append(f"{name}: contains an em or en dash; use a comma, colon or hyphen")
            break
    return errors


def post_list(posts, limit=None):
    if not posts:
        return ""
    cards = []
    for p in posts[:limit]:
        title = f'<h3>{esc(p["title"])}</h3>' if p.get("title") else ""
        cards.append(f"""<article class="post">
  <div class="item-meta"><time datetime="{p['date']}">{nice_date(p['_date'])}</time><span class="chip chip-muted">Commentary</span></div>
  {title}
  <p>{esc(p['excerpt'])}</p>
  <a class="post-link" href="{esc(p['url'])}" target="_blank" rel="noopener">Read on LinkedIn</a>
</article>""")
    return '<div class="posts">' + "\n".join(cards) + "</div>"


# ---------------------------------------------------------------- layout

def asset_version(name):
    """Short content hash so browsers refetch an asset whenever it changes."""
    return hashlib.sha1((ASSETS_DIR / name).read_bytes()).hexdigest()[:8]


FONTS = (
    '<link rel="preconnect" href="https://fonts.googleapis.com">'
    '<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>'
    '<link href="https://fonts.googleapis.com/css2?family=Newsreader:opsz,wght@6..72,500;6..72,600;6..72,700'
    '&family=IBM+Plex+Sans:wght@400;500;600&family=IBM+Plex+Mono:wght@500&display=swap" rel="stylesheet">'
)


# ---------------------------------------------------------------- release tracking

# Counts views and clicks out on release pages, and partner copies on section pages, for release
# reports. Hits go to the Members script (config "members_endpoint") into the Hits tab of the
# Members sheet. No cookies: a random id in localStorage counts unique visitors.
TRACK_JS = r"""
(function () {
  var E = __ENDPOINT__, T = __TRACK__;
  if (!E || !navigator.sendBeacon) return;
  var ua = navigator.userAgent || '';
  if (navigator.webdriver || /bot|crawl|spider|slurp|preview|headless|lighthouse|facebookexternalhit/i.test(ua)) return;
  var vid = '';
  try {
    vid = localStorage.getItem('aaw_v');
    if (!vid) { vid = Math.random().toString(36).slice(2) + Date.now().toString(36); localStorage.setItem('aaw_v', vid); }
  } catch (e) {}
  var q = new URLSearchParams(location.search), ref = '';
  try { ref = document.referrer ? new URL(document.referrer).hostname : ''; } catch (e) {}
  if (ref === location.hostname) ref = '';
  function send(o) {
    o.action = 'hit'; o.page = location.pathname; o.v = vid; o.ref = ref;
    o.source = q.get('utm_source') || ''; o.medium = q.get('utm_medium') || '';
    try { navigator.sendBeacon(E, JSON.stringify(o)); } catch (e) {}
  }
  window.aawHit = send;
  if (T.kind !== 'release') return;
  var seen = false;
  try { seen = sessionStorage.getItem('aaw_seen' + location.pathname); sessionStorage.setItem('aaw_seen' + location.pathname, '1'); } catch (e) {}
  if (!seen) send({kind: 'view', release: T.slug});
  document.addEventListener('click', function (e) {
    var a = e.target.closest ? e.target.closest('a[href]') : null;
    if (!a) return;
    var u; try { u = new URL(a.href, location.href); } catch (x) { return; }
    if (u.hostname === location.hostname || !/^https?:$/.test(u.protocol)) return;
    send({kind: 'click', release: T.slug, target: u.href.slice(0, 300)});
  }, true);
})();
"""


def track_script(cfg, track):
    """The tracking snippet for a page, or "" when there is no endpoint."""
    endpoint = cfg.get("members_endpoint", "")
    if not endpoint:
        return ""
    js = TRACK_JS.replace("__ENDPOINT__", json.dumps(endpoint)).replace("__TRACK__", json.dumps(track))
    return "<script>" + js.replace("</", "<\\/") + "</script>"


def page(cfg, *, title, description, rel, body, path, og_type="website", extra_head="", og_image=None, tail=""):
    canonical = cfg["base_url"].rstrip("/") + "/" + path
    og_image = og_image or cfg["base_url"].rstrip("/") + "/assets/asset-arena-wire-icon.png"
    card = "summary_large_image" if "/images/" in og_image else "summary"
    full_title = f"{title} | {cfg['site_name']}" if title != cfg["site_name"] else f"{cfg['site_name']} | {cfg['tagline']}"
    faq_link = f'<a href="{rel}faq/index.html">FAQ</a>\n      ' if FAQ_LIVE else ""
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(full_title)}</title>
<meta name="description" content="{esc(description)}">
<link rel="canonical" href="{esc(canonical)}">
<meta property="og:site_name" content="{esc(cfg['site_name'])}">
<meta property="og:title" content="{esc(title)}">
<meta property="og:description" content="{esc(description)}">
<meta property="og:type" content="{og_type}">
<meta property="og:url" content="{esc(canonical)}">
<meta property="og:image" content="{esc(og_image)}">
<meta name="twitter:card" content="{card}">
<link rel="icon" type="image/png" href="{rel}assets/asset-arena-wire-icon.png?v={asset_version('asset-arena-wire-icon.png')}">
<link rel="apple-touch-icon" href="{rel}assets/asset-arena-wire-icon.png?v={asset_version('asset-arena-wire-icon.png')}">
<link rel="alternate" type="application/rss+xml" title="{esc(cfg['site_name'])}" href="{rel}feed.xml">
{FONTS}
<link rel="stylesheet" href="{rel}assets/style.css?v={asset_version('style.css')}">
{extra_head}
</head>
<body>
<a class="skip" href="#main">Skip to content</a>
<header class="masthead">
  <div class="wrap bar">
    <a class="brand" href="{rel}index.html"><span>Asset Arena <b>Wire</b></span></a>
    <nav aria-label="Main">
      <a href="{rel}index.html#latest">Latest</a>
      <a href="{rel}index.html#categories">Categories</a>
      <a href="{rel}index.html#pricing">Pricing</a>
      <a href="{rel}partners/index.html">Partners</a>
      <a href="{esc(subscribe_url(cfg))}" target="_blank" rel="noopener">Newsletter</a>
      <a class="btn btn-accent" href="{rel}submit/index.html">Submit a release</a>
    </nav>
  </div>
</header>
<main id="main">
{body}
</main>
<footer class="foot">
  <div class="wrap foot-grid">
    <div>
      <p class="brand-foot">Asset Arena <b>Wire</b></p>
      <p class="muted">{esc(cfg['tagline'])}</p>
    </div>
    <div class="foot-links">
      <a href="{rel}founding/index.html">Founding Membership</a>
      <a href="{rel}partners/index.html">Become a partner</a>
      <a href="{rel}feeds/index.html">RSS feeds and syndication</a>
      <a href="{rel}submit/index.html">Submit a release</a>
      <a href="{esc(subscribe_url(cfg))}" target="_blank" rel="noopener">Subscribe to the newsletter</a>
      {faq_link}<a href="{rel}terms/index.html">Founding Membership terms</a>
    </div>
  </div>
  <div class="wrap fine">Releases are supplied by the organizations named in them and reviewed before publishing. &copy; {date.today().year} Asset Arena.</div>
</footer>
{tail}
</body>
</html>
"""


def release_item(r, rel):
    badge = '<span class="fm">Founding Member</span>' if r.get("founding_member") else ""
    draft = '<span class="draft">Draft</span>' if r["status"] == "draft" else ""
    sub = f'<p class="item-sub">{inline(r["subheadline"])}</p>' if r.get("subheadline") else ""
    img = r.get("image")
    thumb = (f'<a class="thumb" href="{rel}news/{r["slug"]}/index.html" tabindex="-1" aria-hidden="true">'
             f'<img src="{rel}{esc(img["src"])}" alt="" loading="lazy"></a>') if img else ""
    return f"""<article class="item{' has-thumb' if img else ''}">
  {thumb}<div class="item-text">
  <div class="item-meta"><time datetime="{r['date']}">{nice_date(r['_date'])}</time><a class="chip" href="{rel}category/{slugify(r['category'])}/index.html">{esc(r['category'])}</a>{badge}{draft}</div>
  <h3><a href="{rel}news/{r['slug']}/index.html">{inline(r['headline'])}</a></h3>
  {sub}
  <p class="item-org">{esc(r['organization']['name'])}</p>
  </div>
</article>"""


def release_list(releases, rel, empty="No releases yet. Be the first to publish."):
    if not releases:
        return f'<p class="empty">{esc(empty)}</p>'
    return '<div class="list">' + "\n".join(release_item(r, rel) for r in releases) + "</div>"


def subscribe_url(cfg):
    return cfg["newsletter_url"].rstrip("/") + "/subscribe"


def newsletter_band(cfg):
    return f"""
<section class="newsletter" id="newsletter">
  <div class="wrap newsletter-inner">
    <div>
      <p class="eyebrow">The Asset Arena newsletter</p>
      <h2>Where sports, capital and infrastructure intersect.</h2>
      <p class="newsletter-copy">Deals, funding rounds, facilities and the people moving sports business. Free, in your inbox.</p>
    </div>
    <a class="btn btn-accent btn-lg" href="{esc(subscribe_url(cfg))}" target="_blank" rel="noopener">Subscribe free</a>
  </div>
</section>"""


def spots_left(cfg):
    f = cfg.get("founding", {})
    return max(0, f.get("spots_total", 15) - f.get("spots_taken", 0))


def spots_label(cfg):
    """Show the live count only once spots are scarce; before that, just the limit."""
    f = cfg.get("founding", {})
    left, total = spots_left(cfg), f.get("spots_total", 15)
    if left <= f.get("show_count_at", total):
        return f"{left} of {total} spots left"
    return f"Limited to {total} founding members"


def plans_html(cfg, rel):
    cards = []
    regular = cfg.get("founding", {}).get("regular_price")
    for p in cfg["plans"]:
        feats = "".join(f"<li>{esc(f)}</li>" for f in p["features"])
        badge = f'<p class="plan-badge">{esc(p["badge"])}</p>' if p.get("badge") else ""
        founding = p["id"] == "founding"
        cls = "plan plan-featured" if founding else "plan"
        extra = ""
        if founding:
            if regular:
                extra += f'<p class="plan-regular">Regular unlimited plan: <s>{esc(regular)} per year</s></p>'
            extra += f'<p class="plan-spots">{esc(spots_label(cfg))}</p>'
            cta = f'<a class="btn btn-accent" href="{rel}founding/index.html">Become a Founding Member</a>'
        else:
            cta = f'<a class="btn btn-ghost" href="{rel}submit/index.html?plan={p["id"]}">Submit a release</a>'
        cards.append(f"""<div class="{cls}">
  {badge}<h3>{esc(p['name'])}</h3>
  <p class="plan-price"><span>{esc(p['price'])}</span> {esc(p['per'])}</p>
  {extra}
  <ul>{feats}</ul>
  {cta}
</div>""")
    return '<div class="plans">' + "\n".join(cards) + "</div>"


# ---------------------------------------------------------------- pages

def cat_count_label(n_rel, n_post):
    parts = [f'{n_rel} release{"s" if n_rel != 1 else ""}']
    if n_post:
        parts.append(f'{n_post} post{"s" if n_post != 1 else ""}')
    return " \u00b7 ".join(parts)


def build_home(cfg, releases, posts=()):
    rel = ""
    counts = {c: 0 for c in cfg["categories"]}
    for r in releases:
        for c in rel_categories(r):
            counts[c] = counts.get(c, 0) + 1
    pcounts = {c: 0 for c in cfg["categories"]}
    for p in posts:
        pcounts[p["category"]] = pcounts.get(p["category"], 0) + 1
    cats = "".join(
        f'<a class="cat" href="category/{slugify(c)}/index.html"><span>{esc(c)}</span><small>{cat_count_label(n, pcounts.get(c, 0))}</small></a>'
        for c, n in counts.items()
    )
    body = f"""
<section class="hero">
  <div class="wrap">
    <p class="eyebrow"><span class="pulse" aria-hidden="true"></span>Sports business newswire</p>
    <h1>The press release wire built for sports business.</h1>
    <p class="lede">Announce funding rounds, partnerships, launches and deals to the investors, operators, media and partners who follow the industry. Every release is reviewed before it goes out.</p>
    <div class="ctas">
      <a class="btn btn-accent" href="submit/index.html">Submit a release</a>
      <a class="btn btn-ghost-dark" href="#pricing">See pricing</a>
    </div>
  </div>
</section>

<section class="section" id="latest">
  <div class="wrap">
    <div class="section-head"><h2>Latest releases</h2><a href="feed.xml" class="rss">RSS</a></div>
    {release_list(releases[:20], rel)}
  </div>
</section>

<section class="section alt" id="categories">
  <div class="wrap">
    <div class="section-head"><h2>Browse by category</h2></div>
    <div class="cats">{cats}</div>
  </div>
</section>

<section class="section" id="how">
  <div class="wrap">
    <div class="section-head"><h2>How it works</h2></div>
    <ol class="steps">
      <li><span class="n">01</span><h3>Submit</h3><p>Send your release through the form. No payment, no account.</p></li>
      <li><span class="n">02</span><h3>Review</h3><p>We check every release for accuracy, clarity and fit with the sports business audience.</p></li>
      <li><span class="n">03</span><h3>Approve and pay</h3><p>Approve your private preview, then pay securely by card. Your release goes live as soon as it is paid.</p></li>
      <li><span class="n">04</span><h3>Publish</h3><p>Your release goes live with a permanent page, category placement and RSS distribution.</p></li>
    </ol>
  </div>
</section>

{newsletter_band(cfg)}

<section class="section alt" id="pricing">
  <div class="wrap">
    <div class="section-head"><h2>Pricing</h2></div>
    <p class="section-intro">Single releases are paid only after approval. Founding Members lock in the founding rate for unlimited releases.</p>
    {plans_html(cfg, rel)}
  </div>
</section>

<section class="section" id="about">
  <div class="wrap about">
    <img class="headshot" src="assets/david-lasday-headshot.jpg" alt="David Lasday" width="160" height="160">
    <div>
      <p class="eyebrow dark">From the publisher of Asset Arena</p>
      <h2>David Lasday</h2>
      <p>David Lasday is a sports business connector, strategic advisor and the publisher of Asset Arena, the newsletter where sports, capital and infrastructure intersect. He works across sports tech, investment capital, facilities, teams and emerging leagues, sourcing deals and making double opt-in introductions across a global network of investors, operators and athletes.</p>
      <p>Asset Arena Wire grows out of that work: getting sports business news in front of the people who act on it.</p>
      <a class="btn btn-ghost" href="{esc(cfg['linkedin_url'])}" target="_blank" rel="noopener">Follow on LinkedIn</a>
    </div>
  </div>
</section>
"""
    return page(cfg, title=cfg["site_name"], description=cfg["description"], rel=rel, body=body, path="")


def build_release(cfg, r, preview=False):
    rel = "../../"
    abouts = "".join(
        f'<h3>About {esc(a.get("name", ""))}</h3><p>{inline(a.get("text", ""))}</p>'
        for a in r.get("about", [])
    )
    contacts = contact_list(r)
    blocks = []
    for c in contacts:
        contact_lines = [esc(c.get("name")), esc(c.get("organization"))]
        if c.get("email"):
            contact_lines.append(f'<a href="mailto:{esc(c["email"])}">{esc(c["email"])}</a>')
        if c.get("phone"):
            contact_lines.append(esc(c["phone"]))
        blocks.append("<br>".join(x for x in contact_lines if x))
    contact = "<br><br>".join(blocks)
    contact_heading = "Media contacts" if len(contacts) > 1 else "Media contact"
    paras = list(r["body"])
    first = paras[0] if paras else ""
    dateline = f'<span class="dateline">{esc(r.get("dateline", "").upper())}, {nice_date(r["_date"])} /Asset Arena Wire/</span> ' if r.get("dateline") else ""
    body_html = f"<p>{dateline}{inline(first)}</p>" + "".join(f"<p>{inline(p)}</p>" for p in paras[1:])
    org = r["organization"]
    org_html = f'<a href="{esc(org["url"])}" target="_blank" rel="noopener">{esc(org["name"])}</a>' if org.get("url") else esc(org["name"])
    tags = "".join(f'<span class="tag">{esc(t)}</span>' for t in r.get("tags", []))
    badge = '<span class="fm">Founding Member</span>' if r.get("founding_member") else ""
    draft = ('<p class="draft-banner">Draft preview for your approval. This page is private and not published yet. '
             'Reply to the email you received with any changes, or reply "Approved" to publish.</p>') if r["status"] == "draft" else ""
    sub = f'<p class="subhead">{inline(r["subheadline"])}</p>' if r.get("subheadline") else ""
    img = r.get("image")
    figure = ""
    og_image = None
    if img:
        cap = f'<figcaption>{inline(img["caption"])}</figcaption>' if img.get("caption") else ""
        figure = f'<figure class="release-figure"><img src="{rel}{esc(img["src"])}" alt="{esc(img["alt"])}">{cap}</figure>'
        og_image = cfg["base_url"].rstrip("/") + "/" + img["src"]
    ld = {
        "@context": "https://schema.org",
        "@type": "NewsArticle",
        "headline": r["headline"],
        "datePublished": r["date"],
        "dateModified": r.get("updated") or r["date"],
        "publisher": {
            "@type": "Organization",
            "name": cfg["site_name"],
            "url": cfg["base_url"].rstrip("/") + "/",
            "logo": {"@type": "ImageObject", "url": cfg["base_url"].rstrip("/") + "/assets/asset-arena-wire-icon.png"},
        },
        "author": {"@type": "Organization", "name": org["name"], **({"url": org["url"]} if org.get("url") else {})},
        "url": cfg["base_url"].rstrip("/") + f"/news/{r['slug']}/",
        "mainEntityOfPage": cfg["base_url"].rstrip("/") + f"/news/{r['slug']}/",
        "articleSection": r["category"],
        "description": r.get("subheadline") or r["body"][0][:200],
        "image": og_image or cfg["base_url"].rstrip("/") + "/assets/asset-arena-wire-icon.png",
    }
    keywords = list(dict.fromkeys(rel_categories(r)[1:] + r.get("sports", []) + r.get("topics", []) + r.get("tags", [])))
    if keywords:
        ld["keywords"] = ", ".join(keywords)
    extra = '<script type="application/ld+json">' + json.dumps(ld).replace("</", "<\\/") + "</script>"
    chips = "".join(f'<a class="chip" href="{rel}category/{slugify(c)}/index.html">{esc(c)}</a>' for c in rel_categories(r))
    chips += "".join(tag_chip(rel, "sport", s) for s in r.get("sports", []))
    chips += "".join(tag_chip(rel, "topic", t) for t in r.get("topics", []))
    body = f"""
<article class="release wrap">
  {draft}
  <div class="item-meta"><time datetime="{r['date']}">{nice_date(r['_date'])}</time>{chips}{badge}</div>
  <h1>{inline(r['headline'])}</h1>
  {sub}
  <p class="source">Source: {org_html}</p>
  {figure}
  <div class="release-body">{body_html}</div>
  <div class="release-about">{abouts}</div>
  <div class="release-contact"><h3>{contact_heading}</h3><p>{contact}</p></div>
  <div class="tags">{tags}</div>
  <div class="share">
    <a class="btn btn-ghost" href="https://www.linkedin.com/sharing/share-offsite/?url={esc(cfg['base_url'].rstrip('/') + '/news/' + r['slug'] + '/')}" target="_blank" rel="noopener">Share on LinkedIn</a>
    <a class="btn btn-ghost" href="{rel}index.html#latest">More releases</a>
  </div>
</article>
{newsletter_band(cfg)}
<section class="section alt cta-band">
  <div class="wrap"><h2>Have sports business news to announce?</h2><a class="btn btn-accent" href="{rel}submit/index.html">Submit a release</a></div>
</section>
"""
    desc = r.get("subheadline") or r["body"][0][:200]
    if preview:
        return page(cfg, title=r["headline"], description=desc, rel=rel, body=body,
                    path=f"preview/{r['preview_token']}/", og_type="article",
                    extra_head='<meta name="robots" content="noindex, nofollow">', og_image=og_image)
    return page(cfg, title=r["headline"], description=desc, rel=rel, body=body,
                path=f"news/{r['slug']}/", og_type="article", extra_head=extra, og_image=og_image,
                tail=track_script(cfg, {"kind": "release", "slug": r["slug"]}))


def tag_chip(rel, kind, name):
    """A sport or topic chip; it links once that sport or topic has its own page."""
    if name in LIVE[kind + "s"]:
        return f'<a class="chip chip-muted" href="{rel}{kind}/{slugify(name)}/index.html">{esc(name)}</a>'
    return f'<span class="chip chip-muted">{esc(name)}</span>'


def build_tag_page(cfg, kind, name, releases):
    """A page for one sport or topic, built once a published release uses it."""
    rel = "../../"
    items = [r for r in releases if name in r.get(kind + "s", [])]
    label = "Sport" if kind == "sport" else "Topic"
    body = f"""
<section class="section">
  <div class="wrap">
    <p class="crumb"><a href="{rel}feeds/index.html">All feeds</a></p>
    <p class="eyebrow dark">{label}</p>
    <div class="section-head"><h1 class="page-title">{esc(name)}</h1><a href="feed.xml" class="rss">RSS</a></div>
    {release_list(items, rel, empty="No releases here yet.")}
  </div>
</section>"""
    alt = (f'<link rel="alternate" type="application/rss+xml" title="{esc(cfg["site_name"])}: {esc(name)}" '
           f'href="{esc(cfg["base_url"].rstrip("/"))}/{kind}/{slugify(name)}/feed.xml">')
    return page(cfg, title=name, description=f"{name} press releases on {cfg['site_name']}.",
                rel=rel, body=body, path=f"{kind}/{slugify(name)}/", extra_head=alt)


def build_category(cfg, cat, releases, posts=()):
    rel = "../../"
    items = [r for r in releases if cat in rel_categories(r)]
    cat_posts = [p for p in posts if p["category"] == cat]
    desk = ""
    if cat_posts:
        desk = f"""
<section class="section alt" id="desk">
  <div class="wrap">
    <div class="section-head"><h2>From the Asset Arena desk</h2><a href="{esc(cfg['linkedin_url'])}" class="rss" target="_blank" rel="noopener">Follow on LinkedIn</a></div>
    <p class="desk-note">Commentary by David Lasday on LinkedIn. These are not press releases and are not issued by the companies mentioned.</p>
    {post_list(cat_posts)}
  </div>
</section>"""
    body = f"""
<section class="section">
  <div class="wrap">
    <p class="crumb"><a href="{rel}index.html#categories">Categories</a></p>
    <div class="section-head"><h1 class="page-title">{esc(cat)}</h1><a href="feed.xml" class="rss">RSS</a></div>
    {release_list(items, rel, empty="No releases in this category yet.")}
  </div>
</section>{desk}"""
    alt = (f'<link rel="alternate" type="application/rss+xml" title="{esc(cfg["site_name"])}: {esc(cat)}" '
           f'href="{esc(cfg["base_url"].rstrip("/"))}/category/{slugify(cat)}/feed.xml">')
    return page(cfg, title=cat, description=f"{cat} press releases on {cfg['site_name']}.",
                rel=rel, body=body, path=f"category/{slugify(cat)}/", extra_head=alt)


def build_submit(cfg):
    rel = "../"
    cat_opts = "".join(f"<option>{esc(c)}</option>" for c in cfg["categories"])
    plan_opts = "".join(
        f'<label class="radio"><input type="radio" name="plan" value="{esc(p["name"])}" data-id="{p["id"]}" required{" checked" if p["id"] == "single" else ""}>'
        f'<span><b>{esc(p["name"])}</b> {esc(p["price"])} {esc(p["per"])}</span></label>'
        for p in cfg["plans"]
    )
    endpoint = json.dumps(cfg["submit_endpoint"])
    body = f"""
<section class="section">
  <div class="wrap narrow">
    <p class="eyebrow dark">Submit a release</p>
    <h1 class="page-title">Send us your announcement</h1>
    <p class="section-intro">Nothing is charged now. We review every submission and reply within two business days. If approved, you get a private preview to sign off and a secure payment link, and your release goes live once it is paid.</p>
    <form id="submit-form" novalidate>
      <fieldset class="plans-pick"><legend>Plan</legend>{plan_opts}</fieldset>

      <h2 class="form-h">Your details</h2>
      <div class="grid">
        <label>Your name<input name="contact_name" required autocomplete="name"></label>
        <label>Email<input name="email" type="email" required autocomplete="email"></label>
        <label>Organization<input name="organization" required autocomplete="organization"></label>
        <label>Organization website<input name="website" type="url" placeholder="https://"></label>
        <label>Phone (optional)<input name="phone" type="tel" autocomplete="tel"></label>
      </div>

      <h2 class="form-h">The release</h2>
      <div class="grid">
        <label class="full">Headline<input name="headline" required maxlength="160"></label>
        <label class="full">Subheadline (optional)<input name="subheadline" maxlength="240"></label>
        <label>Category<select name="category" required><option value="">Choose one</option>{cat_opts}</select></label>
        <label>Dateline city<input name="dateline" placeholder="e.g. New York"></label>
        <label>Requested release date<input name="release_date" type="date"></label>
        <label class="full">Link to your release (recommended)<input name="release_link" id="release_link" type="url" placeholder="Google Doc, Dropbox or PDF link, or the release on your own site"></label>
        <p class="hint full">A link keeps your formatting and the links inside your release. Please make sure anyone with the link can view it.</p>
        <label class="full">Release text<textarea name="body" id="body" rows="12" placeholder="Or paste the full release here. Separate paragraphs with a blank line."></textarea></label>
        <div class="full upload">
          <label>Image (optional): logo, product shot or photo<input name="image_file" id="image_file" type="file" accept="image/jpeg,image/png,image/webp"></label>
          <p class="hint">JPG, PNG or WebP, up to 8 MB. Large photos are resized automatically. Landscape images look best.</p>
          <div class="preview" id="image_preview" hidden><img alt=""><button type="button" class="btn btn-ghost" id="image_clear">Remove image</button></div>
          <label>Image caption or credit (optional)<input name="image_caption" maxlength="300" placeholder="e.g. Photo courtesy of Acme Sports"></label>
          <label class="check"><input type="checkbox" name="image_rights" value="yes" id="image_rights"><span>I have the rights to publish this image.</span></label>
        </div>
        <label class="full">About your organization (boilerplate)<textarea name="about" rows="4"></textarea></label>
        <label class="full">Media contact (name, email, phone)<textarea name="media_contact" rows="2"></textarea></label>
        <label class="full">Anything else we should know?<textarea name="notes" rows="3"></textarea></label>
        <label class="hp" aria-hidden="true">Leave blank<input name="company_url" tabindex="-1" autocomplete="off"></label>
        <label class="check full"><input type="checkbox" name="confirm" value="yes" required><span>I am authorized to publish this release and its contents are accurate.</span></label>
      </div>
      <div class="submit-row">
        <button class="btn btn-accent" id="cta" type="submit">Submit for review</button>
        <p class="status" id="status" role="status"></p>
      </div>
    </form>
    <div class="thanks" id="thanks" hidden>
      <h2>Thanks, your release is in review.</h2>
      <p>We will reply by email within two business days. Nothing is charged until your release is approved.</p>
    </div>
  </div>
</section>
<script>
const ENDPOINT = {endpoint};
const form = document.getElementById('submit-form');
const statusEl = document.getElementById('status');
const cta = document.getElementById('cta');
const want = new URLSearchParams(location.search).get('plan');
if (want) {{ const r = form.querySelector('input[data-id="' + want + '"]'); if (r) r.checked = true; }}
const MAX_BYTES = 8 * 1024 * 1024, MAX_DIM = 2000;
const fileInput = document.getElementById('image_file');
const preview = document.getElementById('image_preview');
const rights = document.getElementById('image_rights');
let image = null; // {{ data, type }}

function readAsDataURL(f) {{
  return new Promise((ok, bad) => {{ const r = new FileReader(); r.onload = () => ok(r.result); r.onerror = bad; r.readAsDataURL(f); }});
}}
async function prepareImage(f) {{
  const url = await readAsDataURL(f);
  const img = new Image();
  await new Promise((ok, bad) => {{ img.onload = ok; img.onerror = bad; img.src = url; }});
  const scale = Math.min(1, MAX_DIM / Math.max(img.width, img.height));
  if (scale === 1 && f.size <= 2 * 1024 * 1024) return {{ url, type: f.type }};
  const c = document.createElement('canvas');
  c.width = Math.round(img.width * scale); c.height = Math.round(img.height * scale);
  c.getContext('2d').drawImage(img, 0, 0, c.width, c.height);
  const type = f.type === 'image/png' ? 'image/png' : 'image/jpeg'; // keep PNG transparency for logos
  return {{ url: c.toDataURL(type, 0.86), type }};
}}
fileInput.addEventListener('change', async () => {{
  image = null; preview.hidden = true; rights.required = false; statusEl.textContent = '';
  const f = fileInput.files[0];
  if (!f) return;
  if (!/^image\\/(jpeg|png|webp)$/.test(f.type)) {{ statusEl.textContent = 'Please choose a JPG, PNG or WebP image.'; fileInput.value = ''; return; }}
  if (f.size > MAX_BYTES) {{ statusEl.textContent = 'That image is over 8 MB. Please choose a smaller one.'; fileInput.value = ''; return; }}
  try {{
    const p = await prepareImage(f);
    image = {{ data: p.url.split(',')[1], type: p.type }};
    preview.querySelector('img').src = p.url;
    preview.hidden = false;
    rights.required = true;
  }} catch (err) {{
    statusEl.textContent = 'That image could not be read. Please try another file.'; fileInput.value = '';
  }}
}});
document.getElementById('image_clear').addEventListener('click', () => {{
  fileInput.value = ''; image = null; preview.hidden = true; rights.required = false; rights.checked = false;
}});

form.addEventListener('submit', async (e) => {{
  e.preventDefault();
  if (!form.reportValidity()) return;
  const link = document.getElementById('release_link').value.trim();
  const bodyText = document.getElementById('body').value.trim();
  if (!link && !bodyText) {{ statusEl.textContent = 'Please add a link to your release or paste the release text.'; return; }}
  if (!ENDPOINT || ENDPOINT.indexOf('script.google.com') === -1) {{
    statusEl.textContent = 'Online submissions are temporarily unavailable. Please try again later.';
    return;
  }}
  cta.disabled = true;
  statusEl.textContent = 'Sending...';
  try {{
    const fd = new FormData(form);
    fd.delete('image_file');
    fd.delete('release_link');
    if (link) {{
      // The sheet has no column for this yet, so it travels at the top of Notes and the body.
      fd.set('notes', ('Release document: ' + link + '\\n\\n' + (fd.get('notes') || '')).trim());
      if (!bodyText) fd.set('body', 'Release document: ' + link);
    }}
    const body = new URLSearchParams(fd);
    if (image) {{ body.set('image_data', image.data); body.set('image_type', image.type); }}
    await fetch(ENDPOINT, {{ method: 'POST', mode: 'no-cors', body }});
    form.hidden = true;
    document.getElementById('thanks').hidden = false;
    window.scrollTo({{ top: 0, behavior: 'smooth' }});
  }} catch (err) {{
    statusEl.textContent = 'Something went wrong. Please try again.';
    cta.disabled = false;
  }}
}});
</script>"""
    return page(cfg, title="Submit a release", description="Submit a sports business press release to Asset Arena Wire. Pay only after approval.",
                rel=rel, body=body, path="submit/")


def build_404(cfg):
    base = cfg["base_url"].rstrip("/") + "/"
    body = f"""<section class="section"><div class="wrap narrow"><h1 class="page-title">Page not found</h1>
<p class="section-intro">That release or page does not exist.</p><a class="btn btn-accent" href="{esc(base)}">Go to the homepage</a></div></section>"""
    # 404 is served from any depth, so assets use absolute URLs
    return page(cfg, title="Not found", description="Page not found", rel=base, body=body, path="404.html")


def release_html_abs(cfg, r, link=None):
    """Full release as HTML with absolute URLs, for feed readers and syndication partners."""
    base = cfg["base_url"].rstrip("/")
    parts = []
    img = r.get("image")
    if img:
        cap = f'<figcaption>{inline(img["caption"])}</figcaption>' if img.get("caption") else ""
        parts.append(f'<figure><img src="{esc(base + "/" + img["src"])}" alt="{esc(img["alt"])}">{cap}</figure>')
    if r.get("subheadline"):
        parts.append(f"<p><em>{inline(r['subheadline'])}</em></p>")
    dateline = f'{esc(r["dateline"].upper())}, {nice_date(r["_date"])} /Asset Arena Wire/ ' if r.get("dateline") else ""
    for n, para in enumerate(r["body"]):
        parts.append(f"<p>{dateline if n == 0 else ''}{inline(para)}</p>")
    for a in r.get("about", []):
        parts.append(f'<h3>About {esc(a.get("name", ""))}</h3><p>{inline(a.get("text", ""))}</p>')
    contacts = contact_list(r)
    contact = "; ".join(", ".join(esc(x) for x in (c.get("name"), c.get("organization"), c.get("email"), c.get("phone")) if x) for c in contacts)
    if contact:
        label = "Media contacts" if len(contacts) > 1 else "Media contact"
        parts.append(f"<p><strong>{label}:</strong> {contact}</p>")
    link = link or f"{base}/news/{r['slug']}/"
    parts.append(f'<p>Originally published on <a href="{esc(link)}">{esc(cfg["site_name"])}</a>.</p>')
    return "".join(parts)


def build_feed(cfg, releases, title=None, path="feed.xml", description=None, utm=None):
    """RSS for any set of releases. utm tags the links in a partner's own feed; the guid stays clean."""
    base = cfg["base_url"].rstrip("/")
    items = []
    for r in [r for r in releases if r["status"] == "published"][:50]:
        canonical = f"{base}/news/{r['slug']}/"
        link = f"{canonical}?{utm}" if utm else canonical
        pub = format_datetime(datetime.combine(r["_date"], datetime.min.time(), timezone.utc))
        desc = r.get("subheadline") or r["body"][0]
        names = rel_categories(r) + r.get("sports", []) + r.get("topics", []) + list(r.get("tags", []))
        cats = "".join(f"<category>{esc(t)}</category>" for t in dict.fromkeys(names))
        img = r.get("image")
        media = ""
        if img:
            ext = Path(img["src"]).suffix.lower().lstrip(".")
            mime = "image/jpeg" if ext in ("jpg", "jpeg") else f"image/{ext}"
            media = f'<media:content url="{esc(base + "/" + img["src"])}" medium="image" type="{mime}"/>'
        content = release_html_abs(cfg, r, link).replace("]]>", "]]]]><![CDATA[>")
        items.append(f"""<item><title>{esc(r['headline'])}</title><link>{esc(link)}</link><guid isPermaLink="true">{esc(canonical)}</guid>
<pubDate>{pub}</pubDate><dc:creator>{esc(r['organization']['name'])}</dc:creator>{cats}
<description>{esc(desc)}</description>{media}
<content:encoded><![CDATA[{content}]]></content:encoded></item>""")
    now = format_datetime(datetime.now(timezone.utc))
    title = title or cfg["site_name"]
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom" xmlns:content="http://purl.org/rss/1.0/modules/content/" xmlns:dc="http://purl.org/dc/elements/1.1/" xmlns:media="http://search.yahoo.com/mrss/"><channel>
<title>{esc(title)}</title><link>{esc(base)}/</link>
<atom:link href="{esc(base)}/{path}" rel="self" type="application/rss+xml"/>
<description>{esc(description or cfg['description'])}</description><language>en</language><lastBuildDate>{now}</lastBuildDate>
<image><url>{esc(base)}/assets/asset-arena-wire-icon.png</url><title>{esc(title)}</title><link>{esc(base)}/</link></image>
{chr(10).join(items)}
</channel></rss>
"""


def build_news_sitemap(cfg, releases, today=None):
    """Google News sitemap: only releases from the last two days, as Google asks."""
    base = cfg["base_url"].rstrip("/")
    today = today or date.today()
    cutoff = today - timedelta(days=2)
    entries = []
    for r in releases:
        if r["status"] != "published" or r["_date"] < cutoff or r["_date"] > today:
            continue
        entries.append(f"""<url><loc>{esc(base)}/news/{r['slug']}/</loc><news:news>
<news:publication><news:name>{esc(cfg['site_name'])}</news:name><news:language>en</news:language></news:publication>
<news:publication_date>{r['date']}</news:publication_date><news:title>{esc(r['headline'])}</news:title>
</news:news></url>""")
    return ('<?xml version="1.0" encoding="UTF-8"?>\n'
            '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" '
            'xmlns:news="http://www.google.com/schemas/sitemap-news/0.9">\n'
            + "\n".join(entries) + "\n</urlset>\n")


def build_feeds_page(cfg):
    rel = "../"
    base = cfg["base_url"].rstrip("/")
    def feed_items(rows):
        return "".join(
            f'<li><b>{esc(name)}</b><br><a href="{esc(url)}"><code>{esc(url)}</code></a></li>' for name, url in rows
        )
    rows = [("All releases", f"{base}/feed.xml")]
    rows += [(c, f"{base}/category/{slugify(c)}/feed.xml") for c in cfg["categories"]]
    items = feed_items(rows)
    extra = ""
    for kind, heading in (("sport", "By sport"), ("topic", "By topic")):
        names = [n for n in cfg.get(kind + "s", []) if n in LIVE[kind + "s"]]
        if names:
            extra += f'<h2 class="form-h">{heading}</h2><ul class="feed-list">' + feed_items(
                (n, f"{base}/{kind}/{slugify(n)}/feed.xml") for n in names) + "</ul>"
    body = f"""
<section class="section">
  <div class="wrap narrow">
    <p class="eyebrow dark">Feeds and syndication</p>
    <h1 class="page-title">Get Asset Arena Wire releases automatically</h1>
    <p class="section-intro">Every release is available as an RSS feed, in full text with images. Use the main feed for everything or pick the categories your readers care about. A release can sit in up to three categories, so it shows up in each feed it fits.</p>
    <h2 class="form-h">Feeds</h2>
    <ul class="feed-list">{items}</ul>
    {extra}
    <p>Partners get their own feed that combines their categories, sports and topics, plus a section page with the releases ready to paste. <a href="{rel}partners/index.html">Become a partner</a>.</p>
    <h2 class="form-h">Republish our releases</h2>
    <p>Newsletters, sports business sites and podcasts are welcome to republish Asset Arena Wire releases from these feeds. Releases are supplied by the organizations named in them for public distribution. Please keep the release text unchanged, keep the media contact, and link back to the original release page.</p>
    <p>Want releases in your category sent to you, or to set up a syndication partnership? Email <a href="mailto:{esc(cfg['contact_email'])}">{esc(cfg['contact_email'])}</a>.</p>
  </div>
</section>"""
    return page(cfg, title="RSS feeds and syndication", description=f"RSS feeds of sports business press releases from {cfg['site_name']}, by category, free to republish.",
                rel=rel, body=body, path="feeds/")


def build_founding_page(cfg):
    rel = "../"
    f = cfg.get("founding", {})
    left, total = spots_left(cfg), f.get("spots_total", 15)
    checkout = f.get("checkout_url") or f"{rel}submit/index.html?plan=founding"
    price = next((p["price"] for p in cfg["plans"] if p["id"] == "founding"), "$1,200")
    regular = f.get("regular_price", "")
    open_ = left > 0
    cta = (f'<a class="btn btn-accent btn-lg" href="{esc(checkout)}" target="_blank" rel="noopener">Claim a founding spot</a>'
           if open_ else f'<a class="btn btn-accent btn-lg" href="mailto:{esc(cfg["contact_email"])}?subject=Asset%20Arena%20Wire%20membership">Join the waitlist</a>')
    feats = [
        ("Unlimited releases for a year", "One membership covers all of your company's news. You never pay per release."),
        ("Real distribution", "A permanent page on the wire, an offer to every partner newsletter and community in your category, our reporter list and David's LinkedIn."),
        ("A report after every release", "Where it ran, with opens and clicks."),
        ("Founding Member badge", "On every release, plus priority review and your price locked in for as long as you stay."),
    ]
    feat_html = "".join(f'<div class="feature"><h3>{esc(h)}</h3><p>{esc(t)}</p></div>' for h, t in feats)
    notes = [
        "One membership covers one company. Fund, portfolio or several companies? Email us for custom pricing.",
        "Every release is reviewed before it goes out, and we can decline any release.",
        "Each partner chooses which releases run in its section.",
        "Announcing a raise that's still open? Just confirm your raise allows a public announcement.",
        "We never promise search rankings or news coverage, only the distribution we can name.",
        "Full refund within 14 days if nothing has been published yet.",
    ]
    note_html = "".join(f"<li>{esc(n)}</li>" for n in notes)
    faq_note = f' and the <a href="{rel}faq/index.html">FAQ</a>' if FAQ_LIVE else ""
    body = f"""
<section class="hero">
  <div class="wrap">
    <p class="eyebrow"><span class="pulse" aria-hidden="true"></span>{total} founding spots</p>
    <h1>Become a Founding Member</h1>
    <p class="lede">Asset Arena Wire publishes press releases from across the sports business world: funding rounds, deals, partnerships, launches, new venues, NIL, youth sports and events. We're opening {total} founding memberships for companies with a steady flow of news.</p>
    <div class="ctas">{cta}</div>
    <p class="hero-note">{esc(price)} a year, locked in. {esc(spots_label(cfg))}.</p>
  </div>
</section>

<section class="section">
  <div class="wrap">
    <div class="section-head"><h2>What you get</h2></div>
    <div class="features">{feat_html}</div>
  </div>
</section>

<section class="section alt">
  <div class="wrap founding-grid">
    <div>
      <h2 class="form-h">Good to know</h2>
      <ul class="notes">{note_html}</ul>
      <p class="muted">Read the full <a href="{rel}terms/index.html">Founding Membership terms</a>{faq_note}.</p>
    </div>
    <div class="plan plan-featured price-card">
      <p class="plan-badge">Founding rate</p>
      <p class="plan-price"><span>{esc(price)}</span> per year</p>
      <p class="plan-regular">Regular unlimited plan: <s>{esc(regular)} per year</s></p>
      <p class="plan-spots">{esc(spots_label(cfg))}</p>
      {cta}
      <p class="fine-print">Secure checkout by Stripe. Questions? <a href="mailto:{esc(cfg["contact_email"])}">{esc(cfg["contact_email"])}</a></p>
    </div>
  </div>
</section>"""
    return page(cfg, title="Become a Founding Member", description=f"Unlimited sports business press releases for a year at the founding rate. {spots_label(cfg)}.",
                rel=rel, body=body, path="founding/")


def build_welcome_page(cfg):
    """Thank you page Stripe sends founding members to after they pay.

    Stripe sends buyers here with ?s=<checkout id>, which turns on the Start your setup button.
    Badge files live in assets/badge/ (shield is the official badge, plus patch and horizontal).
    """
    rel = "../"
    body = f"""
<section class="hero">
  <div class="wrap">
    <p class="eyebrow"><span class="pulse" aria-hidden="true"></span>Founding Member</p>
    <h1>Welcome to Asset Arena Wire!</h1>
    <p class="lede">You're officially a Founding Member. Thank you so much for joining us from the start.</p>
  </div>
</section>

<section class="section">
  <div class="wrap">
    <div class="section-head"><h2>What happens next</h2></div>
    <p id="start-setup" hidden style="margin-bottom:28px"><a class="btn btn-accent" id="start-setup-btn" href="{rel}setup/index.html">Start your setup now</a></p>
    <ol class="steps">
      <li><span class="n">01</span><h3>Check your inbox</h3><p>Stripe sends your receipt right away. Maayan from our team will email you a personal welcome within one business day to get you set up.</p></li>
      <li><span class="n">02</span><h3>Finish your setup</h3><p>Your private setup page has your details already filled in. Check them, add your logo, and grab your Founding Member badge and a ready-to-post LinkedIn announcement. It's linked in your welcome email too.</p></li>
      <li><span class="n">03</span><h3>Send your first release</h3><p>Whenever you're ready. Dropping in a link to your release doc keeps all your formatting and links. We'll send you a private preview to approve before anything goes live.</p><p style="margin-top:14px"><a class="btn btn-accent" href="{rel}submit/index.html">Submit a release</a></p></li>
    </ol>
  </div>
</section>

<section class="section alt">
  <div class="wrap narrow">
    <img src="{rel}assets/badge/founding-member-shield-small.png" alt="Asset Arena Wire Founding Member badge" width="200" height="222" style="display:block;margin:0 auto 24px">
    <h2 class="form-h">What your membership includes</h2>
    <p>Unlimited releases for a year, priority review, the Founding Member label on every release, your Founding Member badge to share on LinkedIn and your website, distribution to our partner newsletters and communities, and a short report after every release. Your founding rate stays locked in for as long as you're a member.</p>
    <p class="muted">Questions? Just reply to your welcome email. Read the full <a href="{rel}terms/index.html">Founding Membership terms</a>.</p>
  </div>
</section>
<script>
(function () {{
  var s = new URLSearchParams(location.search).get('s');
  if (s && /^cs_(live|test)_/.test(s)) {{
    var b = document.getElementById('start-setup-btn');
    b.href = b.getAttribute('href').replace('index.html', '') + '?s=' + encodeURIComponent(s);
    document.getElementById('start-setup').hidden = false;
  }}
}})();
</script>"""
    return page(cfg, title="Welcome, Founding Member", description=f"Welcome to {cfg['site_name']}. Here's what happens next.",
                rel=rel, body=body, path="welcome/", extra_head='<meta name="robots" content="noindex, nofollow">')


SETUP_JS = r"""
<script>
const ENDPOINT = __ENDPOINT__;
const S = new URLSearchParams(location.search).get('s') || '';
const $ = (id) => document.getElementById(id);
const FIELDS = ['company','website','billing_email','media_name','media_email','media_phone','approver','about','linkedin','upcoming'];
function show(id) { ['loading','missing','setup'].forEach(x => $(x).hidden = x !== id); }
function fill(m) {
  FIELDS.forEach(k => { const el = $('f_' + k); if (el && m[k]) el.value = m[k]; });
  document.querySelectorAll('.co').forEach(el => el.textContent = m.company || 'your company');
  if (m.list_publicly) { const r = document.querySelector('input[name=list_publicly][value="' + m.list_publicly + '"]'); if (r) r.checked = true; }
  if (m.logo_url) { $('logo_have').hidden = false; }
  if (m.post) { $('post').value = m.post; $('post_ready').hidden = false; $('post_wait').hidden = true; }
  if (m.submitted) { $('saved_note').hidden = false; }
  $('exp_desc').value = 'Founding Member of Asset Arena Wire, the press release wire built for sports business. ' + (m.company || 'We') + ' shares its news through the wire and its network of sports newsletters, podcasts and media sites.';
}
async function load() {
  if (!S || !ENDPOINT) { show('missing'); return; }
  try {
    const res = await fetch(ENDPOINT + '?action=member&s=' + encodeURIComponent(S));
    const data = await res.json();
    if (!data.ok) { show('missing'); return; }
    fill(data.member); show('setup');
  } catch (e) { show('missing'); }
}
function fileB64(file) {
  return new Promise((ok, bad) => { const r = new FileReader(); r.onload = () => ok(String(r.result).split(',')[1]); r.onerror = bad; r.readAsDataURL(file); });
}
$('setup-form').addEventListener('submit', async (e) => {
  e.preventDefault();
  if (!e.target.reportValidity()) return;
  const btn = $('save'); const st = $('status');
  const fields = {};
  FIELDS.forEach(k => fields[k] = $('f_' + k).value);
  const lp = document.querySelector('input[name=list_publicly]:checked'); fields.list_publicly = lp ? lp.value : '';
  const body = { action: 'save', s: S, fields };
  const file = $('f_logo').files[0];
  if (file) {
    if (file.size > 8 * 1024 * 1024) { st.textContent = 'That logo is over 8 MB. Please pick a smaller file.'; return; }
    body.logo = { name: file.name, type: file.type, data: await fileB64(file) };
  }
  btn.disabled = true; st.textContent = 'Saving...';
  try {
    const res = await fetch(ENDPOINT, { method: 'POST', headers: { 'Content-Type': 'text/plain;charset=utf-8' }, body: JSON.stringify(body) });
    const data = await res.json();
    if (!data.ok) throw new Error();
    st.textContent = 'Saved! Thank you, we have everything we need.';
    if (file) $('logo_have').hidden = false;
  } catch (err) {
    st.textContent = 'Something went wrong saving. Please try again, or just reply to your welcome email.';
  }
  btn.disabled = false;
});
$('copy').addEventListener('click', async () => {
  try { await navigator.clipboard.writeText($('post').value); $('copy').textContent = 'Copied!'; }
  catch (e) { $('post').select(); document.execCommand('copy'); $('copy').textContent = 'Copied!'; }
  setTimeout(() => $('copy').textContent = 'Copy post', 2000);
});
$('copy_exp').addEventListener('click', async () => {
  try { await navigator.clipboard.writeText($('exp_desc').value); } catch (e) { $('exp_desc').select(); document.execCommand('copy'); }
  $('copy_exp').textContent = 'Copied!'; setTimeout(() => $('copy_exp').textContent = 'Copy description', 2000);
});
$('open_li').addEventListener('click', () => {
  window.open('https://www.linkedin.com/feed/?shareActive=true&text=' + encodeURIComponent($('post').value), '_blank', 'noopener');
});
load();
</script>"""


def build_setup_page(cfg):
    """Private founding member setup page, opened as /setup/?s=<Stripe checkout session id>.

    Data lives in the Members sheet on Maayan's wire Google account (apps-script/Members.gs),
    never in this public repo. The page only shows anything for a valid paid checkout id.
    """
    rel = "../"
    LI_PAGE = cfg.get("linkedin_page", "https://www.linkedin.com/company/asset-arena-wire/")
    b = f"{rel}assets/badge/"
    badge_links = "".join(
        f'<li><img src="{b}founding-member-{n}-small.png" alt="" loading="lazy"><div><strong>{label}</strong><br>'
        f'<a href="{b}founding-member-{n}.png" download>Full size</a> &middot; <a href="{b}founding-member-{n}-small.png" download>Small</a></div></li>'
        for n, label in [("shield", "Shield, the official badge"), ("patch", "Round patch"), ("horizontal", "Horizontal, for email signatures and footers")]
    )
    body = f"""
<section class="section setup-page">
  <div class="wrap narrow">
    <p class="eyebrow dark">Founding Member setup</p>
    <div id="loading"><h1 class="page-title">Loading your setup page...</h1></div>
    <div id="missing" hidden>
      <h1 class="page-title">We couldn't find your setup page</h1>
      <p class="section-intro">Please open the link from your welcome email. If it still doesn't work, just reply to that email and we'll sort it out.</p>
    </div>
    <div id="setup" hidden>
      <h1 class="page-title">Welcome, <span class="co"></span>! Let's get you set up.</h1>
      <p class="section-intro">This takes about five minutes. Everything here goes on your releases, so we only need it once. We filled in what we could find, so just check it and fix anything that's off.</p>
      <p class="muted" id="saved_note" hidden>You've already saved your details. You can update them anytime here.</p>

      <form id="setup-form" novalidate>
        <h2 class="form-h">Part 1: Your details</h2>
        <div class="grid">
          <label class="full">Company name, as it should appear on releases<input id="f_company" required></label>
          <label>Website<input id="f_website" type="url" placeholder="https://"></label>
          <label>Your LinkedIn company page<input id="f_linkedin" type="url" placeholder="https://www.linkedin.com/company/..."></label>
          <label class="full">Logo (PNG, ideally a transparent background and at least 400px wide)<input id="f_logo" type="file" accept="image/png,image/svg+xml,image/jpeg"><span class="muted" id="logo_have" hidden>We have your logo. Upload a new one only if you'd like to replace it.</span></label>
          <label class="full"><span>About <span class="co"></span> (the short paragraph at the end of every release, 50 to 100 words)</span><textarea id="f_about" rows="5"></textarea></label>
          <label>Media contact name<input id="f_media_name"></label>
          <label>Media contact email<input id="f_media_email" type="email"></label>
          <label>Media contact phone<input id="f_media_phone" type="tel"></label>
          <label>Who should approve your release previews?<input id="f_approver" placeholder="Name and email (you, your PR agency or a teammate)"></label>
          <label class="full">Billing email, for receipts and renewal reminders<input id="f_billing_email" type="email" required></label>
          <label class="full">What's coming up? Your announcements for the next few months, one per line with a rough date<textarea id="f_upcoming" rows="4" placeholder="e.g. New team partnership, late January"></textarea></label>
        </div>
        <fieldset class="checks" style="margin-top:16px"><legend>Can we list you as a Founding Member on our site and on LinkedIn?</legend>
          <label class="check"><input type="radio" name="list_publicly" value="Yes"><span>Yes</span></label>
          <label class="check"><input type="radio" name="list_publicly" value="No"><span>No</span></label>
        </fieldset>
        <div class="submit-row">
          <button class="btn btn-accent" id="save" type="submit">Save my details</button>
          <p class="status" id="status" role="status"></p>
        </div>
      </form>

      <h2 class="form-h" style="margin-top:56px">Part 2: Share the news</h2>
      <p class="share-sub"><strong>Add Asset Arena Wire, David Lasday and Maayan Gordon as collaborators, and your post goes out to our combined network of over 100,000 followers.</strong></p>
      <div id="post_wait"><p class="muted">We're writing an announcement post just for <span class="co"></span>. It will be ready here shortly, and we'll email you when it is.</p></div>
      <div id="post_ready" hidden>
        <p>We wrote an announcement you can post. It's yours, so edit anything you like.</p>
        <textarea id="post" rows="9" style="width:100%"></textarea>
        <div class="submit-row"><button class="btn btn-accent" type="button" id="copy">Copy post</button><button class="btn" type="button" id="open_li">Open LinkedIn</button></div>
        <ol class="share-steps">
          <li>Copy the post and open LinkedIn.</li>
          <li>Paste it into a new post, and add your Founding Member badge from Part 3 as the image.</li>
          <li>In the post settings, choose Add Collaborators and add <a href="{LI_PAGE}" target="_blank" rel="noopener">Asset Arena Wire</a>, David Lasday and Maayan Gordon.</li>
          <li>Set the post to Anyone and publish. We'll accept right away so it shows up for our followers too.</li>
        </ol>
        <p class="muted">Don't see Add Collaborators? Tag Asset Arena Wire, David Lasday and Maayan Gordon in the post instead and we'll share it.</p>
      </div>

      <h2 class="form-h" style="margin-top:56px">Part 3: Your Founding Member badge</h2>
      <p>Here's how our members use it. The first one matters most.</p>
      <ol class="share-steps badge-steps">
        <li><strong>Add it to your LinkedIn profile.</strong> On your personal profile, click Add profile section, then Add position. For the title, enter Founding Member. For the company, start typing Asset Arena Wire and pick <a href="{LI_PAGE}" target="_blank" rel="noopener">our company page</a> from the list, which puts our logo on your profile. Use the month you joined as the start date, and paste this as the description:
          <textarea id="exp_desc" rows="3" readonly style="width:100%;margin-top:10px"></textarea>
          <button class="btn" type="button" id="copy_exp" style="margin-top:8px">Copy description</button></li>
        <li><strong>Feature your announcement.</strong> Once your post from Part 2 is live, click Add profile section, then Add featured, and pick your post so it sits at the top of your profile.</li>
        <li><strong>Add it to your website.</strong> Put the shield in your footer or on your press page, linked to <a href="https://assetarenawire.com/">assetarenawire.com</a>.</li>
        <li><strong>Add it to your email signature.</strong> The horizontal version is made for this.</li>
        <li><strong>Use it in your press kit and investor updates</strong> wherever you share where your news goes out.</li>
      </ol>
      <p class="muted">And follow <a href="{LI_PAGE}" target="_blank" rel="noopener">Asset Arena Wire on LinkedIn</a> so you see every member's news.</p>
      <ul class="badge-list">{badge_links}</ul>
    </div>
  </div>
</section>
<style>
.setup-page .share-sub{{font-size:1.05rem}}
.setup-page .share-steps{{margin:20px 0;padding-left:22px;line-height:1.7}}
.setup-page .badge-list{{list-style:none;padding:0;display:grid;gap:18px}}
.setup-page .badge-list li{{display:flex;gap:18px;align-items:center}}
.setup-page .badge-list img{{width:120px;height:auto}}
.setup-page textarea{{font:inherit}}
.setup-page .submit-row{{display:flex;gap:12px;flex-wrap:wrap;align-items:center}}
</style>
""" + SETUP_JS.replace("__ENDPOINT__", json.dumps(cfg.get("members_endpoint", "")))
    return page(cfg, title="Founding Member setup", description=f"Set up your {cfg['site_name']} Founding Membership.",
                rel=rel, body=body, path="setup/", extra_head='<meta name="robots" content="noindex, nofollow">')


def partner_initials(name):
    words = [w for w in re.split(r"[^A-Za-z0-9]+", name) if w and w.lower() not in ("the", "and", "of", "with")]
    if len(words) == 1:  # one word, like GamePlanU360: use its capitals
        caps = re.findall(r"[A-Z]", words[0])
        return ("".join(caps[:2]) or words[0][:2]).upper()
    return "".join(w[0] for w in words[:2]).upper() or "?"


def partner_logo_src(p, rel):
    logo = p.get("logo", "")
    return logo if logo.startswith("https://") else (f"{rel}{logo}" if logo else "")


def partner_logo_stack(partners, rel):
    """Small partner logos (or initials) for the closing call to action on /partners/."""
    out = []
    for p in partners[:PARTNER_LOGO_STACK]:
        src = partner_logo_src(p, rel)
        initials = esc(partner_initials(p["name"]))
        if src:
            out.append(f'<span><img src="{esc(src)}" alt="" loading="lazy" '
                       f'onerror="this.parentNode.classList.add(\'mono\');this.remove()"><b>{initials}</b></span>')
        else:
            out.append(f'<span class="mono"><b>{initials}</b></span>')
    if len(partners) > PARTNER_LOGO_STACK:
        out.append(f'<span class="mono"><b>+{len(partners) - PARTNER_LOGO_STACK}</b></span>')
    return f'<span class="pcta-logos" aria-hidden="true">{"".join(out)}</span>'


def partner_card(p, rel):
    """One card on /partners/: logo (or initials), type, name, who it's for, what it carries."""
    label, _, cta = PARTNER_TYPES.get(p.get("type", ""), ("Partner", "More partners", "Visit"))
    src = partner_logo_src(p, rel)
    initials = esc(partner_initials(p["name"]))
    if src:
        logo_html = (f'<div class="pcard-logo"><img src="{esc(src)}" alt="" loading="lazy" '
                     f'onerror="this.parentNode.classList.add(\'mono\');this.remove()"><span>{initials}</span></div>')
    else:
        logo_html = f'<div class="pcard-logo mono"><span>{initials}</span></div>'
    covers = list(p.get("categories", [])) + list(p.get("topics", [])) + list(p.get("sports", []))
    cats = "".join(f"<li>{esc(c)}</li>" for c in covers)
    return f"""<article class="pcard">
  <div class="pcard-top">{logo_html}<div><p class="pcard-type">{esc(label)}</p><h3><a href="{esc(p['url'])}" target="_blank" rel="noopener">{esc(p['name'])}</a></h3></div></div>
  <p class="pcard-desc">{esc(p.get('description', ''))}</p>
  {f'<ul class="pcard-cats" aria-label="Categories it carries">{cats}</ul>' if cats else ''}
  <span class="pcard-link" aria-hidden="true">{esc(cta)} &rarr;</span>
</article>"""


def partner_join_card(join_href):
    return f"""<a class="pcard pcard-join" href="{esc(join_href)}">
  <p class="pcard-type">Free to join</p>
  <h3>Your newsletter, podcast or community here</h3>
  <p class="pcard-desc">Pick your categories and get a ready-made section of sports business news for your readers.</p>
  <span class="pcard-link">Become a partner &rarr;</span>
</a>"""


def partner_network_html(partners, rel, join_href):
    """The partner cards. Grouped by type once PARTNER_SECTIONS_AT or more partners are listed."""
    if not partners:
        return '<p class="muted">Our first partners are joining this month. Join now and you\'ll be listed here from the start.</p>'
    if len(partners) < PARTNER_SECTIONS_AT:
        cards = "".join(partner_card(p, rel) for p in partners) + partner_join_card(join_href)
        return f'<div class="pcards">{cards}</div>'
    order = []
    groups = {}
    for p in partners:
        g = PARTNER_TYPES.get(p.get("type", ""), (None, "More partners", None))[1]
        if g not in groups:
            groups[g] = []
            order.append(g)
        groups[g].append(p)
    wanted = [t[1] for t in PARTNER_TYPES.values()] + ["More partners"]
    order.sort(key=lambda g: wanted.index(g) if g in wanted else len(wanted))
    out = []
    for i, g in enumerate(order):
        cards = "".join(partner_card(p, rel) for p in groups[g])
        if i == len(order) - 1:
            cards += partner_join_card(join_href)
        out.append(f'<div class="pnet-group"><h3 class="pnet-group-h">{esc(g)} <span>{len(groups[g])}</span></h3><div class="pcards">{cards}</div></div>')
    return "".join(out)


def build_partners_page(cfg, partners=()):
    rel = "../"
    base = cfg["base_url"].rstrip("/")
    feats = [
        ("A ready-made news section", "Fresh sports business news for your readers, without sourcing it."),
        ("Only what fits your audience", "Pick your categories. Cover one sport? We'll set up a feed for just that sport."),
        ("Story leads", "Any release can become a story you write up in your own words."),
        ("Your name on the wire", "Every partner is listed on this page, with a link."),
    ]
    feat_html = "".join(f'<div class="feature"><h3>{esc(h)}</h3><p>{esc(t)}</p></div>' for h, t in feats)
    cats = "".join(f'<a class="chip" href="{rel}category/{slugify(c)}/index.html">{esc(c)}</a>' for c in cfg["categories"])
    formats = [
        ("RSS feed", "Your own feed link, filtered to your categories, sports and topics. Works with beehiiv (Pro), Mailchimp and WordPress."),
        ("Weekly email section", "Your own section page with the newest releases, ready to copy and paste. Works anywhere, including Substack."),
        ("Pick and post", "Browse the releases and share the ones you like on your site, community or socials."),
    ]
    fmt_html = "".join(f'<div class="feature"><h3>{esc(h)}</h3><p>{esc(t)}</p></div>' for h, t in formats)
    rules = [
        ("tag", "Always labeled", "Every item is labeled as a press release."),
        ("link", "Credit stays intact", "Keep the text, media contact and link back."),
        ("skip", "You choose what runs", "Skip any release, any time, for any reason."),
        ("check", "Free, no strings", "No cost, no minimums, no contract."),
    ]
    rules_html = "".join(f'<li class="rule"><span class="rule-icon" aria-hidden="true">{RULE_ICONS[i]}</span>'
                         f'<h3>{esc(h)}</h3><p>{esc(t)}</p></li>' for i, h, t in rules)
    partners = [p for p in partners if p.get("listed")]
    mail = f"{rel}partners/join/index.html"
    network = partner_network_html(partners, rel, mail)
    n = len(partners)
    count = f'<span class="pnet-count">{n} partner{"s" if n != 1 else ""}</span>' if partners else ""
    proof = (f'<div class="pcta-proof">{partner_logo_stack(partners, rel)}'
             f'<span>Join {n} partner{"s" if n != 1 else ""} already in the network</span></div>') if partners else ""
    body = f"""
<section class="hero">
  <div class="wrap">
    <p class="eyebrow"><span class="pulse" aria-hidden="true"></span>Free for partners</p>
    <h1>Become an Asset Arena Wire Partner</h1>
    <p class="lede">A ready-made section of sports business news for your readers. It's free, it takes no work on your end, and you only get the news that fits your audience.</p>
    <div class="ctas"><a class="btn btn-accent btn-lg" href="{esc(mail)}">Become a partner</a><a class="btn btn-ghost-dark" href="{rel}feeds/index.html">See the feeds</a></div>
    <p class="hero-note">Free, no contract.</p>
  </div>
</section>

<section class="section pnet">
  <div class="wrap">
    <div class="section-head"><h2>The partner network</h2>{count}</div>
    <p class="section-intro pnet-intro">Newsletters, podcasts and communities that bring Asset Arena Wire news to their readers, each in the categories they choose.</p>
    {network}
  </div>
</section>

<section class="section alt">
  <div class="wrap">
    <div class="section-head"><h2>What you get</h2></div>
    <div class="features">{feat_html}</div>
  </div>
</section>

<section class="section">
  <div class="wrap">
    <div class="section-head"><h2>Pick your categories</h2></div>
    <div class="chips">{cats}</div>
    <div class="section-head" style="margin-top:40px"><h2>How it reaches you</h2></div>
    <div class="features">{fmt_html}</div>
  </div>
</section>

<section class="section alt">
  <div class="wrap">
    <div class="section-head"><h2>The ground rules</h2></div>
    <ul class="rules">{rules_html}</ul>
  </div>
</section>

<section class="section pcta-section">
  <div class="wrap">
    <div class="pcta">
      <div class="pcta-copy">
        <p class="eyebrow"><span class="pulse" aria-hidden="true"></span>Free to join</p>
        <h2>Join the partner network</h2>
        <p class="pcta-lede">Pick your categories and we'll set up a ready-made section of sports business news for your readers. Free, no contract.</p>
        {proof}
      </div>
      <div class="pcta-go"><a class="btn btn-accent btn-lg" href="{esc(mail)}">Join as a partner</a></div>
    </div>
  </div>
</section>"""
    return page(cfg, title="Become a partner", description="Free, ready-made sports business news for your newsletter or community, filtered to your categories.",
                rel=rel, body=body, path="partners/")


def build_partner_join(cfg):
    rel = "../../"
    endpoint = json.dumps(cfg.get("partner_endpoint", ""))
    mail_to = json.dumps(cfg["contact_email"])
    cats = "".join(
        f'<label class="check"><input type="checkbox" name="cat" value="{esc(c)}"><span>{esc(c)}</span></label>' for c in cfg["categories"]
    )
    platform_opts = "".join(f"<option>{esc(v['label'])}</option>" for v in PLATFORMS.values())
    body = f"""
<section class="section">
  <div class="wrap narrow">
    <p class="eyebrow dark">Partner network</p>
    <h1 class="page-title">Join as a partner</h1>
    <p class="section-intro">Free, no contract. Tell us about your audience and where your newsletter or site lives, and within the week we'll send your own section page and feed link.</p>
    <form id="partner-form" novalidate>
      <h2 class="form-h">You</h2>
      <div class="grid">
        <label>Your name<input name="name" required autocomplete="name"></label>
        <label>Email<input name="email" type="email" required autocomplete="email"></label>
      </div>
      <h2 class="form-h">Your publication or community</h2>
      <div class="grid">
        <label>Name<input name="publication" required></label>
        <label>Link<input name="link" type="url" placeholder="https://"></label>
        <label>Type<select name="type" required><option value="">Choose one</option><option>Newsletter</option><option>Community</option><option>Podcast</option><option>Website or blog</option><option>Other</option></select></label>
        <label>Rough audience size<select name="audience"><option value="">Choose one</option><option>Under 1,000</option><option>1,000 to 5,000</option><option>5,000 to 25,000</option><option>25,000 to 100,000</option><option>100,000+</option></select></label>
      </div>
      <h2 class="form-h">What your readers want</h2>
      <fieldset class="checks"><legend class="sr">Categories</legend>{cats}</fieldset>
      <div class="grid" style="margin-top:16px">
        <label class="full">Sport focus (optional)<input name="sport" placeholder="e.g. basketball, golf, women's sports. Leave blank for all sports."></label>
        <label class="full">What does your newsletter or site run on?<select name="platform" required><option value="">Choose one</option>{platform_opts}</select></label>
        <label class="full">How should it reach you?<select name="format" required><option value="">Choose one</option><option>RSS feed</option><option>Weekly email section</option><option>Pick and post</option><option>Not sure yet</option></select></label>
        <label class="full">Anything else we should know? (optional)<textarea name="notes" rows="3"></textarea></label>
        <label class="hp" aria-hidden="true">Leave blank<input name="company_url" tabindex="-1" autocomplete="off"></label>
      </div>
      <div class="submit-row">
        <button class="btn btn-accent" id="cta" type="submit">Join the partner network</button>
        <p class="status" id="status" role="status"></p>
      </div>
    </form>
    <div class="thanks" id="thanks" hidden>
      <h2>Thanks for joining!</h2>
      <p>We'll email you within the week with your own section page, your feed link and setup steps for your platform.</p>
    </div>
  </div>
</section>
<script>
const ENDPOINT = {endpoint};
const MAIL_TO = {mail_to};
const form = document.getElementById('partner-form');
const statusEl = document.getElementById('status');
const cta = document.getElementById('cta');
form.addEventListener('submit', async (e) => {{
  e.preventDefault();
  if (!form.reportValidity()) return;
  const fd = new FormData(form);
  const cats = fd.getAll('cat');
  if (!cats.length) {{ statusEl.textContent = 'Please pick at least one category.'; return; }}
  fd.delete('cat'); fd.set('categories', cats.join(', '));
  // The platform also rides at the top of Notes, so it arrives even where the sheet has no Platform column yet.
  fd.set('notes', ('Platform: ' + fd.get('platform') + '\\n' + (fd.get('notes') || '')).trim());
  if (!ENDPOINT || ENDPOINT.indexOf('script.google.com') === -1) {{
    const lines = ['Name: ' + fd.get('name'), 'Email: ' + fd.get('email'), 'Publication: ' + fd.get('publication') + ' ' + fd.get('link'),
      'Type: ' + fd.get('type'), 'Audience: ' + fd.get('audience'), 'Categories: ' + fd.get('categories'),
      'Sport focus: ' + (fd.get('sport') || 'any'), 'Format: ' + fd.get('format'), '', fd.get('notes') || ''];
    location.href = 'mailto:' + MAIL_TO + '?subject=' + encodeURIComponent('Asset Arena Wire partner: ' + fd.get('publication')) + '&body=' + encodeURIComponent(lines.join('\\n'));
    statusEl.textContent = 'Your email app should open with everything filled in. Just hit send.';
    return;
  }}
  cta.disabled = true;
  statusEl.textContent = 'Sending...';
  try {{
    await fetch(ENDPOINT, {{ method: 'POST', mode: 'no-cors', body: new URLSearchParams(fd) }});
    form.hidden = true;
    document.getElementById('thanks').hidden = false;
    window.scrollTo({{ top: 0, behavior: 'smooth' }});
  }} catch (err) {{
    statusEl.textContent = 'Something went wrong. Please try again.';
    cta.disabled = false;
  }}
}});
</script>"""
    return page(cfg, title="Join as a partner", description="Join the Asset Arena Wire partner network. Free sports business news for your readers, filtered to your categories.",
                rel=rel, body=body, path="partners/join/")


# ---------------------------------------------------------------- partner section pages

SECTION_JS = r"""
(function () {
  const D = JSON.parse(document.getElementById('section-data').textContent);
  const $ = (id) => document.getElementById(id);
  const esc = (s) => String(s || '').replace(/[&<>"']/g, (c) => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]));
  const pad = (n) => String(n).padStart(2, '0');
  const now = new Date();
  const from = new Date(now.getFullYear(), now.getMonth(), now.getDate() - D.cadence);
  const cutoff = from.getFullYear() + '-' + pad(from.getMonth() + 1) + '-' + pad(from.getDate());
  const all = D.mine.map((it) => Object.assign({}, it, {on: it.date >= cutoff}))
    .concat(D.others.map((it) => Object.assign({}, it, {on: false, other: true})));

  function row(it, i) {
    return '<li><input type="checkbox" id="r' + i + '" data-i="' + i + '"' + (it.on ? ' checked' : '') + '>' +
      '<label class="pick-text" for="r' + i + '"><span class="pick-meta">' + esc(it.day) + ' · ' + esc(it.category) + ' · ' + esc(it.org) + '</span>' +
      '<span class="pick-head">' + esc(it.headline) + '</span></label>' +
      '<button type="button" class="btn btn-ghost btn-small" data-link="' + i + '">Copy link</button></li>';
  }
  function noteHTML(color) {
    const style = color ? ' style="color:' + color + ';"' : '';
    const link = '<a href="' + esc(D.wire) + '"' + style + '>Asset Arena Wire</a>';
    const n = esc(D.note);
    return n.indexOf('Asset Arena Wire') >= 0 ? n.replace('Asset Arena Wire', link) : n + ' Via ' + link + '.';
  }
  function emailRow(it) {
    const label = '<div style="font-size:11px;letter-spacing:1px;text-transform:uppercase;color:#888888;">Press release &middot; ' +
      (D.style === 'compact' ? '' : esc(it.category) + ' &middot; ') + esc(it.day) + '</div>';
    if (D.style === 'compact') {
      return '<tr><td style="padding:10px 0;border-bottom:1px solid #e5e5e5;">' + label +
        '<a href="' + esc(it.url) + '" style="font-size:15px;line-height:21px;font-weight:bold;color:#111111;text-decoration:none;">' + esc(it.headline) + '</a></td></tr>';
    }
    return '<tr><td style="padding:14px 0;border-bottom:1px solid #e5e5e5;">' + label +
      '<a href="' + esc(it.url) + '" style="display:block;margin-top:4px;font-size:17px;line-height:23px;font-weight:bold;color:#111111;text-decoration:none;">' + esc(it.headline) + '</a>' +
      (it.sub ? '<div style="margin-top:4px;font-size:14px;line-height:20px;color:#444444;">' + esc(it.sub) + '</div>' : '') + '</td></tr>';
  }
  function emailHTML(items) {
    return '<table width="100%" cellpadding="0" cellspacing="0" border="0" style="border-collapse:collapse;font-family:Helvetica,Arial,sans-serif;">' +
      '<tr><td style="padding:0 0 8px;border-bottom:2px solid #111111;font-size:13px;font-weight:bold;letter-spacing:1px;text-transform:uppercase;color:#111111;">' + esc(D.title) + '</td></tr>' +
      items.map(emailRow).join('') +
      '<tr><td style="padding:12px 0 0;font-size:12px;line-height:18px;color:#777777;">' + noteHTML('#777777') + '</td></tr></table>';
  }
  function richHTML(items) {
    return '<h3>' + esc(D.title) + '</h3>' + items.map((it) =>
      '<p><a href="' + esc(it.url) + '"><strong>' + esc(it.headline) + '</strong></a><br>Press release · ' +
      (D.style === 'compact' ? '' : esc(it.category) + ' · ') + esc(it.day) +
      (it.sub && D.style !== 'compact' ? '<br>' + esc(it.sub) : '') + '</p>').join('') +
      '<p><em>' + noteHTML('') + '</em></p>';
  }
  function plainText(items) {
    return [D.title.toUpperCase(), ''].concat(items.map((it) => it.headline + '\nPress release, ' +
      (D.style === 'compact' ? '' : it.category + ', ') + it.day + (it.sub && D.style !== 'compact' ? '\n' + it.sub : '') +
      '\n' + it.url + '\n'), [D.note]).join('\n');
  }
  function chosen() {
    return all.filter((it) => it.on).sort((a, b) => (a.date < b.date ? 1 : a.date > b.date ? -1 : 0));
  }
  function render() {
    const items = chosen();
    $('preview').innerHTML = items.length ? emailHTML(items) : '<p class="muted">Tick at least one release to see your section.</p>';
    $('copy-section').disabled = $('copy-html').disabled = !items.length;
    $('quiet').hidden = !quiet || items.length > 0;
  }
  async function copyText(text) {
    try { await navigator.clipboard.writeText(text); return true; } catch (e) {}
    const ta = document.createElement('textarea');
    ta.value = text; ta.style.position = 'fixed'; ta.style.opacity = '0';
    document.body.appendChild(ta); ta.select();
    let ok = false; try { ok = document.execCommand('copy'); } catch (e) {}
    ta.remove(); return ok;
  }
  async function copyRich(html, text) {
    try {
      if (window.ClipboardItem && navigator.clipboard && navigator.clipboard.write) {
        await navigator.clipboard.write([new ClipboardItem({
          'text/html': new Blob([html], {type: 'text/html'}),
          'text/plain': new Blob([text], {type: 'text/plain'})
        })]);
        return true;
      }
    } catch (e) {}
    const box = document.createElement('div');
    box.innerHTML = html; box.style.position = 'fixed'; box.style.left = '-9999px';
    document.body.appendChild(box);
    const range = document.createRange(); range.selectNodeContents(box);
    const sel = window.getSelection(); sel.removeAllRanges(); sel.addRange(range);
    let ok = false; try { ok = document.execCommand('copy'); } catch (e) {}
    sel.removeAllRanges(); box.remove(); return ok;
  }
  function flash(btn, ok) {
    const was = btn.textContent;
    btn.textContent = ok ? 'Copied' : 'Copy failed';
    setTimeout(() => { btn.textContent = was; }, 1600);
  }
  function say(text) { $('copy-status').textContent = text; }
  // Tells release reports which releases this partner picked for an issue.
  function logCopy(items) {
    if (window.aawHit) window.aawHit({kind: 'copy', partner: D.partner, releases: items.map((it) => it.slug).join(' ')});
  }

  $('mine').innerHTML = all.map((it, i) => (it.other ? '' : row(it, i))).join('') ||
    '<li class="pick-empty">No releases in your categories yet. Your first section starts with the first one.</li>';
  $('others').innerHTML = all.map((it, i) => (it.other ? row(it, i) : '')).join('');
  $('more-wrap').hidden = !D.others.length;
  // A quiet stretch: their categories have releases, just none since their last issue.
  const quiet = D.mine.length > 0 && !D.mine.some((it) => it.date >= cutoff);
  if (quiet && !D.others.length) $('quiet').textContent = 'Nothing new in your categories right now. Skip the section this time.';
  render();

  document.addEventListener('change', (e) => {
    const i = e.target.getAttribute && e.target.getAttribute('data-i');
    if (i !== null && i !== undefined) { all[+i].on = e.target.checked; render(); }
  });
  document.addEventListener('click', async (e) => {
    const t = e.target.closest ? e.target.closest('button') : null;
    if (!t) return;
    if (t.hasAttribute('data-link')) {
      const it = all[+t.getAttribute('data-link')];
      const ok = await copyText(it.url);
      flash(t, ok);
      if (ok) logCopy([it]);
    } else if (t.hasAttribute('data-copy')) {
      flash(t, await copyText($(t.getAttribute('data-copy')).textContent));
    } else if (t.id === 'copy-section') {
      const items = chosen();
      const ok = await copyRich(richHTML(items), plainText(items));
      say(ok ? 'Section copied. Paste it into your post.' : 'Copy did not work in this browser. Select the preview and copy it instead.');
      if (ok) logCopy(items);
    } else if (t.id === 'copy-html') {
      const items = chosen();
      const ok = await copyText(emailHTML(items));
      say(ok ? 'HTML copied. Paste it into an HTML block.' : 'Copy did not work in this browser.');
      if (ok) logCopy(items);
    }
  });
})();
"""


def join_and(names):
    names = list(names)
    return names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]


def partner_covers(p):
    """Plain words for what a partner's feed carries."""
    cats, tops, sps = p.get("categories") or [], p.get("topics") or [], p.get("sports") or []
    what = (join_and(sps) + " ") if sps else ""
    where = ("in " + join_and(cats)) if cats else ("" if tops else "across every category")
    plus = ((", plus anything tagged " if cats else "tagged ") + join_and(tops)) if tops else ""
    return f"the newest {what}press releases {where}{plus}".strip()


def section_item(cfg, r, utm):
    base = cfg["base_url"].rstrip("/")
    return {
        "date": r["date"],
        "day": r["_date"].strftime("%b %-d"),
        "headline": plain(r["headline"]),
        "sub": plain(r.get("subheadline", "")),
        "category": r["category"],
        "org": r["organization"]["name"],
        "slug": r["slug"],
        "url": f"{base}/news/{r['slug']}/?{utm}",
    }


def build_partner_section(cfg, p, releases):
    """A partner's unlisted section page: setup for their platform, then releases ready to paste."""
    rel = "../../"
    base = cfg["base_url"].rstrip("/")
    utm = partner_utm(p)
    pub = [r for r in releases if r["status"] == "published"]
    mine = [r for r in pub if partner_match(p, r)][:30]
    recent = date.today() - timedelta(days=60)
    others = [r for r in pub if not partner_match(p, r) and r["_date"] >= recent][:12]
    plat = PLATFORMS[p.get("platform", "other")]
    title = p.get("section_title") or DEFAULT_SECTION_TITLE
    note = p.get("section_note") or DEFAULT_SECTION_NOTE
    cadence = p.get("cadence_days", 7)
    feed_url = f"{base}/p/{p['code']}/feed.xml"
    data = {
        "title": title, "note": note, "wire": f"{base}/?{utm}", "style": p.get("style", "full"), "cadence": cadence,
        "partner": p["id"],
        "mine": [section_item(cfg, r, utm) for r in mine],
        "others": [section_item(cfg, r, utm) for r in others],
    }
    steps = "".join(f"<li>{esc(s)}</li>" for s in plat["steps"])
    mailchimp = ""
    if p.get("platform") == "mailchimp":
        snippet = (f"*|FEEDBLOCK:{feed_url}|*\n<h3>{title}</h3>\n*|FEEDITEMS:[$count=5]|*\n"
                   '<p><strong><a href="*|FEEDITEM:URL|*">*|FEEDITEM:TITLE|*</a></strong><br>\n'
                   "Press release, *|FEEDITEM:DATE|*<br>\n*|FEEDITEM:CONTENT|*</p>\n*|END:FEEDITEMS|*\n"
                   f"<p><em>{note}</em></p>\n*|END:FEEDBLOCK|*")
        mailchimp = (f'<p class="setup-label"><b>Mailchimp snippet</b></p><pre class="snippet" id="mc-snippet">{esc(snippet)}</pre>'
                     '<button class="btn btn-ghost btn-small" type="button" data-copy="mc-snippet">Copy snippet</button>')
    feed_note = "" if plat["feed"] or p.get("format") == "RSS feed" else '<p class="muted small">Only needed if your tool can read RSS.</p>'
    data_json = json.dumps(data).replace("</", "<\\/")
    body = f"""
<section class="section">
  <div class="wrap narrow">
    <p class="eyebrow dark">Your Asset Arena Wire section</p>
    <h1 class="page-title">{esc(p['name'])}</h1>
    <p class="section-intro">Bookmark this page. It always has {esc(partner_covers(p))}, ready to drop into your issue. The link is just for you and isn't listed anywhere.</p>

    <div class="setup">
      <h2 class="form-h">How to add it on {esc(plat.get('name', plat['label']))}</h2>
      <ol>{steps}</ol>
      {mailchimp}
      <p class="setup-label"><b>Your feed link</b></p>
      <div class="codebox"><code id="feed-url">{esc(feed_url)}</code><button class="btn btn-ghost btn-small" type="button" data-copy="feed-url">Copy feed link</button></div>
      {feed_note}
    </div>

    <h2 class="form-h">Pick the releases for this issue</h2>
    <p class="muted">Releases from the last {cadence} days are ticked. Untick any you'd rather skip.</p>
    <ul class="pick" id="mine"></ul>
    <p class="quiet" id="quiet" hidden>Nothing new in your categories in the last {cadence} days. Skip the section this time, or add a release from another category below.</p>
    <details class="more" id="more-wrap"><summary>Quiet week? Add a release from another category</summary><ul class="pick" id="others"></ul></details>

    <div class="copy-row">
      <button class="btn btn-accent" type="button" id="copy-section">Copy section</button>
      <button class="btn btn-ghost" type="button" id="copy-html">Copy HTML</button>
      <span class="status" id="copy-status" role="status"></span>
    </div>
    <p class="muted small">Copy section pastes into your editor (Substack, beehiiv, Kit, LinkedIn). Copy HTML goes into an HTML block (beehiiv HTML snippet, Ghost HTML card).</p>

    <h2 class="form-h">Preview</h2>
    <div class="preview" id="preview"><p class="muted">Loading your section...</p></div>
    <noscript><p class="quiet">The copy buttons need JavaScript. Your feed link above works without it.</p></noscript>

    <h2 class="form-h">The ground rules</h2>
    <ul class="notes">
      <li>Every item stays labeled as a press release.</li>
      <li>When you run a full release, keep the text, media contact and link back.</li>
      <li>Skip any release, any time, for any reason.</li>
    </ul>
    <p class="muted">Want different categories, or something isn't working? Email <a href="mailto:{esc(cfg['contact_email'])}">{esc(cfg['contact_email'])}</a>.</p>
  </div>
</section>
<script type="application/json" id="section-data">{data_json}</script>
<script>{SECTION_JS}</script>"""
    return page(cfg, title=f"{p['name']}: your Asset Arena Wire section", description=f"Asset Arena Wire press releases for {p['name']}.",
                rel=rel, body=body, path=f"p/{p['code']}/", extra_head='<meta name="robots" content="noindex, nofollow">',
                tail=track_script(cfg, {"kind": "partner"}))


def load_terms():
    path = ROOT / "terms.json"
    if not path.exists():
        return None, []
    terms = json.loads(path.read_text(encoding="utf-8"))
    errors = []
    for text in walk_strings(terms):
        if any(d in text for d in BANNED_DASHES):
            errors.append("terms.json: contains an em or en dash")
            break
    return terms, errors


def build_terms_page(cfg, terms):
    rel = "../"
    email_re = re.compile(r"\b([A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[a-z]{2,})\b")

    def para(text):
        return email_re.sub(r'<a href="mailto:\1">\1</a>', inline(text))

    sections = "".join(
        f'<h2 class="form-h">{esc(s["heading"])}</h2><p>{para(s["text"])}</p>' for s in terms["sections"]
    )
    updated = nice_date(datetime.strptime(terms["updated"], "%Y-%m-%d").date())
    body = f"""
<section class="section">
  <div class="wrap narrow">
    <p class="eyebrow dark">Terms</p>
    <h1 class="page-title">{esc(terms["title"])}</h1>
    <p class="section-intro">{para(terms["intro"])} Last updated {esc(updated)}.</p>
    {sections}
  </div>
</section>"""
    return page(cfg, title=terms["title"], description=f"Terms for the {cfg['site_name']} Founding Membership.",
                rel=rel, body=body, path="terms/")


def load_faq():
    path = ROOT / "faq.json"
    if not path.exists():
        return None, []
    faq = json.loads(path.read_text(encoding="utf-8"))
    errors = []
    for text in walk_strings(faq):
        if any(d in text for d in BANNED_DASHES):
            errors.append("faq.json: contains an em or en dash")
            break
    status = faq.get("status", "published")
    if status not in ("draft", "published"):
        errors.append('faq.json: status must be "draft" or "published"')
    token = faq.get("preview_token")
    if token is not None and not PREVIEW_RE.match(str(token)):
        errors.append("faq.json: preview_token must be 16 to 64 lowercase letters or digits")
    return faq, errors


def build_faq_page(cfg, faq, preview=False):
    """/faq/: questions grouped by topic, each a closed <details>, plus FAQPage structured data.

    While faq.json has status "draft", it builds only to the unlisted, noindex /preview/<preview_token>/
    page for review, with no footer link, founding page link or sitemap entry.
    """
    rel = "../../" if preview else "../"
    banner = ('<p class="draft-banner">Draft preview for review. This page is private and not published yet.</p>'
              if preview else "")
    email_re = re.compile(r"\b([A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[a-z]{2,})\b")

    def para(text):
        return email_re.sub(r'<a href="mailto:\1">\1</a>', inline(text))

    groups, questions = [], []
    for g in faq["groups"]:
        items = "".join(
            f'<details class="faq-item"><summary>{esc(i["q"])}</summary><p>{para(i["a"])}</p></details>'
            for i in g["items"]
        )
        groups.append(f'<h2 class="form-h">{esc(g["heading"])}</h2><div class="faq-group">{items}</div>')
        questions += [{"@type": "Question", "name": i["q"], "acceptedAnswer": {"@type": "Answer", "text": plain(i["a"])}}
                      for i in g["items"]]
    data = json.dumps({"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": questions}, ensure_ascii=False)
    body = f"""
<section class="section">
  <div class="wrap narrow faq">
    {banner}
    <p class="eyebrow dark">FAQ</p>
    <h1 class="page-title">{esc(faq["title"])}</h1>
    <p class="section-intro">{para(faq["intro"])}</p>
    {"".join(groups)}
    <p class="muted faq-foot">Read the full <a href="{rel}terms/index.html">Founding Membership terms</a>, or <a href="{rel}submit/index.html">submit a release</a>.</p>
  </div>
</section>"""
    desc = f"How {cfg['site_name']} works: pricing, the Founding Membership, review, timing, distribution and reports."
    if preview:
        return page(cfg, title=faq["title"], description=desc, rel=rel, body=body,
                    path=f"preview/{faq['preview_token']}/", extra_head='<meta name="robots" content="noindex, nofollow">')
    return page(cfg, title=faq["title"], description=desc, rel=rel, body=body, path="faq/",
                extra_head='<script type="application/ld+json">' + data.replace("</", "<\\/") + "</script>")


def build_sitemap(cfg, releases):
    base = cfg["base_url"].rstrip("/")
    pub = [r for r in releases if r["status"] == "published"]
    latest = max((r["date"] for r in pub), default=None)
    urls = [(f"{base}/", latest), (f"{base}/submit/", None), (f"{base}/feeds/", None), (f"{base}/terms/", None)] + ([(f"{base}/faq/", None)] if FAQ_LIVE else []) + [(f"{base}/founding/", None), (f"{base}/partners/", None), (f"{base}/partners/join/", None)]
    for c in cfg["categories"]:
        urls.append((f"{base}/category/{slugify(c)}/", max((r["date"] for r in pub if c in rel_categories(r)), default=None)))
    for kind in ("sport", "topic"):
        for n in sorted(LIVE[kind + "s"]):
            urls.append((f"{base}/{kind}/{slugify(n)}/", max(r["date"] for r in pub if n in r.get(kind + "s", []))))
    urls += [(f"{base}/news/{r['slug']}/", r.get("updated") or r["date"]) for r in pub]
    body = "".join(
        f"<url><loc>{esc(u)}</loc>" + (f"<lastmod>{m}</lastmod>" if m else "") + "</url>" for u, m in urls
    )
    return f'<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{body}</urlset>\n'


# ---------------------------------------------------------------- main

INDEX_HREF = re.compile(r'href="([^"]*?)index\.html([?#][^"]*)?"')


def clean_href(m):
    """href="partners/index.html" -> href="partners/", so Google only sees one URL per page."""
    prefix, frag = m.group(1), m.group(2) or ""
    if prefix and not prefix.endswith("/"):
        return m.group(0)
    return f'href="{prefix or "./"}{frag}"'


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.suffix == ".html":
        text = INDEX_HREF.sub(clean_href, text)
    path.write_text(text, encoding="utf-8")


def main(argv):
    include_drafts = "--drafts" in argv
    cfg = load_config()
    releases, errors = load_releases(cfg, include_drafts)
    posts, post_errors = load_posts(cfg)
    errors += post_errors
    terms, term_errors = load_terms()
    errors += term_errors
    faq, faq_errors = load_faq()
    errors += faq_errors
    global FAQ_LIVE
    FAQ_LIVE = bool(faq) and faq.get("status", "published") == "published"
    partners, partner_errors = load_partners(cfg)
    errors += partner_errors
    if errors:
        print("Release problems found:", file=sys.stderr)
        for e in errors:
            print("  - " + e, file=sys.stderr)
        return 1
    if "--check" in argv:
        print(f"OK: {len(releases)} release(s), {len(posts)} post(s) and {len(partners)} partner(s) valid.")
        return 0
    published = [r for r in releases if r["status"] == "published"]
    for kind in ("sports", "topics"):
        LIVE[kind] = {n for r in published for n in r.get(kind, [])}

    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir()
    shutil.copytree(ASSETS_DIR, OUT / "assets")
    if IMAGES_DIR.is_dir():
        shutil.copytree(IMAGES_DIR, OUT / "images")
    if (ROOT / "CNAME").exists():
        shutil.copy(ROOT / "CNAME", OUT / "CNAME")
    write(OUT / ".nojekyll", "")

    write(OUT / "index.html", build_home(cfg, releases, posts))
    for r in releases:
        write(OUT / "news" / r["slug"] / "index.html", build_release(cfg, r))
    for r in PREVIEWS:
        write(OUT / "preview" / r["preview_token"] / "index.html", build_release(cfg, r, preview=True))
    for c in cfg["categories"]:
        write(OUT / "category" / slugify(c) / "index.html", build_category(cfg, c, releases, posts))
        write(OUT / "category" / slugify(c) / "feed.xml", build_feed(
            cfg, [r for r in releases if c in rel_categories(r)],
            title=f"{cfg['site_name']}: {c}", path=f"category/{slugify(c)}/feed.xml",
            description=f"{c} press releases from {cfg['site_name']}."))
    for kind in ("sport", "topic"):
        for n in sorted(LIVE[kind + "s"]):
            write(OUT / kind / slugify(n) / "index.html", build_tag_page(cfg, kind, n, releases))
            write(OUT / kind / slugify(n) / "feed.xml", build_feed(
                cfg, [r for r in releases if n in r.get(kind + "s", [])],
                title=f"{cfg['site_name']}: {n}", path=f"{kind}/{slugify(n)}/feed.xml",
                description=f"{n} press releases from {cfg['site_name']}."))
    for p in partners:
        write(OUT / "p" / p["code"] / "index.html", build_partner_section(cfg, p, releases))
        write(OUT / "p" / p["code"] / "feed.xml", build_feed(
            cfg, [r for r in releases if partner_match(p, r)],
            title=f"{cfg['site_name']} for {p['name']}", path=f"p/{p['code']}/feed.xml",
            description=f"Asset Arena Wire press releases picked for {p['name']}: {partner_covers(p)}.",
            utm=partner_utm(p)))
    write(OUT / "submit" / "index.html", build_submit(cfg))
    write(OUT / "404.html", build_404(cfg))
    write(OUT / "feed.xml", build_feed(cfg, releases))
    write(OUT / "feeds" / "index.html", build_feeds_page(cfg))
    if terms:
        write(OUT / "terms" / "index.html", build_terms_page(cfg, terms))
    if FAQ_LIVE:
        write(OUT / "faq" / "index.html", build_faq_page(cfg, faq))
    elif faq and faq.get("preview_token"):
        write(OUT / "preview" / faq["preview_token"] / "index.html", build_faq_page(cfg, faq, preview=True))
    write(OUT / "founding" / "index.html", build_founding_page(cfg))
    write(OUT / "welcome" / "index.html", build_welcome_page(cfg))
    write(OUT / "setup" / "index.html", build_setup_page(cfg))
    write(OUT / "partners" / "index.html", build_partners_page(cfg, partners))
    write(OUT / "partners" / "join" / "index.html", build_partner_join(cfg))
    write(OUT / "sitemap.xml", build_sitemap(cfg, releases))
    write(OUT / "news-sitemap.xml", build_news_sitemap(cfg, releases))
    base = cfg["base_url"].rstrip("/")
    write(OUT / "robots.txt", f"User-agent: *\nAllow: /\nDisallow: /preview/\nDisallow: /p/\nSitemap: {base}/sitemap.xml\nSitemap: {base}/news-sitemap.xml\n")

    print(f"Built {len(releases)} release(s), {len(PREVIEWS)} preview(s), {len(posts)} post(s) "
          f"and {len(partners)} partner section(s) into {OUT.relative_to(ROOT)}/")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
