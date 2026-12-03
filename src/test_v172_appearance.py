"""v1.72 출연 현황표·등장 방식(3-8): 직접 대사 자동 집계, 수동 방식 8종(무대사·목소리·전화·회상·사진·상상·언급·사용자 정의),
대사 유형 연동(V.O.·전화·회상·상상), 예정/실제 구분(언급·예정은 실제 아님), 예정 미등장 조회, 회차/씬 보기, 복제 포함. 가상 데이터만."""
import os, tempfile, unittest
from pathlib import Path
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
from app_store import StudioCatalog, FolderPassword
import appearance as ap


def make(r):
    id = r.create('가상 출연 작품', '웹드라마'); w = r.open(id)
    a = w.add_character('가상갑', ''); b = w.add_character('가상을', ''); c = w.add_character('가상병', '')
    e1 = w.add_episode('1회'); e2 = w.add_episode('2회')
    s1 = w.add_scene(e1, 'S#1'); s2 = w.add_scene(e1, 'S#2'); s3 = w.add_scene(e2, 'S#3')
    w.sync_scene(s1, [{'kind': 'dialogue', 'speaker': a, 'body': '가상 하나'}, {'kind': 'dialogue', 'speaker': a, 'body': '가상 둘', 'dtype': 'vo'},
                      {'kind': 'action', 'body': '가상을이 지나간다'}])                                       # 지문 속 이름은 등장으로 안 셈
    w.sync_scene(s3, [{'kind': 'dialogue', 'speaker': b, 'body': '가상 셋', 'dtype': 'phone'}])
    w.update_scene_info(s2, meta={'planned': [b, c]})
    w.save(); w.close(); return id, (a, b, c), (e1, e2), (s1, s2, s3)


class Data(unittest.TestCase):
    def test_cells_table(self):
        d = tempfile.mkdtemp(); FolderPassword.initialise(d, 'pw-synthetic'); r = StudioCatalog(d, 'pw-synthetic')
        id, (a, b, c), (e1, e2), (s1, s2, s3) = make(r); w = r.open(id)
        try:
            x = ap.scene_cells(w, s1); self.assertEqual(set(x), {a}); self.assertEqual((x[a]['lines'], x[a]['modes']), (2, {'direct', 'voice'}))
            self.assertEqual(ap.scene_cells(w, s3)[b]['modes'], {'direct', 'phone'})
            self.assertEqual({k: v['modes'] for k, v in ap.scene_cells(w, s2).items()}, {b: {'planned'}, c: {'planned'}})
            self.assertEqual(len(ap.planned_missing(w)), 2)
            ap.set_modes(w, s2, b, ['silent']); ap.set_modes(w, s2, c, ['mention'])
            self.assertEqual([m[3] for m in ap.planned_missing(w)], [c])                                       # 언급은 실제 등장 아님
            for bad in (['direct'], ['planned'], ['x']):
                with self.assertRaises(ValueError): ap.set_modes(w, s2, b, bad)
            with self.assertRaises(ValueError): ap.set_modes(w, s2, b, ['custom'], 'x' * 201)
            ap.set_modes(w, s1, c, ['custom', 'flashback'], '가상 꿈'); self.assertEqual(ap.scene_cells(w, s1)[c]['note'], '가상 꿈')
            t = ap.table(w); rows = {x['cid']: x for x in t['rows']}
            self.assertEqual([n for _, n in t['cols']], ['1회', '2회'])
            self.assertEqual((rows[a]['actual_cols'], rows[a]['lines']), (1, 2)); self.assertEqual(rows[b]['actual_cols'], 2)
            self.assertEqual(ap.cell_text(rows[b]['cells'][e1]), '무·예'); self.assertEqual(ap.cell_text(rows[a]['cells'][e1]), '대2·목')
            t = ap.table(w, e1); self.assertEqual([n for _, n in t['cols']], ['S#1', 'S#2'])
            self.assertEqual(ap.cell_text({x['cid']: x for x in t['rows']}[c]['cells'][s2]), '언·예')
            w.save()
            import dupwork
            w.close(); w = None
            nid = dupwork.duplicate_work(r, id, '가상 복제'); w2 = r.open(nid)
            self.assertEqual(ap.scene_cells(w2, s2)[b]['modes'], {'silent', 'planned'}); w2.close()
        finally:
            if w: w.close()

    def test_no_network(self):
        for f in ('appearance.py', 'ui_appearance.py'):
            src = (Path(__file__).parent / f).read_text(encoding='utf-8')
            for bad in ('socket', 'urllib', 'http', 'subprocess', 'QNetwork'): self.assertNotIn(bad, src)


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
        import app_main, ui_appearance
        from device_settings import DeviceSettings
        from PySide6.QtWidgets import QDialog
        app = app_main.make_app(['x'])
        d = tempfile.mkdtemp(); FolderPassword.initialise(d, 'pw-synthetic'); r = StudioCatalog(d, 'pw-synthetic')
        id, (a, b, c), (e1, e2), (s1, s2, s3) = make(r)
        st = DeviceSettings(); st.set('data_folder', d)
        saved = (ui_appearance.AppearanceDialog.exec, ui_appearance.ModesDialog.exec)
        try:
            mw = app_main.MainWindow(r, st); mw.resize(1500, 950); mw.show(); app.processEvents()
            mw.open_work(id); mw.go('characters'); cp = mw.characters
            def mx(dlg): dlg.boxes['silent'].setChecked(True); return QDialog.Accepted
            ui_appearance.ModesDialog.exec = mx
            def ax(dlg):
                self.assertEqual(dlg.table.columnCount(), 4); self.assertFalse(dlg.edit_btn.isEnabled())
                dlg.scope.setCurrentIndex(dlg.scope.findData(e1)); self.assertTrue(dlg.edit_btn.isEnabled())
                row = [i for i, x in enumerate(dlg.rows) if x['cid'] == b][0]
                dlg.table.setCurrentCell(row, 3); dlg.edit_cell()                                                # S#2에 을: 직접 대사 없음
                self.assertEqual(ap.scene_cells(mw.work, s2)[b]['modes'], {'silent', 'planned'})
                dlg.show_missing(); self.assertEqual(dlg.missing.count(), 1); self.assertIn('가상병', dlg.missing.item(0).text())
                dlg.only_actual.setChecked(True); self.assertNotIn(c, [x['cid'] for x in dlg.rows])
                dlg.only_actual.setChecked(False)
                dlg.resize(980, 560); dlg.grab().save(os.path.join(out, 'appearance_table.png'))
                dlg.missing.itemDoubleClicked.emit(dlg.missing.item(0)); return QDialog.Accepted
            ui_appearance.AppearanceDialog.exec = ax; cp.appearance_table()
            self.assertEqual(mw.editor.scene, s2)                                                               # 미등장 목록에서 씬 열기
            mw.flush_all(); mw.close(); st.save()
            self.assertNotIn('가상', (Path(sdir) / 'device.json').read_text(encoding='utf-8'))
        finally:
            ui_appearance.AppearanceDialog.exec, ui_appearance.ModesDialog.exec = saved


if __name__ == '__main__':
    unittest.main()
