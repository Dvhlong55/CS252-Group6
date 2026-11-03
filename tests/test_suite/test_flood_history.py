import io
import json
import tempfile
import unittest
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import parse_qs, urlparse

from src.flood_predictor.history import build_rows, collect_history
from src.flood_predictor.open_meteo import DataError, date_chunks, fetch_json, normalize


def response(url, **kwargs):
    """Small deterministic provider fixture, with two distinct grid locations."""
    query = parse_qs(urlparse(url).query)
    first = datetime.fromisoformat(query['start_date'][0])
    last = datetime.fromisoformat(query['end_date'][0]) + timedelta(days=1)
    times = []
    while first < last:
        times.append(first.isoformat(timespec='minutes'))
        first += timedelta(hours=1)
    rain = 'archive-api' in url
    variables = {'precipitation': 'mm', 'rain': 'mm'} if rain else {'sea_level_height_msl': 'm'}
    return dict(latitude=10.8 if rain else 10.7, longitude=106.7, utc_offset_seconds=0,
                hourly_units=variables, hourly={'time': times, **{
                    variable: [1.0 if rain else -0.2] * len(times) for variable in variables}})


class HistoryTests(unittest.TestCase):
    def test_chunk_leap_year_no_overlap(self):
        chunks = list(date_chunks(date(2024, 2, 28), date(2024, 3, 2), 2))
        self.assertEqual(chunks, [(date(2024, 2, 28), date(2024, 2, 29)),
                                  (date(2024, 3, 1), date(2024, 3, 2))])

    def test_normalize_preserves_null_zero_and_negative_sea_level(self):
        payload = {'utc_offset_seconds': 0, 'hourly_units': {'sea_level_height_msl': 'm'},
                   'hourly': {'time': ['2025-01-01T00:00', '2025-01-01T01:00', '2025-01-01T02:00'],
                              'sea_level_height_msl': [None, 0, -0.3]}}
        rows = list(normalize(payload, 'marine').values())
        self.assertEqual([r['sea_level_height_msl_m'] for r in rows], [None, 0, -0.3])
        payload['hourly_units']['sea_level_height_msl'] = 'cm'
        with self.assertRaises(DataError):
            normalize(payload, 'marine')

    def test_rolling_window_gaps_and_local_time(self):
        start = date(2025, 1, 1)
        first = datetime(2025, 1, 1, tzinfo=timezone.utc)
        rain = {first + timedelta(hours=i): {'precipitation_mm': 2, 'rain_mm': 2} for i in range(24)}
        rain.pop(first + timedelta(hours=3))
        rows = build_rows(start, start, rain, {})
        self.assertIsNone(rows[1]['precipitation_3h_mm'])
        self.assertEqual(rows[2]['precipitation_3h_mm'], 6)
        self.assertIsNone(rows[5]['precipitation_3h_mm'])
        self.assertEqual(rows[6]['precipitation_3h_mm'], 6)
        self.assertIsNone(rows[23]['precipitation_24h_mm'])
        self.assertEqual(rows[0]['time_local'], '2025-01-01T07:00:00+07:00')
        self.assertEqual(rows[0]['precipitation_interval_start_utc'], '2024-12-31T23:00:00+00:00')

    def test_chunked_download_and_repeat_preserve_raw(self):
        with tempfile.TemporaryDirectory() as output:
            args = (date(2025, 1, 1), date(2025, 1, 2), 10.81, 106.71, output)
            run, manifest = collect_history(*args, chunk_days=1, fetcher=response)
            again, _ = collect_history(*args, fetcher=response)
            self.assertNotEqual(run, again)
            self.assertEqual(manifest['status'], 'complete')
            self.assertEqual(manifest['row_count'], 48)
            self.assertEqual(len(list((run / 'raw').glob('*.json'))), 4)
            self.assertEqual(manifest['requests'][1]['returned_latitude'], 10.7)
            self.assertTrue((run / 'hourly.csv').exists())
            self.assertEqual(json.loads((run / 'manifest.json').read_text())['status'], 'complete')

    def test_marine_error_keeps_rain_and_records_failure(self):
        def failing(url, **kwargs):
            if 'marine-api' in url:
                raise DataError('No marine coverage')
            return response(url)
        with tempfile.TemporaryDirectory() as output:
            run, manifest = collect_history(date(2025, 1, 1), date(2025, 1, 1),
                                            10.81, 106.71, output, fetcher=failing)
            self.assertEqual(manifest['status'], 'partial')
            self.assertEqual(manifest['available_counts']['precipitation_mm'], 24)
            self.assertEqual(manifest['available_counts']['sea_level_height_msl_m'], 0)
            self.assertEqual(manifest['request_errors'], 1)

    def test_all_null_is_no_data_not_complete(self):
        def empty(url, **kwargs):
            data = response(url)
            for variable in data['hourly_units']:
                data['hourly'][variable] = [None] * len(data['hourly']['time'])
            return data
        with tempfile.TemporaryDirectory() as output:
            _, manifest = collect_history(date(2025, 1, 1), date(2025, 1, 1),
                                          10.81, 106.71, output, fetcher=empty)
            self.assertEqual(manifest['status'], 'no_data')

    def test_retry_429_but_not_400(self):
        calls = []
        def transient(request, **kwargs):
            calls.append(request)
            if len(calls) == 1:
                raise HTTPError(request.full_url, 429, 'Rate limit', {}, io.BytesIO(b'limit'))
            return io.StringIO('{"ok": true}')
        self.assertEqual(fetch_json('https://example.com', opener=transient, sleep=lambda _: None), {'ok': True})
        self.assertEqual(len(calls), 2)
        def bad(request, **kwargs):
            raise HTTPError(request.full_url, 400, 'Bad request', {}, io.BytesIO(b'bad dates'))
        with self.assertRaisesRegex(DataError, 'HTTP 400: bad dates'):
            fetch_json('https://example.com', opener=bad)

    def test_invalid_input_creates_no_output(self):
        with tempfile.TemporaryDirectory() as output:
            with self.assertRaises(ValueError):
                collect_history(date(2025, 1, 1), date(2025, 1, 1), 100, 106, output)
            self.assertEqual(list(Path(output).iterdir()), [])


if __name__ == '__main__':
    unittest.main()
