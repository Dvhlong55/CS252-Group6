from contextlib import redirect_stderr, redirect_stdout
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch
from urllib.error import HTTPError
from urllib.parse import parse_qs, urlsplit

from src.input_understanding.geocoding import GeocodingError, PhotonGeocoder, prepare_address
from src.flood_predictor.__main__ import main as history_main


def feature(*, number='144', street='Điện Biên Phủ', name='', identifier=1,
            latitude=10.7962, longitude=106.7035, layer='house'):
    return {'type': 'Feature', 'geometry': {'type': 'Point', 'coordinates': [longitude, latitude]},
            'properties': {'osm_type': 'N', 'osm_id': identifier, 'countrycode': 'VN',
                           'type': layer, 'housenumber': number, 'street': street, 'name': name}}


class GeocodingTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.sleep = patch('src.input_understanding.geocoding.time.sleep').start()
        self.addCleanup(patch.stopall)
        self.payload = {'type': 'FeatureCollection', 'features': [feature()]}
        self.opener = Mock(side_effect=lambda *a, **kw: io.StringIO(json.dumps(self.payload)))
        self.client = PhotonGeocoder(cache_dir=self.temp.name, opener=self.opener)

    def test_normalization_keeps_house_and_street_with_vietnamese(self):
        original, query = prepare_address('  144 Điện Biên Phủ, Phường 25, Bình Thạnh, TP.HCM  ')
        self.assertEqual(query, '144 Điện Biên Phủ')
        self.assertIn('Bình Thạnh', original)
        result = self.client.geocode(original)
        self.assertEqual(result['status'], 'MATCHED')
        self.assertEqual(result['latitude'], 10.7962)
        self.assertEqual(result['longitude'], 106.7035)
        params = parse_qs(urlsplit(self.opener.call_args.args[0].full_url).query)
        self.assertEqual(params['q'], [query])
        self.assertEqual(params['countrycode'], ['VN'])
        self.assertIn('bbox', params)
        self.assertIn('CS252', self.opener.call_args.args[0].get_header('User-agent'))

    def test_ambiguous_requires_candidate_selection(self):
        self.payload['features'].append(feature(identifier=2, latitude=10.8))
        result = self.client.geocode('144 Điện Biên Phủ')
        self.assertEqual(result['status'], 'AMBIGUOUS')
        self.assertIsNone(result['latitude'])
        chosen = self.client.geocode('144 Điện Biên Phủ', candidate_id='N2')
        self.assertEqual(chosen['status'], 'SELECTED')
        self.assertEqual(chosen['latitude'], 10.8)
        with self.assertRaises(GeocodingError):
            self.client.geocode('144 Điện Biên Phủ', candidate_id='N999')

    def test_wrong_house_number_or_street_centroid_is_approximate(self):
        self.payload['features'] = [feature(number='', name='Điện Biên Phủ', layer='street')]
        result = self.client.geocode('144 Điện Biên Phủ')
        self.assertEqual(result['status'], 'APPROXIMATE')
        self.assertEqual(result['match_quality'], 'approximate')

    def test_named_place_exact_match_and_no_confidence_claim(self):
        self.payload['features'] = [feature(number='', name='Địa điểm mẫu')]
        result = self.client.geocode('Địa điểm mẫu')
        self.assertEqual(result['status'], 'MATCHED')
        self.assertEqual(result['match_quality'], 'named_place')
        self.assertFalse(result['scope']['boundary_verified'])

    def test_no_results_or_outside_bbox_never_use_default_coordinate(self):
        self.payload['features'] = [feature(latitude=21, longitude=105.8)]
        result = self.client.geocode('144 Điện Biên Phủ')
        self.assertEqual(result['status'], 'NOT_FOUND')
        self.assertIsNone(result['latitude'])
        self.assertEqual(result['candidates'], [])

    def test_repeated_address_uses_disk_cache_across_instances(self):
        first = self.client.geocode('144 Điện Biên Phủ')
        second = PhotonGeocoder(cache_dir=self.temp.name, opener=self.opener).geocode('144 Điện Biên Phủ')
        self.assertFalse(first['cache_hit'])
        self.assertTrue(second['cache_hit'])
        self.assertEqual(self.opener.call_count, 1)
        cache = next(Path(self.temp.name).glob('*.json'))
        data = json.loads(cache.read_text(encoding='utf-8'))
        data['retrieved_at_unix'] = 0
        cache.write_text(json.dumps(data), encoding='utf-8')
        self.client.geocode('144 Điện Biên Phủ')
        self.assertEqual(self.opener.call_count, 2)

    def test_provider_failure_and_malformed_json_not_cached(self):
        self.opener.side_effect = HTTPError('https://example.test', 429, 'rate limit', {}, io.BytesIO())
        with self.assertRaisesRegex(GeocodingError, '429'):
            self.client.geocode('144 Điện Biên Phủ')
        self.assertEqual(list(Path(self.temp.name).iterdir()), [])
        self.opener.side_effect = lambda *a, **kw: io.StringIO('not json')
        with self.assertRaises(GeocodingError):
            self.client.geocode('144 Điện Biên Phủ')

    def test_invalid_input_fails_before_request(self):
        for address in ('', '  ', None, 'x' * 301):
            with self.subTest(address=address), self.assertRaises(GeocodingError):
                self.client.geocode(address)
        self.opener.assert_not_called()

    def test_bad_coordinates_and_duplicate_candidate(self):
        self.payload['features'] *= 2
        self.assertEqual(len(self.client.geocode('144 Điện Biên Phủ')['candidates']), 1)
        self.payload = {'type': 'FeatureCollection', 'features': [feature(latitude=float('nan'))]}
        with self.assertRaises(GeocodingError):
            self.client.geocode('145 Điện Biên Phủ')


