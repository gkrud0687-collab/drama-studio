"""v2.06 회차·씬 영구 삭제(06): 휴지통 + 제목 입력 확인, 포함 원고·이미지·연결 정리, 다른 자료는 연결만 끊음. 가상 데이터만."""
import json, os, tempfile, unittest
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
from app_store import StudioCatalog, FolderPassword
from test_v159_scene_images import png


class Data(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(); FolderPassword.initialise(self.d, 'pw-synthetic'); self.r = StudioCatalog(self.d, 'pw-synthetic')
        self.wid = self.r.create('가상 영구 삭제', '웹드라마'); self.w = w = self.r.open(self.wid)
        self.c = w.add_character('가상 하나')
        self.e1 = w.add_episode('1회'); self.e2 = w.add_episode('2회')
        self.s1 = w.add_scene(self.e1, 'S#1. 남김'); self.s2 = w.add_scene(self.e2, 'S#2. 지움'); self.s3 = w.add_scene(self.e2, 'S#3. 지움 둘')
        self.b_keep = w.append(self.s1, 'dialogue', '남는 대사', speaker=self.c)
        self.b_gone = w.append(self.s2, 'dialogue', '지워질 대사', speaker=self.c); w.append(self.s3, 'action', '지워질 지문')
        w.add_scene_image(self.s2, png(), '가상 이미지')
        self.m = w.add_material('장소', '가상 옥상', data={'links': [{'kind': 'scene', 'id': self.s2}, {'kind': 'episode', 'id': self.e2}, {'kind': 'scene', 'id': self.s1}]})
        self.f = w.add_material('복선', '가상 열쇠', data={'planted': self.s1, 'payoff': self.s2})
        self.t = w.add_todo('가상 할 일', link={'kind': 'scene', 'id': self.s3})

    def tearDown(self):
        try: self.w.close()
        except Exception: pass

    def test_guards(self):
        w = self.w
        with self.assertRaises(ValueError): w.purge_section('episode', self.e2, '2회', confirmed=True)       # 휴지통에 없으면 안 됨
        w.trash_section('episode', self.e2, confirmed=True)
        with self.assertRaises(ValueError): w.purge_section('episode', self.e2, '2회')                       # 확인 없이는 안 됨
        with self.assertRaises(ValueError): w.purge_section('episode', self.e2, '틀린 제목', confirmed=True)
        with self.assertRaises(ValueError): w.purge_section('x', self.e2, '2회', confirmed=True)
        self.assertEqual(len(w.trashed_sections()), 1)       # 휴지통에는 회차만 있음
        self.assertEqual(w.db.execute('SELECT COUNT(*) FROM episode').fetchone()[0], 2)                      # 아무것도 안 지워짐

    def test_purge_episode(self):
        w = self.w; w.trash_section('episode', self.e2, confirmed=True)
        imp = w.purge_impact('episode', self.e2); self.assertEqual((imp['scenes'], imp['blocks'], imp['links']), (2, 2, 3))
        out = w.purge_section('episode', self.e2, '2회', confirmed=True); self.assertEqual(out, {'scenes': 2, 'blocks': 2})
        q = lambda sql: w.db.execute(sql).fetchone()[0]
        self.assertEqual((q('SELECT COUNT(*) FROM episode'), q('SELECT COUNT(*) FROM scene'), q('SELECT COUNT(*) FROM block'), q('SELECT COUNT(*) FROM scene_image')), (1, 1, 1, 0))
        self.assertEqual(w.db.execute('SELECT COUNT(*) FROM scene_meta WHERE id IN (?,?)', (self.s2, self.s3)).fetchone()[0], 0)
        self.assertEqual(w.db.execute('SELECT COUNT(*) FROM episode_meta WHERE id=?', (self.e2,)).fetchone()[0], 0)
        self.assertEqual(w.material(self.m)['data']['links'], [{'kind': 'scene', 'id': self.s1}])             # 자료는 남고 연결만 끊김
        d = w.material(self.f)['data']; self.assertEqual((d['planted'], d['payoff']), (self.s1, None))
        self.assertEqual(w.todos()[0]['link'], {}); self.assertEqual(w.todos()[0]['text'], '가상 할 일')
        self.assertEqual(w.blocks(self.s1)[0][4], '남는 대사')                                                  # 다른 회차 원고는 그대로
        self.assertEqual(w.trashed_sections(), [])
        w.save(); w.close(); w = self.w = self.r.open(self.wid)
        self.assertEqual(len(w.episodes()), 1)

    def test_purge_scene_and_refs(self):
        w = self.w
        pid = w.add_period(self.c, '가상 시기', start_ep=self.e1, end_ep=self.e2)
        w.trash_section('scene', self.s2, confirmed=True)
        self.assertEqual(w.purge_section('scene', self.s2, 'S#2. 지움', confirmed=True), {'scenes': 1, 'blocks': 1})
        self.assertEqual([s['id'] for s in w.scenes(self.e2)], [self.s3])                                    # 같은 회차의 다른 씬은 남음
        w.trash_section('episode', self.e2, confirmed=True); w.purge_section('episode', self.e2, '2회', confirmed=True)
        p = next(x for x in w.periods(self.c) if x['id'] == pid); self.assertEqual((p['start_ep'], p['end_ep']), (self.e1, ''))   # 시기 범위 끝만 끊김
        w.trash_section('episode', self.e1, confirmed=True); w.purge_section('episode', self.e1, '1회', confirmed=True)
        self.assertEqual(w.episodes(), []); self.assertEqual(w.db.execute('SELECT COUNT(*) FROM block').fetchone()[0], 0)
        self.assertEqual(w.characters()[0]['name'], '가상 하나')                                                # 인물은 그대로


try:
    import PySide6  # noqa
    HAVE_QT = True
except ImportError:
    HAVE_QT = False


@unittest.skipUnless(HAVE_QT, 'PySide6 not installed')
class Ui(unittest.TestCase):
    def test_trash_dialog(self):
        os.environ['DRAMA_STUDIO_SETTINGS_DIR'] = tempfile.mkdtemp()
        import app_main, ui_sections
        from device_settings import DeviceSettings
        from PySide6.QtWidgets import QDialog, QMessageBox
        app = app_main.make_app(['x'])
        d = tempfile.mkdtemp(); FolderPassword.initialise(d, 'pw-synthetic'); r = StudioCatalog(d, 'pw-synthetic')
        wid = r.create('가상 삭제 화면', '웹드라마'); w = r.open(wid); e = w.add_episode('1회'); e2 = w.add_episode('2회'); w.add_scene(e2, 'S#1'); w.trash_section('episode', e2, confirmed=True); w.save(); w.close()
        st = DeviceSettings(); st.set('data_folder', d)
        mw = app_main.MainWindow(r, st); mw.resize(1500, 900); mw.show(); app.processEvents()
        answers = []; warned = []
        orig = (QDialog.exec, ui_sections.QInputDialog.getText, QMessageBox.warning)
        ui_sections.QInputDialog.getText = staticmethod(lambda *a, **k: (answers.pop(0), True))
        QMessageBox.warning = staticmethod(lambda *a, **k: warned.append(a[2]))
        t = self
        def fake(dlg):
            dd, lst, purge = mw.episodes._trash_dialog; lst.setCurrentRow(0)
            answers[:] = ['틀린 제목']; purge(); t.assertEqual(lst.count(), 1); t.assertEqual(len(warned), 1)      # 제목이 틀리면 그대로
            answers[:] = ['2회']; purge(); t.assertEqual(lst.count(), 0)
            return QDialog.Accepted
        QDialog.exec = fake
        try:
            mw.open_work(wid, go_editor=False); mw.go('episodes'); app.processEvents(); mw.episodes.show_trash()
            self.assertEqual([x['title'] for x in mw.work.episodes()], ['1회']); self.assertEqual(mw.work.trashed_sections(), [])
            self.assertTrue(any(True for _ in mw.store.backups(wid)))                                         # 사전 백업이 만들어짐
        finally:
            QDialog.exec, ui_sections.QInputDialog.getText, QMessageBox.warning = orig; mw.close()


if __name__ == '__main__':
    unittest.main()
