# traffic_bot.py - ServiceApp Traffic Bot (Americas + products)
# Landings are generated/hosted by ServiceAppmobi/Social-Groups-Bot.
# Drafts only: this creates a GitHub Issue with post/Reels copy for manual
# publishing. No AI calls, no auto-posting, no DMs. Any future AI step must
# use DeepSeek only (AI_PROVIDER=deepseek, no Qwen/Gemini fallback).
#
# Changes vs the BR-only version:
# - full MX set (15 cities x 5 services; previously only 3 MX entries);
# - Americas pages from LANDING_MANIFEST (landing-manifest.json) when present;
# - AI Receptionist + Presupuesto South-America pages ONLY when the manifest
#   lists them or SERVICEAPP_PRODUCT_LANDINGS_LIVE=1 (never advertise a
#   not-yet-deployed slug);
# - every link carries UTM per product/country/service/city/format;
# - optional learning weights (LANDING_WEIGHTS_JSON: {"weights": {...}} from
#   the Growth Readiness audit) order the rotation, bounded, exploration
#   every 5th slot. Without measurable metrics all weights stay 1.0.
import datetime
import json
import math
import os
import sys
from pathlib import Path
from urllib.parse import urlencode

LANDING_BASE = os.getenv("LANDING_BASE") or "https://www.serviceapp.mobi/landing/"

BR_CITIES = [
    ("sao-paulo", "Sao Paulo"), ("rio-de-janeiro", "Rio de Janeiro"),
    ("belo-horizonte", "Belo Horizonte"), ("brasilia", "Brasilia"),
    ("salvador", "Salvador"), ("fortaleza", "Fortaleza"),
    ("curitiba", "Curitiba"), ("recife", "Recife"),
    ("porto-alegre", "Porto Alegre"), ("manaus", "Manaus"),
    ("belem", "Belem"), ("goiania", "Goiania"), ("campinas", "Campinas"),
    ("guarulhos", "Guarulhos"), ("sao-luis", "Sao Luis"),
    ("maceio", "Maceio"), ("natal", "Natal"), ("joao-pessoa", "Joao Pessoa"),
    ("teresina", "Teresina"), ("florianopolis", "Florianopolis"),
]
BR_SERVICES = [
    ("encanador", "Encanador"), ("eletricista", "Eletricista"),
    ("diarista", "Diarista"), ("pintor", "Pintor"), ("marceneiro", "Marceneiro"),
]
MX_CITIES = [
    ("ciudad-de-mexico", "Ciudad de Mexico"), ("guadalajara", "Guadalajara"),
    ("monterrey", "Monterrey"), ("puebla", "Puebla"), ("tijuana", "Tijuana"),
    ("merida", "Merida"), ("cancun", "Cancun"), ("leon", "Leon"),
    ("queretaro", "Queretaro"), ("aguascalientes", "Aguascalientes"),
    ("chihuahua", "Chihuahua"), ("hermosillo", "Hermosillo"),
    ("culiacan", "Culiacan"), ("morelia", "Morelia"), ("veracruz", "Veracruz"),
]
MX_SERVICES = [
    ("plomero", "Plomero"), ("electricista", "Electricista"),
    ("limpieza", "Limpieza"), ("pintor", "Pintor"), ("carpintero", "Carpintero"),
]
# South America product pages: (cc, city slug, city name, lang)
SOUTH_AMERICA = [
    ("ar", "buenos-aires", "Buenos Aires", "es"), ("bo", "la-paz", "La Paz", "es"),
    ("br", "sao-paulo", "Sao Paulo", "pt"), ("cl", "santiago", "Santiago", "es"),
    ("co", "bogota", "Bogota", "es"), ("ec", "quito", "Quito", "es"),
    ("gy", "georgetown", "Georgetown", "en"), ("py", "asuncion", "Asuncion", "es"),
    ("pe", "lima", "Lima", "es"), ("sr", "paramaribo", "Paramaribo", "nl"),
    ("uy", "montevideo", "Montevideo", "es"), ("ve", "caracas", "Caracas", "es"),
]
PRODUCTS = ("ai-receptionist", "presupuesto")
# Localised product slugs from generate_landing.py product_slug(): {slug}-{cc}
PRODUCT_SLUG = {
    "pt": {"ai-receptionist": "recepcionista-ia", "presupuesto": "orcamento"},
    "es": {"ai-receptionist": "recepcionista-ia", "presupuesto": "presupuesto"},
    "en": {"ai-receptionist": "ai-receptionist", "presupuesto": "quote"},
    "nl": {"ai-receptionist": "ai-receptionist", "presupuesto": "offerte"},
}
MAX_ISSUE_CHARS = 55000
EXPLORATION_EVERY = 5


def _entry(slug, country, service, city, city_name, service_name, lang, product="marketplace"):
    return {"slug": slug, "country": country, "service": service, "city": city,
            "city_name": city_name, "service_name": service_name,
            "lang": lang, "product": product}


