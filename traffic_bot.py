# traffic_bot.py - ServiceApp Traffic Bot
# Landings are generated and hosted by ServiceAppmobi/Social-Groups-Bot GitHub Pages.
# Keep every slug aligned with generate_landing.py in that repository.

LANDING_BASE = "https://serviceappmobi.github.io/Social-Groups-Bot/landing/"

# (landing slug, city, Portuguese service, Spanish service, language)
# These slugs must match the generated BR/MX pages exactly.
# Wszystkie 20 miast i 5 kategorii zgodnych z generate_landing.py w Social-Groups-Bot.
BR_CITIES = [
    ("sao-paulo", "Sao Paulo"),
    ("rio-de-janeiro", "Rio de Janeiro"),
    ("belo-horizonte", "Belo Horizonte"),
    ("brasilia", "Brasilia"),
    ("salvador", "Salvador"),
    ("fortaleza", "Fortaleza"),
    ("curitiba", "Curitiba"),
    ("recife", "Recife"),
    ("porto-alegre", "Porto Alegre"),
    ("manaus", "Manaus"),
    ("belem", "Belem"),
    ("goiania", "Goiania"),
    ("campinas", "Campinas"),
    ("guarulhos", "Guarulhos"),
    ("sao-luis", "Sao Luis"),
    ("maceio", "Maceio"),
    ("natal", "Natal"),
    ("joao-pessoa", "Joao Pessoa"),
    ("teresina", "Teresina"),
    ("florianopolis", "Florianopolis"),
]
BR_SERVICES = [
    ("encanador", "Encanador"),
    ("eletricista", "Eletricista"),
    ("diarista", "Diarista"),
    ("pintor", "Pintor"),
    ("marceneiro", "Marceneiro"),
]
KEYWORDS = [
    (f"br-{service}-{city_slug}", city_name, service, service, "pt")
    for city_slug, city_name in BR_CITIES
    for service, _service_name in BR_SERVICES
] + [
    ("mx-plomero-ciudad-de-mexico", "Ciudad de Mexico", "encanador", "plomero", "es"),
    ("mx-electricista-ciudad-de-mexico", "Ciudad de Mexico", "eletricista", "electricista", "es"),
    ("mx-limpieza-ciudad-de-mexico", "Ciudad de Mexico", "faxina", "limpieza", "es"),
]

import datetime
import sys

MAX_ISSUE_CHARS = 55000


def landing_url(slug):
    return LANDING_BASE + slug + "/"


def render_entry(slug, city, pt_service, es_service, lang):
    link = landing_url(slug)
    if lang == "es":
        service = es_service
        title = service + " en " + city + " - Pide ahora en ServiceApp"
        post = (
            "Necesitas "
            + service
            + " en "
            + city
            + "? No necesitas buscar prestadores, la app lo hace por ti. Espera minima. "
            + "Si el prestador acepta, te contacta de inmediato. Descarga gratis: "
            + link
            + " Cuenta oficial ServiceApp"
        )
        reels = (
            "Reels 15 sek: Prestador de "
            + city
            + ". Texto en pantalla: Necesitas "
            + service
            + " en "
            + city
            + "? Descarga ServiceApp. CTA: Descargar gratis. Landing: "
            + link
        )
        disclosure = "Cuenta oficial ServiceApp"
    else:
        service = pt_service
        title = service + " em " + city + " - Peca agora no ServiceApp"
        post = (
            "Precisa de "
            + service
            + " em "
            + city
            + "? Voce nao precisa procurar prestadores, o app faz isso por voce. Espera minima. "
            + "Se o prestador aceitar, ele entra em contato imediatamente. Baixe gratis: "
            + link
            + " Conta oficial ServiceApp"
        )
        reels = (
            "Reels 15 sek: Prestador de "
            + city
            + ". Texto na tela: Precisa de "
            + service
            + " em "
            + city
            + "? Baixe ServiceApp. CTA: Baixar gratis. Landing: "
            + link
        )
        disclosure = "Conta oficial ServiceApp"
    return "\n".join(
        [
            "### " + title,
            "Landing: " + link,
            "Post para grupo:",
            post,
            "Login para publicar: https://www.instagram.com/direct/inbox/",
            "Reels:",
            reels,
            "Login para publicar Reels: https://www.instagram.com/",
            disclosure,
            "",
        ]
    )


def build_batches(keywords=None, max_chars=MAX_ISSUE_CHARS):
    items = list(KEYWORDS if keywords is None else keywords)
    batches = []
    current = []
    current_len = 0
    # Reserve space for the markdown header
    budget = max(2000, max_chars - 500)
    for entry in items:
        block = render_entry(*entry)
        block_len = len(block) + 1
        if current and current_len + block_len > budget:
            batches.append(current)
            current = [block]
            current_len = block_len
        else:
            current.append(block)
            current_len += block_len
    if current:
        batches.append(current)
    return batches


def generate_daily_issue(today=None, max_chars=MAX_ISSUE_CHARS):
    day = today or datetime.date.today()
    batches = build_batches(KEYWORDS, max_chars=max_chars)
    total_batches = len(batches)
    batch_index = day.toordinal() % total_batches
    selected = batches[batch_index]
    header = [
        "## ServiceApp - Traffic Bot - landing pages, posts and Reels",
        "",
        "Zasady: 1 keyword = 1 dedykowany landing, post i Reels. Linki prowadza do GitHub Pages, NIE do /download?kw=.",
        f"Partia {batch_index + 1}/{total_batches} ({len(selected)} z {len(KEYWORDS)} landing pages; automatyczna rotacja dzienna pod limit 65536 znakow GitHub Issue).",
        "",
    ]
    return "\n".join(header + selected)


if __name__ == "__main__":
    if "--all" in sys.argv[1:]:
        print("## ServiceApp - Traffic Bot - landing pages, posts and Reels\n")
        print("Zasady: 1 keyword = 1 dedykowany landing, post i Reels. Linki prowadza do GitHub Pages, NIE do /download?kw=.\n")
        for kw in KEYWORDS:
            print(render_entry(*kw))
    else:
        print(generate_daily_issue())

