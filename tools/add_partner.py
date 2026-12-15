#!/usr/bin/env python3
"""Add a distribution partner to partners.json, with its own feed and section page.

Usage:
  python3 tools/add_partner.py --name "CapSignal Sports" --url https://example.com \
      --categories "Investment & Capital,Sports Tech" --platform beehiiv --format "Weekly section" \
      [--id capsignal-sports] [--sports "Basketball"] [--topics "College"] [--cadence 7] \
      [--style full|compact] [--title "Section heading"] [--note "Line under the section"] \
      [--description "One line about their readers"] [--listed] \
      [--type newsletter|podcast|site|community|media] [--logo https://... or assets/partners/<id>.png]

Lists are comma separated and must match config.json. --platform is one of the PLATFORMS
keys in build.py (beehiiv-pro, beehiiv, substack, mailchimp, kit, ghost, wordpress,
linkedin, social, other). --listed shows them on the public /partners/ page, which needs
--url and --description. --type and --logo shape their card there: the type label, and a
logo (an https link to their own logo, or a file saved under assets/partners/). Without a
logo the card shows their initials.

It writes a random unlisted code and prints the partner's section page and feed link.
Both go live after the change is merged and deployed (about a minute).

partners.json is public, like the rest of this repo: never add an email address, a private
note or a partner's numbers. Those live in Attio.
"""
import argparse
import json
import secrets
import string
import sys
import tempfile
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import build  # noqa: E402  (same folder layout the site build uses)

PARTNERS = ROOT / "partners.json"


def names(value):
    return [v.strip() for v in (value or "").split(",") if v.strip()]


def main(argv):
    cfg = build.load_config()
    ap = argparse.ArgumentParser(description="Add a partner to partners.json")
    ap.add_argument("--name", required=True)
    ap.add_argument("--id")
    ap.add_argument("--url", default="")
    ap.add_argument("--description", default="")
    ap.add_argument("--listed", action="store_true")
    ap.add_argument("--categories", default="")
    ap.add_argument("--sports", default="")
    ap.add_argument("--topics", default="")
    ap.add_argument("--platform", default="other", choices=list(build.PLATFORMS))
    ap.add_argument("--format", default="Weekly section", choices=list(build.PARTNER_FORMATS))
    ap.add_argument("--cadence", type=int, default=7)
    ap.add_argument("--style", default="full", choices=list(build.SECTION_STYLES))
    ap.add_argument("--title", default="")
    ap.add_argument("--note", default="")
    ap.add_argument("--type", default="", choices=[""] + list(build.PARTNER_TYPES))
    ap.add_argument("--logo", default="")
    a = ap.parse_args(argv)

    partners = json.loads(PARTNERS.read_text(encoding="utf-8")) if PARTNERS.exists() else []
    pid = a.id or build.slugify(a.name)
    if any(p.get("id") == pid for p in partners):
        sys.exit(f"{pid} is already in partners.json. Edit its entry there instead.")
    entry = {
        "id": pid,
        "name": a.name,
        "url": a.url,
        "description": a.description,
        "listed": a.listed,
        "type": a.type,
        "logo": a.logo,
        "code": "".join(secrets.choice(string.ascii_lowercase + string.digits) for _ in range(24)),
        "categories": names(a.categories),
        "sports": names(a.sports),
        "topics": names(a.topics),
        "platform": a.platform,
        "format": a.format,
        "cadence_days": a.cadence,
        "style": a.style,
        "joined": date.today().isoformat(),
    }
    if a.title:
        entry["section_title"] = a.title
    if a.note:
        entry["section_note"] = a.note

    # Check the new entry with the same rules the build uses, before writing anything.
    original = build.PARTNERS_FILE
    with tempfile.TemporaryDirectory() as tmp:
        trial = Path(tmp) / "partners.json"
        trial.write_text(json.dumps(partners + [entry], ensure_ascii=False), encoding="utf-8")
        try:
            build.PARTNERS_FILE = trial
            _, errors = build.load_partners(cfg)
        finally:
            build.PARTNERS_FILE = original
    if errors:
        sys.exit("Not added:\n  - " + "\n  - ".join(errors))

    partners.append(entry)
    PARTNERS.write_text(json.dumps(partners, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    base = cfg["base_url"].rstrip("/")
    print(f"Added {a.name}.")
    print(f"Section page: {base}/p/{entry['code']}/")
    print(f"Feed:         {base}/p/{entry['code']}/feed.xml")
    print("Live once this change is merged and deployed.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