class GeocodingIntegrationTests(unittest.TestCase):
    def run_cli(self, argv, result):
        lookup = patch('src.flood_predictor.__main__.geocode_address', return_value=result)
        collector = patch('src.flood_predictor.__main__.collect_history', return_value=(
            Path('data/flood/example'), {'status': 'complete', 'row_count': 24,
                                       'available_counts': {}, 'requests': []}))
        with patch('sys.argv', ['prog', '--start', '2025-01-01', '--end', '2025-01-01', *argv]), lookup as geocode, collector as collect, redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            try:
                code = history_main()
            except SystemExit as exc:
                code = exc.code
        return code, geocode, collect

    def test_resolved_address_is_used_for_weather_and_manifest(self):
        result = {'status': 'MATCHED', 'latitude': 10.7962, 'longitude': 106.7035,
                  'matched_address': '144 Điện Biên Phủ', 'attribution': 'OpenStreetMap'}
        code, _, collect = self.run_cli(['--address', '144 Điện Biên Phủ'], result)
        self.assertEqual(code, 0)
        self.assertEqual(collect.call_args.args[2:4], (10.7962, 106.7035))
        self.assertEqual(collect.call_args.kwargs['location_metadata'], result)

    def test_unresolved_address_and_conflicting_cli_do_not_download(self):
        for status in ('AMBIGUOUS', 'APPROXIMATE', 'NOT_FOUND'):
            code, _, collect = self.run_cli(['--address', 'Địa chỉ mẫu'], {'status': status})
            self.assertEqual(code, 2)
            collect.assert_not_called()
        for args in (['--address', 'Địa chỉ mẫu', '--latitude', '10.8', '--longitude', '106.7'],
                     ['--latitude', '10.8'], ['--location-candidate', 'N1']):
            code, lookup, collect = self.run_cli(args, {})
            self.assertEqual(code, 2)
            lookup.assert_not_called()
            collect.assert_not_called()


if __name__ == '__main__':
    unittest.main()
