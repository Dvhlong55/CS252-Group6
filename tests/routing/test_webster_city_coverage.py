"""Unknown named city junctions have no pilot Webster timing."""

from smartroute.signals.webster import format_eta_breakdown


def test_unknown_named_webster_junction_is_an_unmeasured_delay():
    result = format_eta_breakdown(180, ["hang_xanh", "Nguyễn Huệ – Lê Lợi (Quận 1)"])
    assert result["total_signal_delay_s"] is None and result["total_eta_s"] is None
    assert result["intersections"] == [("hang_xanh", 45.0)]
    assert "Chưa có dữ liệu Webster" in result["breakdown_text"]
