"""v1.50 대본 양식·출력 데이터 (synthetic data only)."""
import io, json, os, tempfile, unittest, zipfile
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
from app_store import StudioCatalog
from templates import validate, builtin_templates, TEMPLATE_TYPES, heading_text


def rows(c):
    return [{'id': None, 'kind': 'action', 'body': '가상 지문', 'speaker': None, 'label': ''},
            {'id': None, 'kind': 'dialogue', 'body': '가상 대사', 'speaker': c, 'label': ''},
            {'id': None, 'kind': 'parenthetical', 'body': '웃으며', 'speaker': None, 'label': ''},
            {'id': None, 'kind': 'transition', 'body': '컷 투', 'speaker': None, 'label': ''}]


class Templates(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory(); self.r = StudioCatalog(self.t.name, 'pw-synthetic')
        self.id = self.r.create('가상 양식 작품', '영화 시나리오'); self.w = self.r.open(self.id)
        self.c = self.w.add_character('가상인물 가'); self.e1 = self.w.add_episode('1회'); self.e2 = self.w.add_episode('2회')
        self.s1 = self.w.add_scene(self.e1, '카페 / 내부 / 밤'); self.s2 = self.w.add_scene(self.e2, 'S#7. 옥상 / 외부 / 낮')
        self.w.sync_scene(self.s1, rows(self.c)); self.w.sync_scene(self.s2, rows(self.c)[:2])

    def tearDown(self):
        self.w.close(); self.t.cleanup()

    def test_builtins_match_08_defaults(self):
        b = builtin_templates(); self.assertEqual(len(b), 6); self.assertEqual([x['type'] for x in b.values()], list(TEMPLATE_TYPES))
        for t in b.values():
            self.assertIn('자체 예시', t['name'])
            self.assertEqual((t['paper'], t['margin_top'], t['margin_left'], t['font'], t['font_pt'], t['line_spacing'], t['stretch'], t['letter_spacing']),
                             ('A4', 20, 20, 'Malgun Gothic', 11, 150, 100, 0.0))
        self.assertEqual(self.w.current_template_id(), 'builtin:5', 'default follows work type')
        self.assertEqual(heading_text(b['builtin:1'], 1, '카페 / 내부 / 밤'), 'S#1. 카페 / 내부 / 밤')
        self.assertEqual(heading_text(b['builtin:1'], 3, 'S#7. 옥상'), 'S#7. 옥상', 'existing number kept')

    def test_validate_rejects_bad_input(self):
        good = dict(builtin_templates()['builtin:1'], name='내 양식'); self.assertEqual(validate(good)['name'], '내 양식')
        for bad in ({'name': 'x', 'evil': 1}, {'name': 'x', 'font_pt': 200}, {'name': 'x', 'paper': 'A0'}, {'name': ''},
                    {'name': 'x', 'heading_format': '{__class__}'}, {'name': 'x', 'heading_format': '{n.real}'}, {'name': 'x', 'styles': {'dialogue': {'indent': 999}}},
                    {'name': 'x', 'margin_left': 70}, {'name': 'x', 'landscape': 'yes'}, {'name': 'x\n'}):
            with self.assertRaises(ValueError, msg=bad): validate(bad)

    def test_save_duplicate_trash_import_export(self):
        w = self.w
        with self.assertRaises(PermissionError): w.save_template({'name': 'x'}, 'builtin:1')
        d = w.duplicate_template('builtin:1'); self.assertFalse(w.template(d)['builtin'])
        w.save_template(dict(w.template(d), font_pt=12, speaker_layout='above_left'), d); self.assertEqual(w.template(d)['font_pt'], 12)
        w.set_current_template(d); self.assertEqual(w.current_template_id(), d)
        raw = w.export_template_bytes(d); self.assertEqual(json.loads(raw)['format'], 'drama-studio-template')
        n = w.import_template_bytes(raw); self.assertEqual(w.template(n)['font_pt'], 12)
        for bad in (b'not json', b'{"name":"x"}', b'x' * 70000, json.dumps({'format': 'drama-studio-template', 'version': 1, 'name': 'x', 'path': 'C:/a'}).encode()):
            with self.assertRaises(ValueError): w.import_template_bytes(bad)
        with self.assertRaises(PermissionError): w.trash_template(d)
        w.trash_template(d, confirmed=True); self.assertEqual(w.current_template_id(), 'builtin:5', 'falls back when current removed')
        w.save(); self.assertNotIn('내 양식'.encode(), (self.r.root / (self.id + '.vault')).read_bytes())

    def test_scope_and_outputs_do_not_change_manuscript(self):
        w = self.w; t = w.template('builtin:1'); before = [w.blocks(s) for s in (self.s1, self.s2)]
        self.assertEqual([e['title'] for e, _ in w.output_sections()], ['1회', '2회'])
        self.assertEqual([e['title'] for e, _ in w.output_sections(episodes={self.e2})], ['2회'])
        self.assertEqual([[x[0] for x in sc] for _, sc in w.output_sections(scenes={self.s1})], [[self.s1]])
        txt = w.text_with_template(t)
        self.assertIn('S#1. 카페 / 내부 / 밤', txt); self.assertIn('S#7. 옥상 / 외부 / 낮', txt); self.assertIn('가상인물 가\t가상 대사', txt)
        self.assertIn('(웃으며)', txt); self.assertIn('\f', txt, 'episode page break')
        doc = zipfile.ZipFile(io.BytesIO(w.docx_with_template(t))).read('word/document.xml').decode()
        self.assertIn('가상 대사', doc); self.assertIn('pageBreakBefore', doc); self.assertIn('w:ind', doc)
        foot = zipfile.ZipFile(io.BytesIO(w.docx_with_template(t))).read('word/footer1.xml').decode(); self.assertIn('PAGE', foot)
        self.assertEqual([w.blocks(s) for s in (self.s1, self.s2)], before, 'manuscript unchanged')

    def test_pdf_pages_from_real_layout(self):
        from PySide6.QtWidgets import QApplication
        app = QApplication.instance() or QApplication([])
        import typeset
        w = self.w; t = w.template('builtin:1')
        w.sync_scene(self.s1, rows(self.c) * 60)
        pdf, lay = typeset.pdf_bytes(w, t); self.assertTrue(pdf.startswith(b'%PDF')); self.assertGreater(lay.pages, 2)
        big = dict(t, font_pt=16); self.assertGreater(typeset.layout(w, validate(big)).pages, lay.pages, 'bigger font -> more pages')
        self.assertNotIn('가상인물'.encode('utf-16-be'), pdf[:200])
        img = typeset.preview_image(lay, 0, 400); self.assertEqual(img.width(), 400)
        one = typeset.layout(w, t, scenes={self.s2}); self.assertEqual(one.pages, 1)


if __name__ == '__main__':
    unittest.main()