def base_entries():
    out = [_entry(f"br-{s}-{c}", "br", s, c, cn, sn, "pt")
           for c, cn in BR_CITIES for s, sn in BR_SERVICES]
    out += [_entry(f"mx-{s}-{c}", "mx", s, c, cn, sn, "es")
            for c, cn in MX_CITIES for s, sn in MX_SERVICES]
    return out


def product_entries():
    return [_entry(f"{PRODUCT_SLUG[lang][p]}-{cc}", cc, p, city, cn,
                   "AI Receptionist" if p == "ai-receptionist" else "Presupuesto",
                   lang, product=p)
            for cc, city, cn, lang in SOUTH_AMERICA for p in PRODUCTS]


def manifest_entries(path):
    if not path or not Path(path).exists():
        return []
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    rows = data.get("pages") if isinstance(data, dict) else data
    out = []
    for e in rows or []:
        if not isinstance(e, dict) or not (e.get("slug") or e.get("path")):
            continue
        slug = str(e.get("slug") or e.get("path")).strip("/").removeprefix("landing/")
        kind = str(e.get("kind") or "").lower()
        product = str(e.get("product") or "marketplace").lower()
        if kind == "receptionist":
            product = "ai-receptionist"
        elif kind in PRODUCTS:
            product = kind
        elif slug.startswith(("recepcionista-ia-", "ai-receptionist")):
            product = "ai-receptionist"
        elif slug.startswith(("presupuesto", "orcamento-", "quote-", "offerte-")):
            product = "presupuesto"
        out.append(_entry(slug, str(e.get("country") or e.get("country_code") or slug.rsplit("-", 1)[-1]).lower(),
                          str(e.get("service") or product),
                          str(e.get("city") or slug.rsplit("-", 1)[-1]),
                          str(e.get("city_name") or e.get("city") or slug.rsplit("-", 1)[-1]),
                          str(e.get("service_name") or e.get("service") or product),
                          str(e.get("lang") or e.get("language") or "es").split("-")[0].lower(),
                          product=product))
    return out


def load_entries(manifest_path=None, product_live=None):
    manifest = manifest_entries(manifest_path or os.getenv("LANDING_MANIFEST"))
    entries = manifest or base_entries()
    seen = {e["slug"] for e in entries}
    live = product_live if product_live is not None else \
        os.getenv("SERVICEAPP_PRODUCT_LANDINGS_LIVE") == "1"
    if live:
        entries += [e for e in product_entries() if e["slug"] not in seen]
    return entries


# Backwards-compatible name used by the old audit.
KEYWORDS = [(e["slug"], e["city_name"], e["service"], e["service"], e["lang"])
            for e in base_entries()]


def landing_url(entry, fmt="post"):
    params = {"utm_source": "traffic_bot", "utm_medium": "organic_social",
              "utm_campaign": f"serviceapp_{entry['product']}_{entry['country']}_landing",
              "utm_content": f"{entry['service']}_{entry['city']}_{fmt}"}
    return LANDING_BASE.rstrip("/") + "/" + entry["slug"] + "/?" + urlencode(params)


TEXT = {
    "pt": ("Precisa de {s} em {c}? Baixe o ServiceApp grátis, descreva o serviço e fale com profissionais da região: {link} Conta oficial ServiceApp",
           "Reels 15s: {s} em {c}. Texto na tela: Precisa de {s}? Baixe o ServiceApp grátis. Landing: {link}"),
    "es": ("¿Necesitas {s} en {c}? Descarga ServiceApp gratis, describe el servicio y habla con profesionales de tu zona: {link} Cuenta oficial ServiceApp",
           "Reels 15s: {s} en {c}. Texto en pantalla: ¿Necesitas {s}? Descarga ServiceApp gratis. Landing: {link}"),
    "en": ("Need a {s} in {c}? Download ServiceApp free, describe the job and talk to local professionals: {link} Official ServiceApp account",
           "Reels 15s: {s} in {c}. On-screen text: Need a {s}? Download ServiceApp free. Landing: {link}"),
    "fr": ("Besoin d'un {s} à {c} ? Téléchargez ServiceApp gratuitement et décrivez le service : {link} Compte officiel ServiceApp",
           "Reels 15s : {s} à {c}. Texte à l'écran : Besoin d'un {s} ? ServiceApp gratuit. Landing : {link}"),
    "nl": ("Een {s} nodig in {c}? Download ServiceApp gratis en beschrijf de klus: {link} Officieel ServiceApp-account",
           "Reels 15s: {s} in {c}. Tekst in beeld: Een {s} nodig? ServiceApp gratis. Landing: {link}"),
}
PRODUCT_TEXT = {
    "ai-receptionist": {
        "pt": "Trabalha na rua e perde ligações? A AI Receptionist do ServiceApp atende, agenda e confirma. Veja em {c}: {link} Conta oficial ServiceApp",
        "es": "¿Trabajas en campo y pierdes llamadas? La AI Receptionist de ServiceApp atiende, agenda y confirma. Míralo en {c}: {link} Cuenta oficial ServiceApp",
        "en": "Working on site and missing calls? ServiceApp AI Receptionist answers, books and confirms. See it in {c}: {link} Official ServiceApp account",
        "nl": "Onderweg en mist u oproepen? De AI Receptionist van ServiceApp neemt op, plant en bevestigt. Bekijk het in {c}: {link} Officieel ServiceApp-account",
    },
    "presupuesto": {
        "pt": "Precisa enviar orçamento profissional em {c}? Conheça o Presupuesto do ServiceApp: {link} Conta oficial ServiceApp",
        "es": "¿Necesitas enviar presupuestos profesionales en {c}? Conoce Presupuesto de ServiceApp: {link} Cuenta oficial ServiceApp",
        "en": "Need to send professional quotes in {c}? See ServiceApp Presupuesto: {link} Official ServiceApp account",
        "nl": "Professionele offertes versturen in {c}? Bekijk ServiceApp Presupuesto: {link} Officieel ServiceApp-account",
    },
}


