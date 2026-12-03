"""v1.64 작품 복제(2-7): 전체/선택/양식 복제, 연결 검사, 원본 불변, 새 ID·생성일, 실패 시 정리, 홈 화면 연결. 가상 데이터만."""
import os, tempfile, unittest
from pathlib import Path
from unittest import mock
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
from app_store import StudioCatalog, FolderPassword
import dupwork, progress


def make(r):
    id = r.create('가상 원본', '웹드라마'); w = r.open(id)
    w.update_info({'logline': '가상 로그라인', 'target_episodes': 2}); w.set_custom_fields([('가상 항목', '가상 값')])
    c = w.add_character('가상인물', ''); d = w.add_character('가상상대', '')
    e = w.add_episode('1회'); s = w.add_scene(e, 'S#1')
    w.sync_scene(s, [{'kind': 'dialogue', 'speaker': c, 'body': '가상 대사'}, {'kind': 'action', 'body': '가상 지문'}])
    w.add_relation(c, d, {'label': '가상 관계'}) if hasattr(w, 'add_relation') else None
    w.set_status('집필 중'); w.set_favorite(True); progress.set_config(w, 'manual', manual=30)
    w.save(); w.close(); return id


class Data(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(); FolderPassword.initialise(self.d, 'pw-synthetic'); self.r = StudioCatalog(self.d, 'pw-synthetic')
        self.src = make(self.r); self.before = (Path(self.d) / f'{self.src}.vault').read_bytes()

    def tearDown(self):
        self.assertEqual((Path(self.d) / f'{self.src}.vault').read_bytes(), self.before)                   # 원본 변경 금지

    def test_full(self):
        self.assertEqual(dupwork.default_title('가상 원본'), '가상 원본 - 복제본')
        new = dupwork.duplicate_work(self.r, self.src, '가상 원본 - 복제본')
        self.assertNotEqual(new, self.src)
        a, b = self.r.open(self.src), self.r.open(new)
        try:
            self.assertEqual(b.info()['title'], '가상 원본 - 복제본'); self.assertEqual(b.info()['logline'], '가상 로그라인')
            self.assertEqual(b.custom_fields(), [('가상 항목', '가상 값')])
            sa = [s['id'] for e in a.episodes() for s in a.scenes(e['id'])]; sb = [s['id'] for e in b.episodes() for s in b.scenes(e['id'])]
            self.assertEqual([x[4] for x in b.blocks(sb[0])], ['가상 대사', '가상 지문'])                    # 원고·화자 연결 유지
            self.assertEqual(b.blocks(sb[0])[0][3], a.blocks(sa[0])[0][3])
            fb = b.flags(); self.assertEqual((fb['status'], fb['favorite'], fb['pinned']), ('기획 중', False, False))   # 상태·즐겨찾기 기본 제외
            self.assertNotEqual(fb['created'], a.flags()['created']); self.assertIsNone(progress.config(b)['mode'])
            self.assertEqual(b.history(), a.history()[:0])                                                  # 이력 기본 제외
            b.sync_scene(sb[0], [{'kind': 'action', 'body': '복제본만 바뀜'}]); b.save()
            self.assertEqual([x[4] for x in a.blocks(sa[0])], ['가상 대사', '가상 지문'])                    # 독립
        finally: a.close(); b.close()
        with_opt = dupwork.duplicate_work(self.r, self.src, '가상 둘', dupwork.DEFAULT_FULL + ('status', 'favorite', 'history'))
        c = self.r.open(with_opt)
        try:
            self.assertEqual((c.flags()['status'], c.flags()['favorite'], progress.config(c)['manual']), ('집필 중', True, 30))
            self.assertTrue(progress.status_history(c))
        finally: c.close()
        self.assertEqual(sorted(x for x in os.listdir(self.d) if x.endswith('.vault') and len(x) == 38), sorted(f'{i}.vault' for i in (self.src, new, with_opt)))

    def test_select_and_links(self):
        self.assertEqual(dupwork.missing_links(['manuscript']), [('manuscript', 'sections'), ('manuscript', 'characters')])
        self.assertEqual(dupwork.missing_links(['relations', 'characters']), [])
        self.assertEqual(dupwork.with_links(['manuscript']), ['characters', 'sections', 'manuscript'])
        with self.assertRaises(ValueError): dupwork.duplicate_work(self.r, self.src, 'x', ['manuscript'])
        new = dupwork.duplicate_work(self.r, self.src, '가상 인물만', ['characters'])
        w = self.r.open(new)
        try:
            self.assertEqual(len(w.episodes()), 0); self.assertEqual(sorted(n for _, n, *_ in w.db.execute('SELECT id,name FROM character')), ['가상상대', '가상인물'])
            self.assertEqual(w.custom_fields(), [('가상 항목', '가상 값')])
        finally: w.close()
        new = dupwork.duplicate_work(self.r, self.src, '가상 회차만', ['sections'])
        w = self.r.open(new)
        try: self.assertEqual(len(w.episodes()), 1); self.assertEqual(w.db.execute('SELECT COUNT(*) FROM block').fetchone()[0], 0); self.assertEqual(w.db.execute('SELECT COUNT(*) FROM character').fetchone()[0], 0)
        finally: w.close()

    def test_template(self):
        new = dupwork.duplicate_work(self.r, self.src, '가상 양식', template=True)
        w = self.r.open(new)
        try:
            i = w.info(); self.assertEqual((i['type'], i['logline'], i['target_episodes']), ('웹드라마', '', None))
            self.assertEqual(w.custom_fields(), [('가상 항목', '')])                                         # 이름만
            self.assertEqual(w.db.execute('SELECT COUNT(*) FROM character').fetchone()[0], 0); self.assertEqual(len(w.episodes()), 0)
        finally: w.close()

    def test_failure_cleanup(self):
        before = sorted(os.listdir(self.d))
        with mock.patch.object(self.r, '_validate', side_effect=ValueError('검사 실패')):
            with self.assertRaises(ValueError): dupwork.duplicate_work(self.r, self.src, '가상 실패')
        self.assertEqual(sorted(os.listdir(self.d)), before)                                                 # 불완전 복제본 없음
        with mock.patch('dupwork.shutil.disk_usage', return_value=mock.Mock(free=10)):
            with self.assertRaises(OSError): dupwork.duplicate_work(self.r, self.src, '가상 공간 부족')
        self.assertEqual(sorted(os.listdir(self.d)), before)
        for bad in ('', '   '):
            with self.assertRaises(ValueError): dupwork.duplicate_work(self.r, self.src, bad)
        with self.assertRaises(ValueError): dupwork.duplicate_work(self.r, self.src, 'x', ['없는 묶음'])

    def test_no_network(self):
        for f in ('dupwork.py', 'ui_dupwork.py'):
            src = (Path(__file__).parent / f).read_text(encoding='utf-8')
            for bad in ('socket', 'urllib', 'http', 'subprocess', 'QNetwork'): self.assertNotIn(bad, src)


try:
    import PySide6  # noqa
    HAVE_QT = True
except ImportError:
    HAVE_QT = False


@unittest.skipUnless(HAVE_QT, 'PySide6 not installed')
class Ui(unittest.TestCase):
    def test_home_duplicate(self):
        os.environ['DRAMA_STUDIO_SETTINGS_DIR'] = sdir = tempfile.mkdtemp()
        out = os.environ.get('DRAMA_SHOT_DIR') or tempfile.mkdtemp()
        import app_main, ui_dupwork
        from device_settings import DeviceSettings
        from PySide6.QtWidgets import QMessageBox, QDialog
        app = app_main.make_app(['x'])
        saved = (QMessageBox.question, ui_dupwork.DuplicateDialog.exec); asked = []
        QMessageBox.question = staticmethod(lambda *a, **k: asked.append(a[2]) or QMessageBox.Yes)
        try:
            d = tempfile.mkdtemp(); FolderPassword.initialise(d, 'pw-synthetic'); r = StudioCatalog(d, 'pw-synthetic'); src = make(r)
            st = DeviceSettings(); st.set('data_folder', d)
            mw = app_main.MainWindow(r, st); mw.resize(1400, 900); mw.show(); app.processEvents()
            mw.open_work(src); mw.go('home'); hp = mw.home; hp.refresh()
            for i in range(hp.works.count()):
                if hp.works.item(i).data(app_main.Qt.UserRole) == src: hp.works.setCurrentRow(i)
            def ex(dlg):
                self.assertEqual(dlg.title.text(), '가상 원본 - 복제본')
                self.assertFalse(dlg.checks['manuscript'].isEnabled()); self.assertTrue(dlg.checks['status'].isEnabled())   # 전체: 1~21 고정
                dlg.select.setChecked(True)
                for k, c in dlg.checks.items(): c.setChecked(k == 'manuscript')
                dlg.resize(560, 560); dlg.grab().save(os.path.join(out, 'duplicate_dialog.png'))
                dlg.after.setCurrentIndex(1); dlg.accept_dup(); return QDialog.Accepted if dlg.groups else 0
            ui_dupwork.DuplicateDialog.exec = ex
            hp.duplicate_selected()
            self.assertTrue(any('회차·씬' in a for a in asked))                                              # 연결 안내
            self.assertEqual(mw.work.info()['title'], '가상 원본 - 복제본'); self.assertNotEqual(mw.work.id, src)   # 복제본 열기
            sb = [s['id'] for e in mw.work.episodes() for s in mw.work.scenes(e['id'])]
            self.assertEqual(len(mw.work.blocks(sb[0])), 2)
            mw.go('home'); hp.refresh(); self.assertEqual(len(hp._rows), 2)
            mw.flush_all(); mw.close(); st.save()
            self.assertNotIn('가상', (Path(sdir) / 'device.json').read_text(encoding='utf-8'))
        finally:
            QMessageBox.question, ui_dupwork.DuplicateDialog.exec = saved


if __name__ == '__main__':
    unittest.main()
