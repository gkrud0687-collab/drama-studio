"""v1.77 관계도 출력(3-7): PNG·SVG·PDF(관계도+표)·XLSX 관계 목록, 비밀 관계 기본 제외, 보기 필터 반영, 출력 후 화면 상태 유지. 가상 데이터만."""
import io, os, tempfile, unittest, zipfile
from pathlib import Path
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
from app_store import StudioCatalog, FolderPassword
import relmap_export


def make(r):
    id = r.create('가상 관계 출력', '웹드라마'); w = r.open(id)
    cs = [w.add_character(n, '') for n in ('가상갑', '가상을', '가상병')]
    ep = w.add_episode('가상 1회'); m = w.add_rel_map('가상 관계도')
    for i, c in enumerate(cs): w.add_node(m, c, 100.0 + 300 * i, 100.0)
    e = w.add_edge(m, cs[0], cs[1], label='가상 친구', rtype='사회', rsub='친구', intimacy=7, mutual=True, episodes=[ep])
    f = w.add_edge(m, cs[1], cs[2], label='가상 원수', rtype='부정')
    s = w.add_edge(m, cs[0], cs[2], label='가상 비밀연인', rtype='연애', truth='actual')
    w.save(); w.close(); return id, m, cs, (e, f, s), ep


def sheet(data):
    return zipfile.ZipFile(io.BytesIO(data)).read('xl/worksheets/sheet1.xml').decode('utf-8')


class Data(unittest.TestCase):
    def test_rows(self):
        d = tempfile.mkdtemp(); FolderPassword.initialise(d, 'pw-synthetic'); r = StudioCatalog(d, 'pw-synthetic')
        id, m, cs, (e, f, s), ep = make(r); w = r.open(id)
        try:
            edges = w.edges(m); names = {c['id']: c['name'] for c in w.characters()}
            self.assertEqual({x['id'] for x in relmap_export.pick(edges)}, {e, f})                                  # 비밀(실제) 관계 기본 제외
            self.assertEqual(len(relmap_export.pick(edges, True)), 3); self.assertEqual([x['id'] for x in relmap_export.pick(edges, True, {f})], [f])
            rows = relmap_export.rows(relmap_export.pick(edges), names, {ep: '가상 1회'})
            self.assertEqual(rows[0][:4], ('가상갑', '↔', '가상을', '사회')); self.assertEqual((rows[0][10], rows[0][16]), (7, '가상 1회'))
            self.assertEqual(len(rows[0]), len(relmap_export.HEAD))
            x = sheet(relmap_export.xlsx_bytes(rows, '가상 관계도'))
            self.assertIn('가상 친구', x); self.assertNotIn('가상 비밀연인', x); self.assertIn('<v>7</v>', x)          # 숫자는 숫자 칸
            self.assertIn('친밀도', x)
            self.assertIn('비밀 관계는 포함을 고른 경우에만', relmap_export.html(rows, '가상'))
        finally: w.close()

    def test_no_network(self):
        src = (Path(__file__).parent / 'relmap_export.py').read_text(encoding='utf-8')
        for bad in ('socket', 'urllib', 'http', 'subprocess', 'QNetwork'): self.assertNotIn(bad, src)


try:
    import PySide6  # noqa
    HAVE_QT = True
except ImportError:
    HAVE_QT = False


@unittest.skipUnless(HAVE_QT, 'PySide6 not installed')
class Ui(unittest.TestCase):
    def test_export(self):
        os.environ['DRAMA_STUDIO_SETTINGS_DIR'] = tempfile.mkdtemp()
        out = os.environ.get('DRAMA_SHOT_DIR') or tempfile.mkdtemp()
        import app_main, ui_relmap
        from device_settings import DeviceSettings
        from PySide6.QtWidgets import QDialog
        from PySide6.QtGui import QImage
        app = app_main.make_app(['x'])
        d = tempfile.mkdtemp(); FolderPassword.initialise(d, 'pw-synthetic'); r = StudioCatalog(d, 'pw-synthetic')
        id, m, cs, (e, f, s), ep = make(r)
        st = DeviceSettings(); st.set('data_folder', d); saved = ui_relmap.MapExportDialog.exec
        try:
            mw = app_main.MainWindow(r, st); mw.resize(1600, 1000); mw.show(); app.processEvents()
            mw.open_work(id); mw.go('relations'); pg = mw.relations; app.processEvents()
            dest = Path(tempfile.mkdtemp())
            png = pg.export_to('png', path=dest / 'a.png'); self.assertFalse(QImage(str(png)).isNull())
            self.assertTrue(pg.edge_items[s].isVisible())                                                           # 출력 뒤 화면은 그대로
            svg = pg.export_to('svg', path=dest / 'a.svg'); self.assertIn('<svg', svg.read_text(encoding='utf-8'))
            pdf = pg.export_to('pdf', path=dest / 'a.pdf'); self.assertEqual(pdf.read_bytes()[:4], b'%PDF')
            x = pg.export_to('xlsx', path=dest / 'a.xlsx'); t = sheet(x.read_bytes())
            self.assertIn('가상 원수', t); self.assertNotIn('가상 비밀연인', t)
            pg.f_type.setCurrentIndex(pg.f_type.findData('사회')); app.processEvents()                                # 보기 필터: 사회 관계만
            self.assertFalse(pg.edge_items[f].isVisible())
            pg.render_image(); self.assertFalse(pg.edge_items[f].isVisible())                                       # 그림 출력이 숨긴 선을 되살리지 않음
            t = sheet(pg.export_to('xlsx', path=dest / 'b.xlsx').read_bytes()); self.assertIn('가상 친구', t); self.assertNotIn('가상 원수', t)
            t = sheet(pg.export_to('xlsx', True, False, path=dest / 'c.xlsx').read_bytes()); self.assertIn('가상 비밀연인', t)   # 포함 선택·필터 무시
            pg.f_type.setCurrentIndex(0)
            got = []
            def ex(dlg):
                self.assertFalse(dlg.secret.isChecked()); self.assertTrue(dlg.filtered.isChecked()); self.assertFalse(dlg.table.isEnabled())
                dlg.radios['pdf'].setChecked(True); self.assertTrue(dlg.table.isEnabled())
                dlg.adjustSize(); dlg.grab().save(os.path.join(out, 'relmap_export_dialog.png')); return QDialog.Accepted
            ui_relmap.MapExportDialog.exec = ex
            pg.export_to = lambda *a, **k: got.append(a)
            pg.export(); self.assertEqual(got, [('pdf', False, True, True)])
            mw.flush_all(); mw.close()
        finally:
            ui_relmap.MapExportDialog.exec = saved


if __name__ == '__main__':
    unittest.main()
