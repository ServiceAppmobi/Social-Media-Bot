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

def landing_url(slug):
    return LANDING_BASE + slug + "/"

if __name__ == "__main__":
    print("## ServiceApp - Traffic Bot - landing pages, posts and Reels")
    print()
    print("Zasady: 1 keyword = 1 dedykowany landing, post i Reels. Linki prowadza do GitHub Pages, NIE do /download?kw=.")
    print()
    for slug, city, pt_service, es_service, lang in KEYWORDS:
        link = landing_url(slug)
        if lang == "es":
            service = es_service
            title = service + " en " + city + " - Pide ahora en ServiceApp"
            post = "Necesitas " + service + " en " + city + "? No necesitas buscar prestadores, la app lo hace por ti. Espera minima. Si el prestador acepta, te contacta de inmediato. Descarga gratis: " + link + " Cuenta oficial ServiceApp"
            reels = "Reels 15 sek: Prestador de " + city + ". Texto en pantalla: Necesitas " + service + " en " + city + "? Descarga ServiceApp. CTA: Descargar gratis. Landing: " + link
            disclosure = "Cuenta oficial ServiceApp"
        else:
            service = pt_service
            title = service + " em " + city + " - Peca agora no ServiceApp"
            post = "Precisa de " + service + " em " + city + "? Voce nao precisa procurar prestadores, o app faz isso por voce. Espera minima. Se o prestador aceitar, ele entra em contato imediatamente. Baixe gratis: " + link + " Conta oficial ServiceApp"
            reels = "Reels 15 sek: Prestador de " + city + ". Texto na tela: Precisa de " + service + " em " + city + "? Baixe ServiceApp. CTA: Baixar gratis. Landing: " + link
            disclosure = "Conta oficial ServiceApp"
        print("### " + title)
        print("Landing: " + link)
        print("Post para grupo:")
        print(post)
        print("Login para publicar: https://www.instagram.com/direct/inbox/")
        print("Reels:")
        print(reels)
        print("Login para publicar Reels: https://www.instagram.com/")
        print(disclosure)
        print()
