import pytest
from types import SimpleNamespace
import feedparser

from src.smartroute.hazard_parser.rss_ingestor import (
    RSS_FEEDS,
    HISTORICAL_FALLBACK_ARTICLES,
    matches_hazard_keywords,
    parse_unstructured_hazard,
    fetch_and_parse_news,
)


def test_rss_feeds_contains_required_newspapers():
    feed_names = {feed["name"] for feed in RSS_FEEDS}
    expected = {"VnExpress", "Tuổi Trẻ", "Thanh Niên", "Người Lao Động"}
    assert expected.issubset(feed_names)


def test_historical_fallback_articles_validity():
    assert len(HISTORICAL_FALLBACK_ARTICLES) == 3
    for article in HISTORICAL_FALLBACK_ARTICLES:
        assert "title" in article
        assert "summary" in article
        assert matches_hazard_keywords(article["title"] + " " + article["summary"]) is True


def test_matches_hazard_keywords():
    flood_hcmc = "Triều cường dâng cao gây ngập nặng tuyến đường Nguyễn Hữu Cảnh quận Bình Thạnh"
    assert matches_hazard_keywords(flood_hcmc) is True

    non_hazard = "Giá vàng hôm nay tại TP.HCM tiếp tục tăng mạnh vào đầu tuần"
    assert matches_hazard_keywords(non_hazard) is False

    flood_other_city = "Mưa lớn gây ngập lụt nghiêm trọng tại trung tâm thành phố Hà Nội"
    assert matches_hazard_keywords(flood_other_city) is False


def test_fetch_and_parse_news_force_fallback():
    result = fetch_and_parse_news(force_fallback=True)
    assert result["status"] == "OK"
    assert result["mode"] == "historical_fallback"
    assert len(result["hazards"]) == 3
    for hazard in result["hazards"]:
        assert hazard["trust_weight"] >= 0.8
        assert hazard["is_fallback"] is True
        assert hazard["parsed"]["depth_cm"] > 0
        assert hazard["parsed"]["street"] != ""


def test_fetch_and_parse_news_mocked_live_rss(monkeypatch):
    mock_entries = [
        {
            "title": "Ngập nước nặng trên đường Ung Văn Khiêm ngập sâu 35cm",
            "summary": "Nước triều cường dâng cao gây ngập đoạn qua Bình Thạnh",
            "link": "https://example.com/flood-1",
        },
        {
            "title": "Đội tuyển Việt Nam giành chiến thắng kịch tính",
            "summary": "Trận đấu giao hữu diễn ra tối qua kết thúc với tỷ số 2-1",
            "link": "https://example.com/sports-1",
        },
    ]
    
    mock_feed = SimpleNamespace(bozo=False, entries=mock_entries)
    monkeypatch.setattr("src.smartroute.hazard_parser.rss_ingestor._fetch_feed_document", lambda url, timeout_s=5.0: mock_feed)

    result = fetch_and_parse_news(
        feeds=[{"name": "VnExpress", "url": "https://mock.vnexpress.net/rss"}],
        use_fallback_if_empty=False,
    )
    assert result["mode"] == "live_rss"
    assert len(result["hazards"]) == 1
    assert result["hazards"][0]["parsed"]["hazard_type"] == "FLOOD"


def test_fetch_and_parse_news_network_error_isolation(monkeypatch):
    def mock_parse_raise(url):
        raise TimeoutError("network timeout")

    monkeypatch.setattr("src.smartroute.hazard_parser.rss_ingestor._fetch_feed_document", lambda url, timeout_s=5.0: mock_parse_raise(url))

    result = fetch_and_parse_news(use_fallback_if_empty=True)
    assert result["status"] == "OK"
    assert len(result["errors"]) > 0
    assert len(result["hazards"]) == 3


def test_fetch_and_parse_news_empty_feeds_no_fallback(monkeypatch):
    mock_feed = SimpleNamespace(bozo=False, entries=[])
    monkeypatch.setattr("src.smartroute.hazard_parser.rss_ingestor._fetch_feed_document", lambda url, timeout_s=5.0: mock_feed)

    result = fetch_and_parse_news(
        feeds=[{"name": "VnExpress", "url": "https://mock.vnexpress.net/rss"}],
        use_fallback_if_empty=False,
    )
    assert result["hazards"] == []


def test_fetch_and_parse_news_max_items_fallback():
    result = fetch_and_parse_news(force_fallback=True, max_items=2)
    assert len(result["hazards"]) == 2


