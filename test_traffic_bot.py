import datetime
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import traffic_bot as tb


def test_base_is_full_br_mx():
    entries = tb.base_entries()
    assert len(entries) == 175  # 100 BR + 75 MX (was 103 with 3 MX entries)
    assert any(e["slug"] == "mx-carpintero-veracruz" for e in entries)


def test_products_gated_until_live():
    assert not any(e["product"] != "marketplace" for e in tb.load_entries(product_live=False))
    live = tb.load_entries(product_live=True)
    products = [e for e in live if e["product"] != "marketplace"]
    assert len(products) == 24
    assert {e["country"] for e in products} == {
        "ar", "bo", "br", "cl", "co", "ec", "gy", "py", "pe", "sr", "uy", "ve"}


def test_utm_per_product_country_format():
    entry = next(e for e in tb.product_entries() if e["slug"] == "recepcionista-ia-co")
    post, reels = tb.landing_url(entry, "post"), tb.landing_url(entry, "reels")
    assert "utm_campaign=serviceapp_ai-receptionist_co_landing" in post
    assert "utm_content=ai-receptionist_bogota_post" in post
    assert "utm_content=ai-receptionist_bogota_reels" in reels
    rendered = tb.render_entry(entry)
    assert "AI Receptionist" in rendered and "utm_source=traffic_bot" in rendered


def test_manifest_entries(tmp_path=None):
    import tempfile, os
    with tempfile.TemporaryDirectory() as d:
        path = os.path.join(d, "landing-manifest.json")
        Path(path).write_text(json.dumps({"pages": [
            {"slug": "us-plumber-new-york", "country": "US", "service": "plumber",
             "city": "new-york", "lang": "en"},
            {"slug": "presupuesto-pe", "country": "PE", "product": "presupuesto",
             "city": "lima", "lang": "es"},
        ]}), encoding="utf-8")
        entries = tb.load_entries(manifest_path=path, product_live=False)
    assert [e["slug"] for e in entries] == ["us-plumber-new-york", "presupuesto-pe"]
    assert entries[1]["product"] == "presupuesto"


def test_weighted_order_and_daily_issue():
    entries = tb.load_entries(product_live=True)
    weights = {"weights": {"product": {"presupuesto": 2.0}, "country": {"cl": 2.0}}}
    ordered = tb.order_entries(entries, weights)
    assert ordered[0]["product"] == "presupuesto" and ordered[0]["country"] == "cl"
    issue = tb.generate_daily_issue(today=datetime.date(2026, 12, 24),
                                    entries=entries, weights=weights)
    assert "utm_campaign=serviceapp_" in issue and len(issue) < 65536