def render_entry(entry):
    lang = entry["lang"] if entry["lang"] in TEXT else "es"
    s, c = entry["service_name"], entry["city_name"]
    if entry["product"] in PRODUCT_TEXT:
        post = PRODUCT_TEXT[entry["product"]].get(lang, PRODUCT_TEXT[entry["product"]]["es"])
        post = post.format(c=c, link=landing_url(entry, "post"))
        reels = f"Reels 15s: {s} — {c}. CTA: ServiceApp. Landing: {landing_url(entry, 'reels')}"
    else:
        post_t, reels_t = TEXT[lang]
        post = post_t.format(s=s, c=c, link=landing_url(entry, "post"))
        reels = reels_t.format(s=s, c=c, link=landing_url(entry, "reels"))
    return "\n".join([
        f"### {s} — {c} ({entry['country'].upper()}, {entry['product']})",
        "Landing: " + landing_url(entry, "post"),
        "Post:", post,
        "Login para publicar: https://www.instagram.com/direct/inbox/",
        "Reels:", reels,
        "Login para publicar Reels: https://www.instagram.com/",
        "",
    ])


def page_score(entry, weights):
    w = (weights or {}).get("weights", weights or {})
    vals = [float(w.get(d, {}).get(str(entry.get(d) or "").lower(), 1.0))
            for d in ("product", "country", "service", "city")]
    return max(0.25, min(2.0, math.prod(vals) ** 0.25))


def order_entries(entries, weights=None):
    ranked = sorted(entries, key=lambda e: (-page_score(e, weights), e["slug"]))
    out = []
    while ranked:
        if len(out) % EXPLORATION_EVERY == EXPLORATION_EVERY - 1 and len(ranked) > 1 \
                and page_score(ranked[-1], weights) < page_score(ranked[0], weights):
            out.append(ranked.pop())
        else:
            out.append(ranked.pop(0))
    return out


def load_weights(path=None):
    path = path or os.getenv("LANDING_WEIGHTS_JSON")
    if path and Path(path).exists():
        return json.loads(Path(path).read_text(encoding="utf-8"))
    return None


def build_batches(entries, max_chars=MAX_ISSUE_CHARS):
    batches, current, current_len = [], [], 0
    budget = max(2000, max_chars - 500)
    for entry in entries:
        block = render_entry(entry)
        if current and current_len + len(block) + 1 > budget:
            batches.append(current); current, current_len = [block], len(block) + 1
        else:
            current.append(block); current_len += len(block) + 1
    if current:
        batches.append(current)
    return batches


def generate_daily_issue(today=None, max_chars=MAX_ISSUE_CHARS, entries=None, weights=None):
    day = today or datetime.date.today()
    entries = order_entries(entries if entries is not None else load_entries(),
                            weights if weights is not None else load_weights())
    batches = build_batches(entries, max_chars)
    idx = day.toordinal() % len(batches)
    header = [
        "## ServiceApp - Traffic Bot - Americas landing pages, posts and Reels",
        "",
        "Zasady: 1 keyword = 1 dedykowany landing, post i Reels. Linki z UTM "
        "(product/country/service/city/format). Tylko szkice do ręcznej publikacji, "
        "bez auto-postów/DM. Produkty AI Receptionist/Presupuesto tylko gdy live w manifeście.",
        f"Partia {idx + 1}/{len(batches)} ({len(batches[idx])} z {len(entries)} landing pages; "
        "rotacja dzienna, wagi learning + exploration co 5).",
        "",
    ]
    return "\n".join(header + batches[idx])


if __name__ == "__main__":
    if "--all" in sys.argv[1:]:
        for e in order_entries(load_entries(), load_weights()):
            print(render_entry(e))
    else:
        print(generate_daily_issue())
