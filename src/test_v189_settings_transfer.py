"""v1.89 다른 PC로 화면 설정 옮기기(2-8 '양식/설정 복원'): 작품 ID·창 위치·데이터 폴더·동기화 정보 제외, 가져오기 전 검사(형식·크기·값),
이전 설정 따로 보관, 작품·원고 불변. 대본 양식은 작품 파일 안(백업·동기화로 이동). 가상 데이터만."""
import json, os, tempfile, unittest
from pathlib import Path
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
from device_settings import DeviceSettings


class Data(unittest.TestCase):
    def test_roundtrip(self):
        a = DeviceSettings(tempfile.mkdtemp()); b = DeviceSettings(tempfile.mkdtemp())
        a.set('theme', b.get('theme')); a.set('editor_font_pt', 18); a.set('relmap_grid', 40); a.set('data_folder', '/가상/폴더')
        a.set('last_work', 'a' * 32); a.set('window_geom', [1, 2, 3, 4]); a.set('sync_enabled', True); a.set('shortcuts', {'find': 'Ctrl+K'})
        raw = a.export_portable(); d = json.loads(raw)
        for k in DeviceSettings.NOT_PORTABLE: self.assertNotIn(k, d['values'])
        self.assertNotIn(b'a' * 32, raw)
        vals, changed = b.inspect_portable(raw)
        self.assertEqual(set(changed), {'editor_font_pt', 'relmap_grid', 'shortcuts'})
        b.save(); before = b.path.read_bytes()
        self.assertTrue(b.apply_portable(vals)); self.assertEqual((b.get('editor_font_pt'), b.get('relmap_grid'), b.get('sync_enabled')), (18, 40, False))
        self.assertEqual((b.folder / 'device.before-import.json').read_bytes(), before)
        self.assertEqual(DeviceSettings(b.folder).get('editor_font_pt'), 18)

    def test_rejects(self):
        b = DeviceSettings(tempfile.mkdtemp())
        for raw in (b'x' * 1_000_001, b'not json', json.dumps({'format': 'other', 'version': 1, 'values': {}}).encode(), json.dumps([1]).encode()):
            with self.assertRaises(ValueError): b.inspect_portable(raw)
        bad = json.dumps({'format': 'drama-studio-settings', 'version': 1, 'values': {'relmap_grid': 33, 'editor_font_pt': 'x', 'zzz': 1, 'data_folder': '/x', 'theme_strong': False}}).encode()
        vals, changed = b.inspect_portable(bad)
        self.assertEqual(vals, {'theme_strong': False}); self.assertEqual(changed, ['theme_strong'])


try:
    import PySide6  # noqa
    HAVE_QT = True
except ImportError:
    HAVE_QT = False


@unittest.skipUnless(HAVE_QT, 'PySide6 not installed')
class Ui(unittest.TestCase):
    def test_buttons(self):
        os.environ['DRAMA_STUDIO_SETTINGS_DIR'] = sdir = tempfile.mkdtemp()
        import app_main
        from app_store import StudioCatalog, FolderPassword
        from PySide6.QtWidgets import QMessageBox
        app = app_main.make_app(['x'])
        d = tempfile.mkdtemp(); FolderPassword.initialise(d, 'pw-synthetic'); r = StudioCatalog(d, 'pw-synthetic'); wid = r.create('가상 설정', '웹드라마')
        st = DeviceSettings(); st.set('data_folder', d)
        mw = app_main.MainWindow(r, st); mw.resize(1400, 900); mw.show(); app.processEvents()
        saved = (QMessageBox.question, QMessageBox.warning, QMessageBox.information)
        try:
            f = Path(tempfile.mkdtemp()) / '설정.json'; self.assertTrue(mw.settings_page.export_settings(str(f)))
            other = DeviceSettings(tempfile.mkdtemp()); other.set('editor_font_pt', 21); other.set('toast_seconds', 9)
            g = Path(tempfile.mkdtemp()) / '다른 설정.json'; g.write_bytes(other.export_portable())
            QMessageBox.question = lambda *a, **k: QMessageBox.No; self.assertFalse(mw.settings_page.import_settings(str(g))); self.assertEqual(st.get('editor_font_pt'), 13)
            QMessageBox.question = lambda *a, **k: QMessageBox.Yes; self.assertTrue(mw.settings_page.import_settings(str(g)))
            self.assertEqual((st.get('editor_font_pt'), st.get('toast_seconds'), st.get('data_folder')), (21, 9, d))
            warned = []; QMessageBox.warning = lambda *a, **k: warned.append(a[2])
            bad = Path(tempfile.mkdtemp()) / 'x.json'; bad.write_text('{}', encoding='utf-8'); self.assertFalse(mw.settings_page.import_settings(str(bad))); self.assertTrue(warned)
            self.assertEqual([x['id'] for x in r.listing()[0]], [wid])
            mw.close(); self.assertNotIn('가상', (Path(sdir) / 'device.json').read_text(encoding='utf-8'))
        finally:
            QMessageBox.question, QMessageBox.warning, QMessageBox.information = saved


if __name__ == '__main__':
    unittest.main()
