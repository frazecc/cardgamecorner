import json
from datetime import datetime, timedelta, timezone
import csv
import functools
import http.server
import shutil
import subprocess
import tempfile
import threading
import unittest
from pathlib import Path

import openpyxl

import esporta_json

ROOT = Path(__file__).resolve().parent.parent


def row(n, name, language='Italiano', status='PREZZO DISPONIBILE', buylist='1.5', credit='3', foil='', first=''):
    return {'entry_key': f'E{n:05d}', 'card_key': f'C{n}', 'name': name, 'name_en': None, 'expansion': 'Base',
            'serial_number': str(n), 'image': '', 'language': language, 'condition': 'NM/M', 'foil': foil,
            'first_edition': first, 'buylist': buylist, 'credit': credit, 'status': status}


class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def browser_available():
    try:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            p.chromium.launch().close()
        return True
    except Exception:
        return False


@unittest.skipUnless(shutil.which('node'), 'Node.js non disponibile')
class FilterLogicTests(unittest.TestCase):
    def test_filters_sorting_and_options(self):
        result = subprocess.run(['node', str(ROOT / 'tests/js/test_filtri.js')], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)


@unittest.skipUnless(browser_available(), 'Chromium non disponibile')
class PageTests(unittest.TestCase):
    """Apre davvero docs/index.html in un browser con dati finti generati come in produzione."""

    @classmethod
    def setUpClass(cls):
        from playwright.sync_api import sync_playwright
        cls.tmp = tempfile.TemporaryDirectory()
        rows = [row(n, f'Carta {n:03d}', language='English' if n % 2 else 'Italiano', credit=str(n / 10 + 0.1),
                    buylist=str(n / 20 + 0.1)) for n in range(1, 121)]
        rows[0]['name'] = 'Pok\u00e9mon Speciale'
        rows[1]['foil'] = 'Reverse Holo'
        rows += [row(500, 'Zubat Richiesta', status='VALUTAZIONE SU RICHIESTA', buylist=None, credit=None),
                 row(501, 'Abra Senza Prezzo', status='SENZA PREZZO BUYLIST', buylist='0', credit='0')]
        groups = esporta_json.build_groups(rows)
        esporta_json.write_site(groups, rows, None, ROOT / 'docs', Path(cls.tmp.name, 'sito'), searches=['Base', 'Espansione Vuota'])
        handler = functools.partial(QuietHandler, directory=str(Path(cls.tmp.name, 'sito')))
        cls.server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), handler)
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.url = f'http://127.0.0.1:{cls.server.server_port}/index.html'
        cls.playwright = sync_playwright().start()
        cls.browser = cls.playwright.chromium.launch()

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.playwright.stop()
        cls.server.shutdown()
        cls.server.server_close()
        cls.tmp.cleanup()

    def open_page(self, routes=None, view='list'):
        context = self.browser.new_context(accept_downloads=True, locale='it-IT')
        page = context.new_page()
        self.addCleanup(context.close)
        for pattern, body in (routes or {}).items():
            page.route(pattern, lambda route, request, body=body: route.fulfill(status=200, content_type='application/json', body=body))
        if view:
            page.add_init_script("localStorage.setItem('cgc_view', '%s')" % view)
        self.errors = []
        page.on('pageerror', lambda e: self.errors.append(str(e)))
        page.goto(self.url)
        page.wait_for_function("document.getElementById('info').textContent.startsWith('Risultati')")
        return page

    def wait_info(self, page, text):
        page.wait_for_function('t => document.getElementById("info").textContent === t', arg=text, timeout=10000)

    def test_default_view_matches_the_original_site(self):
        page = self.open_page()
        self.assertEqual(page.inner_text('#info'), 'Risultati 1\u201350 di 120')
        self.assertEqual(page.inner_text('#pageInfo'), 'Pagina 1 di 3')
        self.assertEqual(page.input_value('#minCash'), '0.01')
        self.assertTrue(page.is_checked('input[name=status][value="PREZZO DISPONIBILE"]'))
        self.assertEqual(page.locator('#rows tr').count(), 50)
        self.assertIn('Dati aggiornati il', page.inner_text('#metaLine'))
        self.assertEqual(self.errors, [])
        # Buono decrescente: la prima riga ha il credito piu alto (12,10)
        self.assertEqual(page.locator('#rows tr').first.locator('td').nth(9).inner_text(), '12,10')

    def test_filter_checkboxes_come_from_the_data(self):
        page = self.open_page()
        languages = page.eval_on_selector_all('input[name=language]', 'els => els.map(e => e.value)')
        self.assertEqual(languages, ['Italiano', 'English'])
        self.assertEqual(page.eval_on_selector_all('input[name=foil]', 'els => els.map(e => e.value)'), ['Reverse Holo'])

    def test_live_filters_and_accent_insensitive_search(self):
        page = self.open_page()
        page.fill('#name', 'pokemon')
        self.wait_info(page, 'Risultati 1\u20131 di 1')
        page.fill('#name', '')
        page.check('input[name=language][value=English]')
        self.wait_info(page, 'Risultati 1\u201350 di 60')

    def test_other_statuses_are_loaded_only_when_requested(self):
        page = self.open_page()
        requested = []
        page.on('request', lambda r: requested.append(r.url.rsplit('/', 1)[-1]))
        page.fill('#minCash', ''); page.fill('#minBuono', '')
        page.check('input[name=status][value="VALUTAZIONE SU RICHIESTA"]')
        self.wait_info(page, 'Risultati 1\u201350 di 121')
        self.assertIn('richiesta.json', requested)
        self.assertNotIn('senza-prezzo.json', requested)

    def test_advanced_filters_are_hidden_and_counted(self):
        page = self.open_page()
        self.assertFalse(page.is_visible('#maxCash'))
        self.assertFalse(page.is_visible('#advCount'))
        page.click('#advBtn')
        self.assertTrue(page.is_visible('#maxCash'))
        page.fill('#maxCash', '2')
        page.check('input[name=foil][value=\"Reverse Holo\"]')
        page.wait_for_function("document.getElementById('advCount').textContent === '2'")
        page.click('#advBtn')   # chiusa: i filtri restano attivi e il contatore resta visibile
        self.assertTrue(page.is_visible('#advCount'))
        self.wait_info(page, 'Risultati 1\u20131 di 1')   # unica carta Reverse Holo con Cash fino a 2 €

    def test_expansion_dropdown_selects_many_and_counts_empty_ones(self):
        page = self.open_page()
        self.assertEqual(page.get_attribute('#expSearch', 'placeholder'), 'Tutte (2)')
        page.click('#expSearch')
        self.assertEqual(page.locator('#expList .exp-item').count(), 2)
        self.assertEqual(page.locator('#expList .exp-item.vuota').count(), 1)   # l'espansione senza carte si vede
        page.click('#expNone')
        self.wait_info(page, 'Nessun risultato')
        page.fill('#expSearch', 'vuota')
        self.assertEqual(page.locator('#expList .exp-item').count(), 1)
        page.click('#expAll')                      # agisce solo sulle voci mostrate
        self.wait_info(page, 'Nessun risultato')   # le carte stanno in 'Base', ancora deselezionata
        page.fill('#expSearch', '')
        page.click('#expAll')
        self.wait_info(page, 'Risultati 1\u201350 di 120')

    def test_columns_can_be_hidden(self):
        page = self.open_page()
        self.assertTrue(page.is_visible('#dataTable th:nth-child(9)'))
        page.click('.col-picker summary')
        page.uncheck('#colList input[data-c="8"]')
        self.assertFalse(page.is_visible('#dataTable th:nth-child(9)'))
        self.assertTrue(page.is_visible('#dataTable th:nth-child(10)'))

    def test_reset_button_counts_changes_and_restores_defaults(self):
        page = self.open_page()
        original = page.input_value('#minCash')
        self.assertTrue(page.is_disabled('#resetBtn'))
        page.fill('#minCash', '5')
        page.wait_for_function("document.getElementById('resetBtn').textContent === 'Azzera filtri (1)'")
        page.click('#resetBtn')
        self.assertEqual(page.input_value('#minCash'), original)
        self.assertTrue(page.is_disabled('#resetBtn'))

    def test_status_light_is_grey_without_status_file(self):
        page = self.open_page()
        self.assertIn('non disponibile', page.inner_text('#semaforo'))

    def test_sell_list_collects_quantities_and_can_be_cleared(self):
        page = self.open_page()
        self.assertFalse(page.is_visible('#listaBar'))
        button = page.locator('#rows button.mini').first
        button.click()
        button.click()
        self.assertEqual(page.inner_text('#listaN'), '2')
        page.click('#listaApri')
        self.assertTrue(page.is_visible('#listaBody .lista-q'))
        self.assertEqual(page.input_value('#listaBody .lista-q'), '2')
        page.fill('#listaBody .lista-q', '3')
        page.press('#listaBody .lista-q', 'Tab')
        page.wait_for_function("document.getElementById('listaN').textContent === '3'")
        page.click('#listaSvuota')
        self.assertFalse(page.is_visible('#listaBar'))

    def test_filters_are_kept_in_the_page_address_and_restored(self):
        page = self.open_page()
        page.fill('#minCash', '7')
        page.wait_for_function("location.hash.indexOf('#f=') === 0")
        page.reload()
        page.wait_for_function("document.getElementById('minCash').value === '7'")
        page.wait_for_function("document.getElementById('resetBtn').textContent === 'Azzera filtri (1)'")
        page.click('#resetBtn')
        self.assertEqual(page.evaluate('location.hash'), '')

    def test_expansion_choice_is_restored_from_the_address(self):
        page = self.open_page()
        page.click('#expSearch')
        page.click('#expNone')
        page.check('#expList input[data-n="Base"]')
        page.wait_for_function("decodeURIComponent(location.hash).indexOf('\"exp\":[\"Base\"]') > 0")
        page.reload()
        page.wait_for_function("document.getElementById('expSearch').placeholder === 'Base'")

    def test_image_click_opens_a_larger_view(self):
        page = self.open_page()
        page.evaluate("""() => document.getElementById('rows').insertAdjacentHTML('beforeend',
            '<tr><td><img class="thumb" width="20" height="20" src="data:image/gif;base64,R0lGODlhAQABAAAAACw="></td></tr>')""")
        page.click('#rows img.thumb')
        self.assertTrue(page.is_visible('#zoom'))
        page.keyboard.press('Escape')
        self.assertFalse(page.is_visible('#zoom'))

    def live_status(self, stato, seconds_ago):
        now = datetime.now(timezone.utc)
        return json.dumps({'stato': stato, 'adesso': now.isoformat(), 'ultimo_segnale': (now - timedelta(seconds=seconds_ago)).isoformat()})

    def test_live_status_light_colours(self):
        config = json.dumps({'url': 'https://abc.supabase.co', 'key': 'sb_publishable_test'})
        for stato, seconds, colour in (('OK', 20, 'verde'), ('OK', 1200, 'giallo'), ('OK', 4000, 'rosso'),
                                       ('ATTENZIONE: SCANNER FERMO', 20, 'rosso')):
            page = self.open_page({'**/data/config.json': config,
                                   '**/rest/v1/rpc/cgc_stato_pubblico': self.live_status(stato, seconds)})
            page.wait_for_function("document.getElementById('semaforo').className.indexOf('%s') > 0" % colour)
            if colour == 'verde':
                self.assertIn('ultimo segnale', page.inner_text('#semaforo'))

    def test_grid_is_the_default_view_and_the_toggle_is_always_visible(self):
        page = self.open_page(view=None)
        self.assertTrue(page.is_visible('#grid'))
        self.assertFalse(page.is_visible('#dataTable'))
        self.assertTrue(page.is_visible('#viewGrid') and page.is_visible('#viewList'))
        self.assertEqual(page.locator('#grid .tile').count(), page.locator('#rows tr').count())
        self.assertIn('\u20ac', page.inner_text('#grid .tile-cash'))
        self.assertIn('\u20ac', page.inner_text('#grid .tile-buono'))
        page.click('#viewList')
        self.assertTrue(page.is_visible('#dataTable'))
        self.assertFalse(page.is_visible('#grid'))
        page.reload()
        page.wait_for_selector('#dataTable')
        self.assertTrue(page.is_visible('#dataTable'))   # la scelta resta salvata

    def test_grid_shows_no_leftover_cards_when_nothing_matches(self):
        page = self.open_page(view='grid')
        self.assertGreater(page.locator('#grid .tile').count(), 0)
        page.fill('#name', 'zzzz-nessuna-carta')
        page.wait_for_function("document.querySelectorAll('#grid .tile').length === 0")
        self.assertIn('Nessun risultato', page.inner_text('#grid'))

    def test_grid_columns_can_be_set_in_the_settings(self):
        page = self.open_page(view='grid')
        page.click('#btnSettings')
        page.select_option('#optCols', '3')
        self.assertEqual(page.evaluate("getComputedStyle(document.getElementById('grid')).gridTemplateColumns.split(' ').length"), 3)
        page.select_option('#optCols', 'auto')
        self.assertGreaterEqual(page.evaluate("getComputedStyle(document.getElementById('grid')).gridTemplateColumns.split(' ').length"), 2)

    def test_grid_tile_can_be_added_to_the_sell_list(self):
        page = self.open_page(view='grid')
        page.locator('#grid .tile .mini').first.click()
        self.assertEqual(page.inner_text('#listaN'), '1')

    def test_table_rows_alternate_colour(self):
        page = self.open_page()
        colours = page.evaluate("[0, 1].map(i => getComputedStyle(document.querySelectorAll('#rows tr')[i]).backgroundColor)")
        self.assertNotEqual(colours[0], colours[1])

    def test_pagination_and_page_size(self):
        page = self.open_page()
        page.click('#next')
        self.assertEqual(page.inner_text('#pageInfo'), 'Pagina 2 di 3')
        self.assertEqual(page.inner_text('#info'), 'Risultati 51\u2013100 di 120')
        page.click('#btnSettings')
        page.select_option('#optPageSize', '100')
        self.assertEqual(page.inner_text('#pageInfo'), 'Pagina 1 di 2')

    def test_export_contains_every_page_of_the_current_search(self):
        page = self.open_page()
        page.check('input[name=language][value=English]')
        self.wait_info(page, 'Risultati 1\u201350 di 60')
        with page.expect_download() as download:
            page.click('#btnCsv')
        out = Path(self.tmp.name, 'ricerca.csv')
        download.value.save_as(out)
        with out.open(encoding='utf-8-sig', newline='') as stream:
            rows = list(csv.reader(stream, delimiter=';'))
        self.assertEqual(len(rows) - 1, 60)               # tutte le pagine, non solo le 50 visibili
        self.assertEqual({r[4] for r in rows[1:]}, {'English'})
        with page.expect_download() as download:
            page.click('#btnXlsx')
        download.value.save_as(Path(self.tmp.name, 'ricerca.xlsx'))
        book = openpyxl.load_workbook(Path(self.tmp.name, 'ricerca.xlsx'))
        self.assertEqual(book['Buylist'].max_row - 1, 60)
        info = [c.value for c in book['Informazioni']['A'] if c.value]
        self.assertIn('Lingua', info)

    def test_dark_theme_and_page_size_are_remembered(self):
        page = self.open_page()
        page.click('#btnSettings')
        page.check('#optDark')
        page.select_option('#optPageSize', '25')
        page.reload()
        page.wait_for_function("document.getElementById('info').textContent.startsWith('Risultati')")
        self.assertTrue(page.evaluate("document.body.classList.contains('dark')"))
        self.assertEqual(page.input_value('#optPageSize'), '25')

    def test_missing_data_shows_a_clear_error(self):
        context = self.browser.new_context()
        self.addCleanup(context.close)
        page = context.new_page()
        page.route('**/data/meta.json', lambda route: route.fulfill(status=404, body='no'))
        page.goto(self.url)
        page.wait_for_function("document.getElementById('info').textContent.startsWith('Errore')")
        self.assertIn('impossibile leggere i dati', page.inner_text('#info'))


if __name__ == '__main__':
    unittest.main()
