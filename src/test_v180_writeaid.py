"""v1.80 집필 보조(10): 인물별 대사 수·글자 수·비중, 대사 모아보기·검색·씬 열기, 장소 사용 현황, 미등록 인물·장소, 예상 러닝타임(미설정=미산정), 북마크. 가상 데이터만."""
import os, tempfile, unittest
from pathlib import Path
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
from app_store import StudioCatalog, FolderPassword
import writeaid, dupwork


def make(r):
    id = r.create('가상 집필 보조', '웹드라마'); w = r.open(id)
    a = w.add_character('가상갑', ''); b = w.add_character('가상을', '')
    w.add_material('장소', '가상 카페')
    e1 = w.add_episode('1회'); s1 = w.add_scene(e1, 'S#1'); s2 = w.add_scene(e1, 'S#2'); e2 = w.add_episode('2회'); s3 = w.add_scene(e2, 'S#1')
    w.update_scene(s1, meta={'place': '가상 카페'}); w.update_scene(s2, meta={'place': '가상 옥상'}); w.update_scene(s3, meta={'place': '가상 카페'})
    w.sync_scene(s1, [{'kind': 'dialogue', 'speaker': a, 'body': '가상 대사 하나'}, {'kind': 'action', 'body': '가상 지문'}, {'kind': 'dialogue', 'speaker': b, 'body': '응'}])
    w.sync_scene(s2, [{'kind': 'dialogue', 'speaker': None, 'label': '가상 행인', 'body': '저기요'}, {'kind': 'dialogue', 'speaker': a, 'body': '가상 대사 둘'}])
    w.sync_scene(s3, [{'kind': 'action', 'body': '가상 빈 지문'}])
    w.save(); w.close(); return id, (a, b), (s1, s2, s3), (e1, e2)


