"""v2.01~v2.02 작품 기획 자료: 정렬 고르기·사용자 정의 항목(07), 첨부 파일(07: 로컬 사본·실행/외부 접속 없음·원본 보존). 가상 데이터만."""
import os, tempfile, time, unittest
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
from app_store import StudioCatalog, FolderPassword
import materialfiles as mf


class Data(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(); FolderPassword.initialise(self.d, 'pw-synthetic'); self.r = StudioCatalog(self.d, 'pw-synthetic')
        self.wid = self.r.create('가상 자료 보강', '웹드라마'); self.w = self.r.open(self.wid)

    def tearDown(self):
        try: self.w.close()
        except Exception: pass

    def test_sort(self):
        w = self.w
        b = w.add_material('장소', '나 골목'); a = w.add_material('장소', '가 옥상'); c = w.add_material('장소', '다 시장')
        w.db.execute("UPDATE material SET created='2026-01-03', modified='2026-02-01' WHERE id=?", (b,))
        w.db.execute("UPDATE material SET created='2026-01-01', modified='2026-02-03' WHERE id=?", (a,))
        w.db.execute("UPDATE material SET created='2026-01-02', modified='2026-02-02' WHERE id=?", (c,))
        ids = lambda **k: [m['id'] for m in w.materials('장소', **k)]
        self.assertEqual(ids(), [b, a, c])
        self.assertEqual(ids(sort='title'), [a, b, c]); self.assertEqual(ids(sort='title', desc=True), [c, b, a])
        self.assertEqual(ids(sort='created'), [a, c, b]); self.assertEqual(ids(sort='modified', desc=True), [a, c, b])
        w.update_material(c, pinned=True); self.assertEqual(ids(sort='title')[0], c)                       # 고정은 늘 위
        with self.assertRaises(ValueError): w.materials(sort='bad')

    def test_fields(self):
        w = self.w
        a = w.add_material('장소', '가상 옥상', data={'fields': [{'name': '규모', 'value': '작음'}, {'name': '주의', 'value': ''}]})
        self.assertEqual(w.material(a)['data']['fields'][0], {'name': '규모', 'value': '작음'})
        w.add_material('장소', '가상 시장', data={'fields': [{'name': '소속', 'value': '가상 상인회'}, {'name': '규모', 'value': '큼'}]})
        self.assertEqual(w.category_field_names('장소'), ['규모', '주의', '소속'])
        self.assertEqual([m['title'] for m in w.materials(query='상인회')], ['가상 시장'])                      # 내 항목도 검색
        for bad in ([{'name': '', 'value': 'x'}], [{'name': 'a\nb', 'value': ''}], [{'name': 'x' * 41, 'value': ''}], [{'name': 'a'}],
                    [{'name': 'a', 'value': 'b', 'z': 1}], [{'name': 'a', 'value': ''}] * 31, 'x'):
            with self.assertRaises(ValueError): w.add_material('장소', '나쁜 값', data={'fields': bad})
        text = w.editorial_text(); self.assertIn('규모: 작음', text); self.assertNotIn('주의:', text)            # 빈 값은 빼고
        import dataexport as dx
        secs = dx.plan_sections(w, ['장소']); self.assertIn('규모: 작음', secs[0]['rows'][0][1])
        dup = w.duplicate_material(a); self.assertEqual(w.material(dup)['data']['fields'], w.material(a)['data']['fields'])

    def test_files(self):
        w = self.w; m = w.add_material('설정 자료', '가상 설정')
        f = w.add_material_file(m, r'C:\가상\폴더\설정표?.xlsx', b'synthetic-bytes')
        self.assertEqual(w.material_files(m)[0]['name'], '설정표_.xlsx'); self.assertEqual(w.material_file_data(f), b'synthetic-bytes')
        self.assertEqual(mf.clean_name('../../x'), 'x'); self.assertEqual(mf.clean_name('...'), '첨부 파일')
        w.rename_material_file(f, 'a/b.txt'); self.assertEqual(w.material_files(m)[0]['name'], 'b.txt')
        with self.assertRaises(ValueError): w.add_material_file(m, 'big.bin', b'0' * (mf.MAX_FILE + 1))
        for i in range(9): w.add_material_file(m, f'{i}.txt', b'x')
        with self.assertRaises(ValueError): w.add_material_file(m, 'more.txt', b'x')
        dup = w.duplicate_material(m); self.assertEqual(len(w.material_files(dup)), 10)
        with self.assertRaises(PermissionError): w.delete_material_file(f)
        w.delete_material_file(f, confirmed=True); self.assertEqual(len(w.material_files(m)), 9)
        old = mf.MAX_TOTAL; mf.MAX_TOTAL = w.material_files_total() + 3
        try:
            m2 = w.add_material('설정 자료', '둘째'); w.add_material_file(m2, 'a', b'123')
            with self.assertRaises(ValueError): w.add_material_file(m2, 'b', b'1')                            # 작품 전체 한도
        finally: mf.MAX_TOTAL = old
        w.trash_material(m2, confirmed=True)
        with self.assertRaises(ValueError): w.add_material_file(m2, 'c', b'1')
        w.save(); w.close(); w = self.w = self.r.open(self.wid)
        self.assertEqual(len(w.material_files(m)), 9)
        for root, _d, files in os.walk(self.d):
            for x in files:
                with open(os.path.join(root, x), 'rb') as fh: self.assertNotIn(b'synthetic-bytes', fh.read())   # 평문으로 남지 않음


try:
    import PySide6  # noqa
    HAVE_QT = True
except ImportError:
    HAVE_QT = False


@unittest.skipUnless(HAVE_QT, 'PySide6 not installed')
class Ui(unittest.TestCase):
    def test_editor(self):
        os.environ['DRAMA_STUDIO_SETTINGS_DIR'] = tempfile.mkdtemp()
        import app_main, ui_planning, ui_storage
        from device_settings import DeviceSettings
        from PySide6.QtWidgets import QMessageBox, QFileDialog
        app = app_main.make_app(['x'])
        d = tempfile.mkdtemp(); FolderPassword.initialise(d, 'pw-synthetic'); r = StudioCatalog(d, 'pw-synthetic')
        wid = r.create('가상 자료 항목', '웹드라마'); w = r.open(wid)
        a = w.add_material('장소', '나 골목', data={'fields': [{'name': '규모', 'value': '좁음'}]}); b = w.add_material('장소', '가 옥상'); w.save(); w.close()
        st = DeviceSettings(); st.set('data_folder', d)
        src = os.path.join(tempfile.mkdtemp(), '가상 평면도.txt')
        with open(src, 'wb') as fh: fh.write(b'synthetic plan')
        out = os.path.join(tempfile.mkdtemp(), '꺼낸 사본.txt')
        orig = (ui_planning.QMessageBox.question, QFileDialog.getOpenFileName, ui_storage.ask_save_path, ui_planning.QMessageBox.warning)
        warned = []
        ui_planning.QMessageBox.question = staticmethod(lambda *a_, **k: QMessageBox.Yes)
        ui_planning.QMessageBox.warning = staticmethod(lambda *a_, **k: warned.append(a_[2]))
        QFileDialog.getOpenFileName = staticmethod(lambda *a_, **k: (src, ''))
        ui_storage.ask_save_path = lambda *a_, **k: out
        mw = app_main.MainWindow(r, st); mw.resize(1600, 1000); mw.show(); app.processEvents()
        shot = os.environ.get('DRAMA_SHOT_DIR')
        try:
            mw.open_work(wid, go_editor=False); mw.go('planning'); app.processEvents(); pg = mw.planning
            pg.select_material(a); app.processEvents()
            titles = lambda: [pg.cards.item(i).toolTip().split(' · ')[0] for i in range(pg.cards.count())]
            self.assertEqual(titles(), ['나 골목', '가 옥상']); self.assertFalse(pg.sort_desc.isEnabled())
            pg.sort.setCurrentIndex(pg.sort.findData('title')); self.assertEqual(titles(), ['가 옥상', '나 골목'])
            self.assertEqual(st.get('material_sort'), 'title'); self.assertEqual(pg.cards.dragDropMode(), pg.cards.dragDropMode().NoDragDrop)
            pg.sort_desc.setChecked(True); self.assertEqual(titles(), ['나 골목', '가 옥상'])
            # 내 항목
            pg.select_material(b); app.processEvents(); ed = pg.editor
            self.assertEqual(ed.fields.rowCount(), 0); ed.load_cat_fields(); self.assertEqual(ed.fields.item(0, 0).text(), '규모')
            ed.fields.item(0, 1).setText('넓음'); ed.add_field(); ed.fields.item(1, 1).setText('이름 없는 값'); ed.apply()
            self.assertTrue(warned); self.assertEqual(mw.work.material(b)['data'].get('fields', []), [])        # 이름 빈 칸이면 적용 안 함
            ed.fields.setCurrentCell(1, 0); ed.remove_field(); ed.apply()
            self.assertEqual(mw.work.material(b)['data']['fields'], [{'name': '규모', 'value': '넓음'}])
            # 첨부
            self.assertFalse(ed.form.isRowVisible(ed.files)); self.assertFalse(ed.file_save.isVisibleTo(ed))
            ed.add_file(); fs = mw.work.material_files(b); self.assertEqual([x['name'] for x in fs], ['가상 평면도.txt'])
            self.assertTrue(ed.form.isRowVisible(ed.files))
            with open(src, 'rb') as fh: self.assertEqual(fh.read(), b'synthetic plan')                       # 원본 그대로
            if shot: mw.grab().save(os.path.join(shot, 'v201_material_fields_files.png'))
            ed.files.setCurrentRow(0); ed.save_file()
            with open(out, 'rb') as fh: self.assertEqual(fh.read(), b'synthetic plan')
            ed.files.setCurrentRow(0); ed.delete_file(); self.assertEqual(mw.work.material_files(b), [])
            self.assertTrue(os.path.exists(src))
        finally:
            ui_planning.QMessageBox.question, QFileDialog.getOpenFileName, ui_storage.ask_save_path, ui_planning.QMessageBox.warning = orig
            mw.close()


if __name__ == '__main__':
    unittest.main()
