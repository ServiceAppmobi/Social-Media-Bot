import json
import time
import unittest
from unittest.mock import patch

from monitors.mastodon_monitor import MastodonMonitor
from monitors.reddit_monitor import RedditMonitor


class _FakeHTTPResponse:
    def __init__(self, payload, status=200):
        self._body = json.dumps(payload).encode("utf-8")
        self.status = status

    def read(self):
        return self._body

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False


class TestRedditMonitor(unittest.TestCase):
    def test_fetches_recent_posts_via_arctic_shift_without_auth(self):
        captured = {}
        now = time.time()

        def fake_urlopen(req, timeout=None):
            captured["url"] = req.full_url
            return _FakeHTTPResponse(
                {
                    "data": [
                        {
                            "id": "abc123",
                            "subreddit": "saopaulo",
                            "title": "Preciso de encanador urgente",
                            "selftext": "Vazamento na cozinha na Zona Sul",
                            "permalink": "/r/saopaulo/comments/abc123/preciso_de_encanador/",
                            "author": "joao_sp",
                            "created_utc": now - 600,
                        },
                        {
                            "id": "old999",
                            "subreddit": "saopaulo",
                            "title": "Post antigo",
                            "selftext": "De um ano atrás",
                            "permalink": "/r/saopaulo/comments/old999/post_antigo/",
                            "author": "old_user",
                            "created_utc": now - (30 * 86400),
                        },
                    ]
                }
            )

        monitor = RedditMonitor(client_id="", client_secret="", max_age_days=14)
        with patch("urllib.request.urlopen", side_effect=fake_urlopen):
            posts = monitor.fetch_posts_for_subreddit("saopaulo", country="BR", limit=50)

        self.assertIn("arctic-shift.photon-reddit.com/api/posts/search", captured["url"])
        self.assertIn("subreddit=saopaulo", captured["url"])
        self.assertEqual(len(posts), 1)
        self.assertEqual(posts[0]["id"], "reddit_abc123")
        self.assertEqual(posts[0]["country"], "BR")
        self.assertEqual(posts[0]["source_channel"], "r/saopaulo")
        self.assertEqual(posts[0]["url"], "https://reddit.com/r/saopaulo/comments/abc123/preciso_de_encanador/")

    def test_retries_arctic_shift_http_422_timeout(self):
        import io
        import urllib.error

        now = time.time()
        calls = {"count": 0}

        def fake_urlopen(req, timeout=None):
            calls["count"] += 1
            if calls["count"] == 1:
                raise urllib.error.HTTPError(
                    req.full_url,
                    422,
                    "Unprocessable Entity",
                    {},
                    io.BytesIO(b'{"data":null,"error":"Timeout. Maybe slow down a bit"}'),
                )
            return _FakeHTTPResponse(
                {
                    "data": [
                        {
                            "id": "retry1",
                            "subreddit": "brasil",
                            "title": "Indicação de eletricista",
                            "selftext": "Preciso de eletricista hoje",
                            "permalink": "/r/brasil/comments/retry1/eletricista/",
                            "author": "maria",
                            "created_utc": now - 300,
                        }
                    ]
                }
            )

        monitor = RedditMonitor(client_id="", client_secret="", max_age_days=14)
        with patch("urllib.request.urlopen", side_effect=fake_urlopen), patch("time.sleep"):
            posts = monitor.fetch_posts_for_subreddit("brasil", country="BR", limit=50)

        self.assertEqual(calls["count"], 2)
        self.assertEqual(len(posts), 1)
        self.assertEqual(posts[0]["id"], "reddit_retry1")


class TestTrafficBot(unittest.TestCase):
    def test_daily_issue_stays_below_github_limit_and_covers_all_keywords(self):
        import datetime
        import traffic_bot

        batches = traffic_bot.build_batches()
        self.assertGreaterEqual(len(batches), 2)
        covered = sum(len(b) for b in batches)
        self.assertEqual(covered, len(traffic_bot.KEYWORDS))

        base_day = datetime.date(2026, 12, 11)
        for offset in range(len(batches)):
            body = traffic_bot.generate_daily_issue(today=base_day + datetime.timedelta(days=offset))
            self.assertLess(len(body), 65536)
            self.assertIn("https://serviceappmobi.github.io/Social-Groups-Bot/landing/", body)


class TestMastodonMonitor(unittest.TestCase):
    def test_filters_language_and_strips_html(self):
        def fake_urlopen(req, timeout=None):
            return _FakeHTTPResponse(
                [
                    {
                        "id": "m1",
                        "created_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                        "language": "es",
                        "content": "<p>Busco <strong>plomero</strong> en CDMX urgente</p>",
                        "url": "https://mastodon.social/@ana/1",
                        "account": {"acct": "ana@mastodon.social"},
                    },
                    {
                        "id": "m2",
                        "created_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                        "language": "en",
                        "content": "<p>Unrelated English post</p>",
                        "url": "https://mastodon.social/@bob/2",
                        "account": {"acct": "bob@mastodon.social"},
                    },
                ]
            )

        monitor = MastodonMonitor(max_age_days=14)
        with patch("urllib.request.urlopen", side_effect=fake_urlopen):
            posts = monitor.scan_tag("mastodon.social", "chamba", country="MX", limit=10)

        self.assertEqual(len(posts), 1)
        self.assertEqual(posts[0]["id"], "mastodon_m1")
        self.assertEqual(posts[0]["country"], "MX")
        self.assertEqual(posts[0]["content"], "Busco plomero en CDMX urgente")


class TestGlobalCountriesCoverage(unittest.TestCase):
    def test_all_requested_countries_are_configured_and_analyzed(self):
        from analyzer import PostAnalyzer
        from config import COUNTRIES, GOOGLE_PLAY_URL

        expected = {"BR", "MX", "AR", "CO", "CL", "PE", "EC", "VE", "UY", "PY", "BO", "GY", "SR", "US", "CA", "SG", "JP"}
        self.assertTrue(expected.issubset(set(COUNTRIES.keys())))

        analyzer = PostAnalyzer(api_key="")
        samples = [
            ("SG", "Anyone recommend aircon servicing in Tampines?", "Looking for reliable aircon repair."),
            ("JP", "東京でおすすめの水道修理業者を探しています", "キッチンの水漏れで見積もり依頼したいです。"),
            ("US", "Need a reliable plumber in Austin", "Pipe leak under kitchen sink."),
            ("CA", "Cherche un bon plombier à Montréal", "Besoin d'un devis pour plomberie."),
            ("AR", "Alguien recomienda un gasista matriculado en Buenos Aires?", "Necesito presupuesto para reparación."),
            ("CL", "Busco gasfiter urgente en Santiago", "Fuga en el baño."),
        ]
        for code, title, content in samples:
            lead_type, draft = analyzer.analyze_post(title, content, country=code)
            self.assertEqual(lead_type, "SERVICE_SEEKER", f"Failed for {code}")
            self.assertIn(GOOGLE_PLAY_URL, draft)

    def test_sao_paulo_only_filter_default(self):
        from config import CITY_FILTER, get_active_country_codes, matches_city_filter

        self.assertEqual(CITY_FILTER, "São Paulo")
        self.assertEqual(get_active_country_codes(), ["BR"])
        self.assertTrue(matches_city_filter("Preciso de encanador na Vila Mariana", "", "r/saopaulo"))
        self.assertTrue(matches_city_filter("Eletricista em São Paulo", "Zona Sul"))
        self.assertFalse(matches_city_filter("Preciso de encanador em Curitiba", "Batel", "r/curitiba"))


if __name__ == "__main__":
    unittest.main()