class Data(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(); FolderPassword.initialise(self.d, 'pw-synthetic'); self.r = StudioCatalog(self.d, 'pw-synthetic')
        self.id, (self.a, self.b), self.s, self.e = make(self.r); self.w = self.r.open(self.id)

    def tearDown(self): self.w.close()

    def test_lines(self):
        st = writeaid.line_stats(self.w); by = {r['name']: r for r in st}
        self.assertEqual([r['name'] for r in st], ['가상갑', '가상 행인', '가상을'])                                       # 글자 많은 순
        g = by['가상갑']; self.assertEqual((g['lines'], g['chars'], g['chars_ns'], g['scenes'], g['registered']), (2, 15, 11, 2, True))
        self.assertEqual(by['가상 행인']['registered'], False); self.assertEqual(round(sum(r['share'] for r in st)), 100)
        self.assertEqual(g['first'], ('1회', 'S#1'))
        self.assertEqual([r['name'] for r in writeaid.line_stats(self.w, self.e[1])], [])                                # 회차 범위
        ls = writeaid.lines_of(self.w, self.a); self.assertEqual([x[3] for x in ls], ['가상 대사 하나', '가상 대사 둘'])
        self.assertEqual([x[3] for x in writeaid.lines_of(self.w, self.a, '둘')], ['가상 대사 둘'])
        self.assertEqual(writeaid.lines_of(self.w, 'label:가상 행인')[0][2], self.s[1])

    def test_places_unregistered(self):
        p = writeaid.place_usage(self.w)
        self.assertEqual([(x['place'], x['registered'], len(x['scenes'])) for x in p], [('가상 카페', True, 2), ('가상 옥상', False, 1)])
        ppl, pl = writeaid.unregistered(self.w)
        self.assertEqual(([r['name'] for r in ppl], [r['place'] for r in pl]), (['가상 행인'], ['가상 옥상']))
        self.assertEqual(len(self.w.characters()), 2)                                                                  # 자동 등록 안 함

    def test_runtime(self):
        rows, total = writeaid.runtime(self.w); self.assertIsNone(total); self.assertTrue(all(r['minutes'] is None for r in rows))   # 미설정=미산정
        writeaid.set_runtime_config(self.w, 6, 30, 60)
        rows, total = writeaid.runtime(self.w)
        self.assertEqual((rows[0]['dialogue_chars'], rows[0]['action_blocks'], rows[0]['scenes']), (15, 1, 2))
        self.assertEqual(rows[0]['minutes'], 5.0); self.assertEqual(rows[1]['minutes'], 1.5)
        self.assertEqual(total, round(rows[0]['minutes'] + 1.5, 1))
        for bad in ((0, 0, 0), (-1, 0, 0), (5, 601, 0), ('x', 0, 0), (5, 0, 1.5)):
            with self.assertRaises(ValueError): writeaid.set_runtime_config(self.w, *bad)

    def test_bookmarks(self):
        b1 = writeaid.add_bookmark(self.w, self.s[2], 0, '가상 끝'); b2 = writeaid.add_bookmark(self.w, self.s[0], 3)
        self.assertEqual([b['id'] for b in writeaid.bookmarks(self.w)], [b2, b1])                                       # 원고 순서
        writeaid.rename_bookmark(self.w, b2, '가상 시작'); self.assertEqual(writeaid.bookmarks(self.w)[0]['label'], '가상 시작')
        for bad in ((self.s[0], -1, ''), (self.s[0], 0, 'x' * 101), ('f' * 32, 0, '')):
            with self.assertRaises(ValueError): writeaid.add_bookmark(self.w, *bad)
        self.w.trash_scene(self.s[2], confirmed=True) if hasattr(self.w, 'trash_scene') else None
        writeaid.delete_bookmark(self.w, b1); self.assertEqual(len(writeaid.bookmarks(self.w)), 1)
        self.w.save()
        new = dupwork.duplicate_work(self.r, self.id, '가상 복제')
        c = self.r.open(new)
        try: self.assertEqual(len(writeaid.bookmarks(c)), 1)                                                         # 작품 복제에 포함
        finally: c.close()

    def test_no_network(self):
        for f in ('writeaid.py', 'ui_writeaid.py'):
            src = (Path(__file__).parent / f).read_text(encoding='utf-8')
            for bad in ('socket', 'urllib', 'http', 'subprocess', 'QNetwork', 'keyPress', 'installEventFilter'): self.assertNotIn(bad, src)


try:
    import PySide6  # noqa
    HAVE_QT = True
except ImportError:
    HAVE_QT = False


@unittest.skipUnless(HAVE_QT, 'PySide6 not installed')
class Ui(unittest.TestCase):
    def test_dialog(self):
        os.environ['DRAMA_STUDIO_SETTINGS_DIR'] = sdir = tempfile.mkdtemp()
        out = os.environ.get('DRAMA_SHOT_DIR') or tempfile.mkdtemp()
        import app_main, ui_writeaid
        from device_settings import DeviceSettings
        from PySide6.QtWidgets import QInputDialog
        app = app_main.make_app(['x'])
        d = tempfile.mkdtemp(); FolderPassword.initialise(d, 'pw-synthetic'); r = StudioCatalog(d, 'pw-synthetic')
        id, (a, b), s, e = make(r)
        st = DeviceSettings(); st.set('data_folder', d); saved = (QInputDialog.getText, ui_writeaid.WriteAidDialog.exec)
        QInputDialog.getText = staticmethod(lambda *x, **k: ('가상 북마크', True))
        try:
            mw = app_main.MainWindow(r, st); mw.resize(1500, 950); mw.show(); app.processEvents()
            mw.open_work(id); mw.open_scene(s[1]); ed = mw.editor.editor; c = ed.textCursor(); c.setPosition(2); ed.setTextCursor(c)
            mw.editor.add_bookmark(); self.assertEqual(writeaid.bookmarks(mw.work)[0]['pos'], 2)
            shots = []
            def ex(dlg):
                self.assertEqual(dlg.stats.rowCount(), 3); dlg.stats.selectRow(0); self.assertEqual(dlg.lines.count(), 2)
                dlg.q.setText('둘'); self.assertEqual(dlg.lines.count(), 1); dlg.q.clear()
                dlg.resize(980, 640); dlg.grab().save(os.path.join(out, 'writeaid_lines.png'))
                dlg.tabs.setCurrentIndex(1); dlg.places.selectRow(0); self.assertEqual(dlg.place_scenes.count(), 2)
                dlg.tabs.setCurrentIndex(2); self.assertEqual((dlg.un_people.item(0, 0).text(), dlg.un_places.item(0, 0).text()), ('가상 행인', '가상 옥상'))
                dlg.tabs.setCurrentIndex(3); self.assertIn('미산정', dlg.rt_total.text())
                dlg.cpm.setValue(6); dlg.act.setValue(30); dlg.scn.setValue(60); dlg.save_runtime(); self.assertIn('약', dlg.rt_total.text())
                dlg.grab().save(os.path.join(out, 'writeaid_runtime.png'))
                dlg.tabs.setCurrentIndex(4); self.assertEqual(dlg.bm.count(), 1); dlg.bm.setCurrentRow(0); dlg.open_bookmark(); return 0
            ui_writeaid.WriteAidDialog.exec = ex
            mw.go('records'); mw.records.write_aid()
            self.assertEqual((mw.editor.scene, ed.textCursor().position()), (s[1], 2))                                    # 북마크로 이동
            self.assertEqual(writeaid.runtime_config(mw.work)['cpm'], 6)
            mw.flush_all(); mw.close(); st.save()
            self.assertNotIn('가상', (Path(sdir) / 'device.json').read_text(encoding='utf-8'))
        finally:
            QInputDialog.getText, ui_writeaid.WriteAidDialog.exec = saved


if __name__ == '__main__':
    unittest.main()
