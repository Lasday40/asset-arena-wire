#!/usr/bin/env python3
"""Build the Asset Arena Wire static site.

Reads config.json and every releases/*.json file, validates them, and writes
the full site into _site/ (homepage, release pages, category pages, submit
page, feeds page, main and per category RSS feeds, sitemap, Google News
sitemap). Standard library only.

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
BANNED_DASHES = ("\u2013", "\u2014")  # en dash, em dash: house style forbids both


# ---------------------------------------------------------------- helpers

def esc(s):
    return html.escape(str(s or ""), quote=True)


def slugify(s):
    s = s.lower().replace("&", "and")
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-")


def inline(text):
    """Escape text, then allow **bold** and [label](https://url) only."""
    t = esc(text)
    t = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", t)
    t = re.sub(
        r"\[([^\]]+)\]\((https?://[^)\s]+)\)",
        r'<a href="\2" target="_blank" rel="noopener">\1</a>',
        t,
    )
    return t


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


def page(cfg, *, title, description, rel, body, path, og_type="website", extra_head="", og_image=None):
    canonical = cfg["base_url"].rstrip("/") + "/" + path
    og_image = og_image or cfg["base_url"].rstrip("/") + "/assets/asset-arena-wire-icon.png"
    card = "summary_large_image" if "/images/" in og_image else "summary"
    full_title = f"{title} | {cfg['site_name']}" if title != cfg["site_name"] else f"{cfg['site_name']} | {cfg['tagline']}"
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
      <a href="{rel}terms/index.html">Founding Membership terms</a>
    </div>
  </div>
  <div class="wrap fine">Releases are supplied by the organizations named in them and reviewed before publishing. &copy; {date.today().year} Asset Arena.</div>
</footer>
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
        counts[r["category"]] = counts.get(r["category"], 0) + 1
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
    c = r["contact"]
    contact_lines = [esc(c.get("name")), esc(c.get("organization"))]
    if c.get("email"):
        contact_lines.append(f'<a href="mailto:{esc(c["email"])}">{esc(c["email"])}</a>')
    if c.get("phone"):
        contact_lines.append(esc(c["phone"]))
    contact = "<br>".join(x for x in contact_lines if x)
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
    if r.get("tags"):
        ld["keywords"] = ", ".join(r["tags"])
    extra = '<script type="application/ld+json">' + json.dumps(ld).replace("</", "<\\/") + "</script>"
    body = f"""
<article class="release wrap">
  {draft}
  <div class="item-meta"><time datetime="{r['date']}">{nice_date(r['_date'])}</time><a class="chip" href="{rel}category/{slugify(r['category'])}/index.html">{esc(r['category'])}</a>{badge}</div>
  <h1>{inline(r['headline'])}</h1>
  {sub}
  <p class="source">Source: {org_html}</p>
  {figure}
  <div class="release-body">{body_html}</div>
  <div class="release-about">{abouts}</div>
  <div class="release-contact"><h3>Media contact</h3><p>{contact}</p></div>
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
                path=f"news/{r['slug']}/", og_type="article", extra_head=extra, og_image=og_image)


def build_category(cfg, cat, releases, posts=()):
    rel = "../../"
    items = [r for r in releases if r["category"] == cat]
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


def release_html_abs(cfg, r):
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
    c = r["contact"]
    contact = ", ".join(esc(x) for x in (c.get("name"), c.get("organization"), c.get("email"), c.get("phone")) if x)
    if contact:
        parts.append(f"<p><strong>Media contact:</strong> {contact}</p>")
    link = f"{base}/news/{r['slug']}/"
    parts.append(f'<p>Originally published on <a href="{esc(link)}">{esc(cfg["site_name"])}</a>.</p>')
    return "".join(parts)


def build_feed(cfg, releases, title=None, path="feed.xml", description=None):
    base = cfg["base_url"].rstrip("/")
    items = []
    for r in [r for r in releases if r["status"] == "published"][:50]:
        link = f"{base}/news/{r['slug']}/"
        pub = format_datetime(datetime.combine(r["_date"], datetime.min.time(), timezone.utc))
        desc = r.get("subheadline") or r["body"][0]
        cats = "".join(f"<category>{esc(t)}</category>" for t in [r["category"]] + list(r.get("tags", [])))
        img = r.get("image")
        media = ""
        if img:
            ext = Path(img["src"]).suffix.lower().lstrip(".")
            mime = "image/jpeg" if ext in ("jpg", "jpeg") else f"image/{ext}"
            media = f'<media:content url="{esc(base + "/" + img["src"])}" medium="image" type="{mime}"/>'
        content = release_html_abs(cfg, r).replace("]]>", "]]]]><![CDATA[>")
        items.append(f"""<item><title>{esc(r['headline'])}</title><link>{esc(link)}</link><guid isPermaLink="true">{esc(link)}</guid>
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
    rows = [("All releases", f"{base}/feed.xml")]
    rows += [(c, f"{base}/category/{slugify(c)}/feed.xml") for c in cfg["categories"]]
    items = "".join(
        f'<li><b>{esc(name)}</b><br><a href="{esc(url)}"><code>{esc(url)}</code></a></li>' for name, url in rows
    )
    body = f"""
<section class="section">
  <div class="wrap narrow">
    <p class="eyebrow dark">Feeds and syndication</p>
    <h1 class="page-title">Get Asset Arena Wire releases automatically</h1>
    <p class="section-intro">Every release is available as an RSS feed, in full text with images. Use the main feed for everything or pick the categories your readers care about.</p>
    <h2 class="form-h">Feeds</h2>
    <ul class="feed-list">{items}</ul>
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
      <p class="muted">Read the full <a href="{rel}terms/index.html">Founding Membership terms</a>.</p>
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


def build_partners_page(cfg):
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
        ("RSS feed", "Your own feed link, filtered to your categories. Works with beehiiv (Pro), Mailchimp, Kit and WordPress."),
        ("Weekly email section", "A short, paste-ready block of the week's releases. Works anywhere, including Substack."),
        ("Pick and post", "Browse the releases and share the ones you like on your site, community or socials."),
    ]
    fmt_html = "".join(f'<div class="feature"><h3>{esc(h)}</h3><p>{esc(t)}</p></div>' for h, t in formats)
    rules = [
        "Every item is labeled as a press release.",
        "Keep the text, media contact and link back.",
        "Skip any release, any time, for any reason.",
        "No cost, no minimums, no contract.",
    ]
    rules_html = "".join(f"<li>{esc(r)}</li>" for r in rules)
    partners = cfg.get("partners", [])
    if partners:
        plist = "".join(
            f'<li><a href="{esc(p["url"])}" target="_blank" rel="noopener"><b>{esc(p["name"])}</b></a>'
            + (f'<br><span class="muted">{esc(p.get("description", ""))}</span>' if p.get("description") else "")
            + "</li>" for p in partners)
        partner_block = f'<ul class="partner-list">{plist}</ul>'
    else:
        partner_block = '<p class="muted">Our first partners are joining this month. Join now and you\'ll be listed here from the start.</p>'
    mail = f"{rel}partners/join/index.html"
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

<section class="section">
  <div class="wrap">
    <div class="section-head"><h2>What you get</h2></div>
    <div class="features">{feat_html}</div>
  </div>
</section>

<section class="section alt">
  <div class="wrap">
    <div class="section-head"><h2>Pick your categories</h2></div>
    <div class="chips">{cats}</div>
    <div class="section-head" style="margin-top:40px"><h2>How it reaches you</h2></div>
    <div class="features">{fmt_html}</div>
  </div>
</section>

<section class="section">
  <div class="wrap founding-grid">
    <div>
      <h2 class="form-h">The ground rules</h2>
      <ul class="notes">{rules_html}</ul>
    </div>
    <div>
      <h2 class="form-h">Our partners</h2>
      {partner_block}
    </div>
  </div>
</section>

<section class="cta-band">
  <div class="wrap"><h2>Join the partner network</h2><a class="btn btn-accent" href="{esc(mail)}">Join as a partner</a></div>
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
    body = f"""
<section class="section">
  <div class="wrap narrow">
    <p class="eyebrow dark">Partner network</p>
    <h1 class="page-title">Join as a partner</h1>
    <p class="section-intro">Free, no contract. Tell us about your audience and how you'd like the news, and we'll send your feed link or first section within the week.</p>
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
      <p>We'll be in touch within the week with your feed link or first section.</p>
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


def build_sitemap(cfg, releases):
    base = cfg["base_url"].rstrip("/")
    pub = [r for r in releases if r["status"] == "published"]
    latest = max((r["date"] for r in pub), default=None)
    urls = [(f"{base}/", latest), (f"{base}/submit/", None), (f"{base}/feeds/", None), (f"{base}/terms/", None), (f"{base}/founding/", None), (f"{base}/partners/", None), (f"{base}/partners/join/", None)]
    for c in cfg["categories"]:
        urls.append((f"{base}/category/{slugify(c)}/", max((r["date"] for r in pub if r["category"] == c), default=None)))
    urls += [(f"{base}/news/{r['slug']}/", r.get("updated") or r["date"]) for r in pub]
    body = "".join(
        f"<url><loc>{esc(u)}</loc>" + (f"<lastmod>{m}</lastmod>" if m else "") + "</url>" for u, m in urls
    )
    return f'<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{body}</urlset>\n'


# ---------------------------------------------------------------- main

def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def main(argv):
    include_drafts = "--drafts" in argv
    cfg = load_config()
    releases, errors = load_releases(cfg, include_drafts)
    posts, post_errors = load_posts(cfg)
    errors += post_errors
    terms, term_errors = load_terms()
    errors += term_errors
    if errors:
        print("Release problems found:", file=sys.stderr)
        for e in errors:
            print("  - " + e, file=sys.stderr)
        return 1
    if "--check" in argv:
        print(f"OK: {len(releases)} release(s) and {len(posts)} post(s) valid.")
        return 0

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
            cfg, [r for r in releases if r["category"] == c],
            title=f"{cfg['site_name']}: {c}", path=f"category/{slugify(c)}/feed.xml",
            description=f"{c} press releases from {cfg['site_name']}."))
    write(OUT / "submit" / "index.html", build_submit(cfg))
    write(OUT / "404.html", build_404(cfg))
    write(OUT / "feed.xml", build_feed(cfg, releases))
    write(OUT / "feeds" / "index.html", build_feeds_page(cfg))
    if terms:
        write(OUT / "terms" / "index.html", build_terms_page(cfg, terms))
    write(OUT / "founding" / "index.html", build_founding_page(cfg))
    write(OUT / "partners" / "index.html", build_partners_page(cfg))
    write(OUT / "partners" / "join" / "index.html", build_partner_join(cfg))
    write(OUT / "sitemap.xml", build_sitemap(cfg, releases))
    write(OUT / "news-sitemap.xml", build_news_sitemap(cfg, releases))
    base = cfg["base_url"].rstrip("/")
    write(OUT / "robots.txt", f"User-agent: *\nAllow: /\nDisallow: /preview/\nSitemap: {base}/sitemap.xml\nSitemap: {base}/news-sitemap.xml\n")

    print(f"Built {len(releases)} release(s), {len(PREVIEWS)} preview(s) and {len(posts)} post(s) into {OUT.relative_to(ROOT)}/")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
