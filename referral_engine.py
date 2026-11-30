#!/usr/bin/env python3
"""Build privacy-preserving ServiceApp referral links.

Channel links work without private credentials. Per-user links are generated only
when a CSV of internal user IDs and REFERRAL_SECRET are supplied. Raw IDs are
never written to URLs or reports. This tool does not claim a conversion until
the Android app/backend records the referrer and a conversion event.
"""
from __future__ import annotations
import argparse, csv, hashlib, hmac, os
from pathlib import Path
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

DEFAULT_BASE = "https://serviceappmobi.github.io/Social-Groups-Bot/landing/br-eletricista-sao-paulo/"
CHANNELS = [
    ("Instagram bio", "instagram", "organic_social", "bio"),
    ("Instagram Reels", "instagram", "organic_social", "reels"),
    ("Facebook groups", "facebook", "community", "groups"),
    ("WhatsApp share", "whatsapp", "referral", "share"),
    ("Offline QR", "qr", "offline", "flyer"),
    ("Partner referral", "partner", "referral", "partner"),
]

def token_for(value: str, secret: str | None = None) -> str:
    raw = value.strip().encode("utf-8")
    digest = hmac.new(secret.encode("utf-8"), raw, hashlib.sha256).hexdigest() if secret else hashlib.sha256(raw).hexdigest()
    return "SA" + digest[:12].upper()

def add_params(base: str, params: dict[str, str]) -> str:
    parts = urlsplit(base)
    existing = dict(parse_qsl(parts.query, keep_blank_values=True))
    existing.update(params)
    return urlunsplit((parts.scheme, parts.netloc, parts.path, urlencode(existing), parts.fragment))

def build_report(users_csv: Path | None, output: Path, base_url: str, secret: str | None) -> int:
    lines = [
        "# ServiceApp referral campaign pack", "",
        "> Links are tagged for source attribution. They do not prove an install or referral conversion.",
        "> Per-user attribution requires the Android app/backend to capture the ref value on first open and emit a conversion event.",
        "", "## Channel links",
    ]
    for label, source, medium, content in CHANNELS:
        ref = token_for("channel:" + source + ":" + content)
        url = add_params(base_url, {"ref": ref, "utm_source": source, "utm_medium": medium,
            "utm_campaign": "serviceapp_referral", "utm_content": content})
        lines.append(f"- **{label}:** {url}")
    count = 0
    if users_csv and users_csv.exists():
        if not secret:
            raise SystemExit("REFERRAL_SECRET is required for per-user codes; refusing predictable user codes.")
        lines += ["", "## Per-user links", "", "| Internal user ID (masked) | Referral link |", "|---|---|"]
        with users_csv.open(newline="", encoding="utf-8-sig") as handle:
            reader = csv.DictReader(handle)
            if "user_id" not in (reader.fieldnames or []):
                raise SystemExit("Input CSV must contain a user_id column.")
            seen: set[str] = set()
            for row in reader:
                user_id = (row.get("user_id") or "").strip()
                if not user_id or user_id in seen:
                    continue
                seen.add(user_id)
                code = token_for("user:" + user_id, secret)
                url = add_params(base_url, {"ref": code, "utm_source": "referral",
                    "utm_medium": "user_share", "utm_campaign": "serviceapp_referral", "utm_content": code})
                lines.append(f"| {code[-4:]}… | {url} |")
                count += 1
    else:
        lines += ["", "## Per-user links not generated", "",
            "No users CSV was supplied. Provide a CSV with a user_id column and set REFERRAL_SECRET to generate private, stable codes."]
    output.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Referral pack written: {output} (per-user links: {count})")
    return count

def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--users", default=os.getenv("REFERRAL_USERS_CSV", "referral_users.csv"))
    parser.add_argument("--output", default="referral-pack.md")
    parser.add_argument("--base-url", default=os.getenv("SERVICEAPP_REFERRAL_BASE_URL") or DEFAULT_BASE)
    args = parser.parse_args()
    users = Path(args.users) if args.users and Path(args.users).exists() else None
    build_report(users, Path(args.output), args.base_url, os.getenv("REFERRAL_SECRET"))

if __name__ == "__main__":
    main()
