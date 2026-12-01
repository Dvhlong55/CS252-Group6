from smartroute.routing.temporal import ForecastOverlay
from smartroute.routing.types import HazardState


def test_equal_road_forecasts_share_the_frozen_series_without_aliasing_inputs():
    wet = HazardState(depth_m=0.14)
    incoming = [(20.0, None), (10.0, wet)]
    a, b = (1, 2, 0), (2, 3, 0)
    overlay = ForecastOverlay({a: incoming, b: incoming})
    assert overlay.events[a] is overlay.events[b]
    assert overlay.times[a] is overlay.times[b]
    incoming.clear()
    assert overlay.get(a, 9.0) is None and overlay.get(b, 10.0) is wet
    assert overlay.get(a, 20.0) is None
