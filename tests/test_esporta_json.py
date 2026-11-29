import json
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

import esporta_json

ROOT = Path(__file__).resolve().parent.parent


def row(n, status='PREZZO DISPONIBILE', language='Italiano', buylist='1.5', credit='3', card='C1'):
    return {'entry_key': f'E{n:05d}', 'card_key': card, 'name': 'Abra', 'name_en': None, 'expansion': 'Base',
            'serial_number': '1', 'image': '', 'language': language, 'condition': 'NM/M', 'foil': None,
            'first_edition': None, 'buylist': buylist, 'credit': credit, 'status': status}


class EsportaJsonTests(unittest.TestCase):
    def test_variants_are_grouped_by_card_and_status(self):
        rows = [row(1), row(2, language='English'), row(3, card='C2', status='VALUTAZIONE SU RICHIESTA', buylist=None, credit=None)]
        groups = esporta_json.build_groups(rows)
        self.assertEqual(sorted(groups), ['escluse', 'prezzi', 'richiesta', 'senza-prezzo'])
        self.assertEqual(len(groups['prezzi']['carte']), 1)
        self.assertEqual(len(groups['prezzi']['carte'][0]['v']), 2)
        self.assertEqual(groups['richiesta']['carte'][0]['v'][0][4:6], [None, None])
        self.assertEqual(groups['escluse']['carte'], [])

    def test_numbers_and_empty_fields(self):
        variant = esporta_json.build_groups([row(1, buylist='1,50', credit='3.00')])['prezzi']['carte'][0]['v'][0]
        self.assertEqual(variant, ['Italiano', 'NM/M', '', '', 1.5, 3, 'PREZZO DISPONIBILE'])

    def test_unknown_status_stops_everything(self):
        with self.assertRaises(ValueError):
            esporta_json.build_groups([row(1, status='STRANO')])

    def test_site_files_and_meta(self):
        rows = [row(1), row(2, language='English')]
        groups = esporta_json.build_groups(rows)
        with tempfile.TemporaryDirectory() as tmp:
            now = datetime(2026, 11, 26, 12, 0, tzinfo=timezone.utc)
            meta = esporta_json.write_site(groups, rows, {'dal': '2026-11-01T00:00:00Z', 'fino_al': '2026-11-26T11:00:00Z'},
                                           ROOT / 'docs', tmp, now=now)
            for name in ('meta', 'prezzi', 'richiesta', 'escluse', 'senza-prezzo'):
                self.assertTrue(Path(tmp, 'data', name + '.json').is_file(), name)
            self.assertTrue(Path(tmp, 'index.html').is_file())
            saved = json.loads(Path(tmp, 'data', 'meta.json').read_text(encoding='utf-8'))
            self.assertEqual(saved, meta)
            self.assertEqual(saved['generato_il'], '2026-11-26T12:00:00Z')
            self.assertEqual(saved['conteggi']['righe'], 2)
            self.assertEqual(saved['valori_filtri']['prezzi']['language'], [['English', 1], ['Italiano', 1]])
            self.assertEqual(saved['dati_controllati_dal'], '2026-11-01T00:00:00Z')

    def test_status_file_is_written_only_when_available(self):
        rows = [row(1)]
        groups = esporta_json.build_groups(rows)
        with tempfile.TemporaryDirectory() as tmp:
            esporta_json.write_site(groups, rows, None, ROOT / 'docs', tmp)
            self.assertFalse(Path(tmp, 'data', 'stato.json').exists())
            esporta_json.write_site(groups, rows, None, ROOT / 'docs', tmp, status={'stato': 'OK'})
            self.assertEqual(json.loads(Path(tmp, 'data', 'stato.json').read_text()), {'stato': 'OK'})

    def test_only_a_publishable_key_can_reach_the_site(self):
        self.assertEqual(esporta_json.public_config('https://abc.supabase.co/', 'sb_publishable_x'),
                         {'url': 'https://abc.supabase.co', 'key': 'sb_publishable_x'})
        self.assertIsNone(esporta_json.public_config('https://abc.supabase.co', 'sb_secret_x'))
        self.assertIsNone(esporta_json.public_config('https://abc.supabase.co', ''))
        self.assertIsNone(esporta_json.public_config('http://evil.example', 'sb_publishable_x'))
        rows = [row(1)]
        groups = esporta_json.build_groups(rows)
        with tempfile.TemporaryDirectory() as tmp:
            esporta_json.write_site(groups, rows, None, ROOT / 'docs', tmp, public={'url': 'https://abc.supabase.co', 'key': 'sb_secret_x'})
            self.assertFalse(Path(tmp, 'data', 'config.json').exists())

    def test_status_comes_from_the_light_function_first(self):
        from unittest.mock import Mock
        client = Mock(url='https://x.supabase.co', headers={})
        client.session.post.return_value = Mock(ok=True, json=lambda: {'stato': 'OK', 'ultimo_segnale': 't'})
        self.assertEqual(esporta_json.fetch_status(client)['stato'], 'OK')
        self.assertIn('cgc_stato_pubblico', client.session.post.call_args.args[0])

    def test_identical_rows_listed_twice_by_the_source_are_shown_once(self):
        rows = [row(1), row(2), row(3, buylist='2.5')]   # le prime due sono identiche in tutto, la terza ha un prezzo diverso
        variants = esporta_json.build_groups(rows)['prezzi']['carte'][0]['v']
        self.assertEqual(len(variants), 2)

    def test_rarity_is_attached_to_cards_and_counted(self):
        rows = [row(1), row(2, language='English', card='C2')]
        groups = esporta_json.build_groups(rows, {'C1': 'Rare Holo'})
        by_key = {c['k']: c for c in groups['prezzi']['carte']}
        self.assertEqual(by_key['C1']['ra'], 'Rare Holo')
        self.assertNotIn('ra', by_key['C2'])
        self.assertEqual(esporta_json.filter_values(groups['prezzi'])['rarity'], [['', 1], ['Rare Holo', 1]])

    def test_hot_cards_are_flagged(self):
        for value, expected in (('true', True), ('1', True), ('3', True), ('false', False), ('0', False), ('', False), (None, False)):
            self.assertEqual(esporta_json.is_hot(value), expected, value)
        groups = esporta_json.build_groups([row(1), row(2, card='C2')], None, {'C2'})
        by_key = {c['k']: c for c in groups['prezzi']['carte']}
        self.assertEqual(by_key['C2']['h'], 1)
        self.assertNotIn('h', by_key['C1'])

    def test_expansion_list_includes_empty_searches(self):
        rows = [row(1), row(2, card='C2')]
        groups = esporta_json.build_groups(rows)
        with tempfile.TemporaryDirectory() as tmp:
            meta = esporta_json.write_site(groups, rows, None, ROOT / 'docs', tmp, searches=['Base', 'Vuota', ''])
        self.assertEqual(meta['espansioni'], [{'n': 'Base', 'c': {'prezzi': 2}}, {'n': 'Vuota', 'c': {}}])


if __name__ == '__main__':
    unittest.main()