def test_parse_unstructured_hazard_dinh_bo_linh():
    text = "Ngập nặng 50cm trên đường Đinh Bộ Lĩnh, quận Bình Thạnh"
    parsed = parse_unstructured_hazard(text)
    assert parsed["hazard_type"] == "FLOOD"
    assert parsed["depth_cm"] == 50
    assert "Đinh Bộ Lĩnh" in parsed["street"]


def test_parse_unstructured_hazard_xo_viet_nghe_tinh():
    text = "Triều cường ngập sâu 35cm tuyến đường Xô Viết Nghệ Tĩnh"
    parsed = parse_unstructured_hazard(text)
    assert parsed["hazard_type"] == "FLOOD"
    assert parsed["depth_cm"] == 35


def test_reexport_compatibility():
    from input_understanding.hazard_parser import (
        fetch_and_parse_news as reexported_fetch,
        parse_unstructured_hazard as reexported_parse,
    )
    assert reexported_fetch.__name__ == fetch_and_parse_news.__name__
    assert reexported_parse.__name__ == parse_unstructured_hazard.__name__


def test_city_wide_hcmc_rss_and_district_filter(monkeypatch):
    mock_entries = [
        {
            "title": "Triều cường gây ngập sâu 40cm trên đường Huỳnh Tấn Phát, Quận 7",
            "summary": "Nước dâng cao tại Phú Thuận Quận 7 TP.HCM",
            "link": "https://example.com/q7-flood",
        },
        {
            "title": "Ngập sâu 35cm trên đường Ung Văn Khiêm, Bình Thạnh",
            "summary": "Mưa lớn tại quận Bình Thạnh TP.HCM",
            "link": "https://example.com/bt-flood",
        },
    ]
    mock_feed = SimpleNamespace(bozo=False, entries=mock_entries)
    monkeypatch.setattr(
        "src.smartroute.hazard_parser.rss_ingestor._fetch_feed_document",
        lambda url, timeout_s=5.0: mock_feed,
    )

    # City-wide mode captures both District 7 and Binh Thanh
    city_res = fetch_and_parse_news(
        feeds=[{"name": "VnExpress", "url": "https://mock.vnexpress.net/rss"}],
        use_fallback_if_empty=False,
    )
    assert len(city_res["hazards"]) == 2
    streets = {h["parsed"]["street"] for h in city_res["hazards"]}
    assert "Huỳnh Tấn Phát" in streets
    assert "Ung Văn Khiêm" in streets

    # District-scoped mode filters strictly to Binh Thanh
    bt_res = fetch_and_parse_news(
        feeds=[{"name": "VnExpress", "url": "https://mock.vnexpress.net/rss"}],
        use_fallback_if_empty=False,
        district_filter="Bình Thạnh",
    )
    assert len(bt_res["hazards"]) == 1
    assert bt_res["hazards"][0]["parsed"]["street"] == "Ung Văn Khiêm"


def test_dynamic_corridor_registration_for_new_districts():
    from smartroute.hazard_parser.street_resolver import BinhThanhStreetResolver

    resolver = BinhThanhStreetResolver()
    resolver.register_corridors({
        "Nguyễn Văn Linh": {
            "aliases": ["nguyen van linh", "nvl"],
            "lat": 10.7295,
            "lon": 106.7090,
            "ward": "Tân Phong",
            "district": "Quận 7",
            "elevation_z_m": 1.20,
            "edges": [(21001, 21002, 0)],
        }
    })
    loc = resolver.resolve("Ngập nặng trên đại lộ Nguyễn Văn Linh")
    assert loc is not None
    assert loc.canonical_name == "Nguyễn Văn Linh"
    assert loc.district == "Quận 7"


def test_rss_rejects_dry_negation_and_other_province_html():
    # Real VnExpress false positive: says "khô ráo" (dry, NOT flooded)
    dry_article = (
        'Loạt điểm ngập ở TP HCM khô ráo ngày vận hành 8 cống ngăn triều '
        '<a href="https://vnexpress.net/test"><img src="https://img/test.png"/></a>'
    )
    assert matches_hazard_keywords(dry_article) is False

    # Real Thanh Niên false positive: Quảng Ngãi (not HCMC) with raw HTML entities
    other_prov = (
        'Mưa lớn ở Quảng Ng&atilde;i diễn biến phức tạp, tỉnh chỉ đạo khẩn ứng ph&oacute; '
        '<a href="https://thanhnien.vn/quang-ngai-ngap.htm"><img src="https://img/a.jpg"/></a>'
    )
    assert matches_hazard_keywords(other_prov) is False
