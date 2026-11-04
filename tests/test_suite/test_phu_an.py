import copy
import json
import tempfile
import unittest
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from src.flood_predictor.history import build_rows, collect_history, load_phu_an_observations
from src.flood_predictor.open_meteo import DataError
from src.flood_predictor.phu_an import (
    export_csv, parse_clock, parse_tables, resolve_day, source_url,
)

FIXTURE = Path(__file__).resolve().parents[1] / 'fixtures' / 'phu_an_20261102.json'


class PhuAnTests(unittest.TestCase):
    def setUp(self):
        self.data = json.loads(FIXTURE.read_text(encoding='utf-8'))

    def parse(self, tables=None):
        return parse_tables(self.data['text'], tables or self.data['tables'],
                            self.data['source_url'], '2026-11-02T03:00:00+00:00', 'fixture')

    def test_real_bulletin_separates_observations_forecasts_and_rain_table(self):
        rows = self.parse()
        observed = [r for r in rows if r['kind'] == 'observed']
        forecasts = [r for r in rows if r['kind'] == 'forecast']
        self.assertEqual(len(observed), 4)
        self.assertEqual(len(forecasts), 20)
        self.assertEqual([r['water_level_m'] for r in observed], [1.28, 1.36, -1.72, .84])
        self.assertEqual(observed[0]['time_utc'], '2026-11-01T00:00:00+00:00')
        self.assertEqual(observed[3]['time_utc'], '2026-10-31T18:00:00+00:00')
        self.assertEqual(observed[0]['issued_at'], '2026-11-02T09:02:00+07:00')
        missing = [r for r in forecasts if r['value_status'] == 'missing']
        self.assertEqual(len(missing), 1)
        self.assertEqual(missing[0]['raw_time'], 'ct')
        self.assertIsNone(missing[0]['time_utc'])

    def test_clock_is_minutes_not_decimal_hours_and_midnight_rollover(self):
        self.assertEqual(parse_clock('7.30'), timedelta(hours=7, minutes=30))
        self.assertEqual(parse_clock('24:00'), timedelta(days=1))
        with self.assertRaises(DataError):
            parse_clock('7.75')
        self.assertEqual(resolve_day('01/01', date(2026, 12, 30)), date(2027, 1, 1))

    def test_missing_station_and_bad_column_fail_instead_of_wrong_data(self):
        tables = copy.deepcopy(self.data['tables'])
        for table in tables:
            for row in table:
                if row[0] == 'Phú An' and row[1] == 'Sài Gòn':
                    row[2] = 'bad value'
        with self.assertRaises(DataError):
            self.parse(tables)
        with self.assertRaises(DataError):
            self.parse([self.data['tables'][1]])

    def test_https_by_default_http_explicit_and_other_hosts_rejected(self):
        self.assertTrue(source_url(self.data['source_url']).startswith('https://'))
        self.assertTrue(source_url(self.data['source_url'], True).startswith('http://'))
        with self.assertRaises(DataError):
            source_url('https://example.com/a.pdf')

    def test_join_keeps_subhour_events_separate_and_rejects_forecasts(self):
        rows = [r for r in self.parse() if r['kind'] == 'observed']
        rows[0]['time_utc'] = '2026-11-01T00:30:00+00:00'
        rows[0]['time_local'] = '2026-11-01T07:30:00+07:00'
        with tempfile.TemporaryDirectory() as output:
            path = Path(output) / 'observed.csv'
            export_csv(path, rows)
            events, index = load_phu_an_observations(path)
            hourly = build_rows(date(2026, 11, 1), date(2026, 11, 1), {}, {}, index)
            self.assertEqual(len(events), 4)
            self.assertIsNone(hourly[0]['phu_an_level_m'])
            self.assertIsNone(hourly[1]['phu_an_level_m'])
            self.assertEqual(hourly[15]['phu_an_level_m'], 1.36)
            rows[0]['kind'] = 'forecast'
            export_csv(path, rows)
            with self.assertRaisesRegex(DataError, 'not forecasts'):
                load_phu_an_observations(path)

    def test_station_integration_skips_marine_and_preserves_event_file(self):
        rows = [r for r in self.parse() if r['kind'] == 'observed']
        requested = []
        def rain(url, **kwargs):
            requested.append(url)
            self.assertNotIn('marine-api', url)
            return {'utc_offset_seconds': 0, 'latitude': 10.75, 'longitude': 106.75,
                    'hourly_units': {'rain': 'mm', 'precipitation': 'mm'},
                    'hourly': {'time': [f'2026-11-01T{h:02}:00' for h in range(24)],
                               'rain': [1.] * 24, 'precipitation': [1.] * 24}}
        with tempfile.TemporaryDirectory() as output:
            path = Path(output) / 'observed.csv'
            export_csv(path, rows)
            run, manifest = collect_history(date(2026, 11, 1), date(2026, 11, 1), 10.81, 106.71,
                                             output, phu_an_csv=path, fetcher=rain)
            self.assertEqual(len(requested), 1)
            self.assertEqual(manifest['available_counts']['phu_an_level_m'], 3)
            self.assertEqual(manifest['phu_an_event_count'], 3)
            self.assertNotIn('marine', manifest['sources'])
            self.assertTrue((run / 'phu_an_events.csv').exists())

    def test_duplicate_revision_conflict_is_not_silently_overwritten(self):
        original = [r for r in self.parse() if r['kind'] == 'observed'][0]
        conflict = dict(original, water_level_m=99)
        with tempfile.TemporaryDirectory() as output:
            path = Path(output) / 'observed.csv'
            export_csv(path, [original, conflict])
            with self.assertRaisesRegex(DataError, 'Conflicting'):
                load_phu_an_observations(path)


if __name__ == '__main__':
    unittest.main()
