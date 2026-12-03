"""v1.45 작품 기본 정보·표지 (synthetic data only)."""
import os, struct, tempfile, unittest, zlib
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
from app_store import StudioCatalog
from covers import check_png
try:
    import PySide6  # noqa
    HAVE_QT = True
except ImportError:
    HAVE_QT = False


def tiny_png(w=2, h=3):
    def chunk(t, d): return struct.pack('>I', len(d)) + t + d + struct.pack('>I', zlib.crc32(t + d) & 0xffffffff)
    raw = b''.join(b'\x00' + b'\x80\x80\x80' * w for _ in range(h))
    return b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 2, 0, 0, 0)) + chunk(b'IDAT', zlib.compress(raw)) + chunk(b'IEND', b'')


class CoverStorage(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory(); self.r = StudioCatalog(self.t.name, 'pw-synthetic')
        self.id = self.r.create('가상 표지 작품', '숏드라마')

    def tearDown(self): self.t.cleanup()

    def test_auto_color_and_invalid(self):
        w = self.r.open(self.id)
        self.assertEqual(w.cover_mode(), 'auto:1')
        w.set_auto_cover('auto:3'); w.set_auto_cover('color:#A1B2C3')
        for bad in ('auto:4', 'color:red', 'http://x/y.png', 'C:\\a.png', 'image'):
            with self.assertRaises(ValueError): w.set_auto_cover(bad)
        with self.assertRaises(ValueError): w.update_info({'cover': 'file:///etc/passwd'})
        w.save(); w.close(); w = self.r.open(self.id)
        self.assertEqual(w.cover_mode(), 'color:#A1B2C3')
        self.assertEqual([h[2] for h in w.history()], ['cover', 'cover']); w.close()

    def test_image_encrypted_roundtrip_and_delete(self):
        png = tiny_png(); w = self.r.open(self.id)
        with self.assertRaises(ValueError): w.use_cover_image()
        for bad in (b'GIF89a' + b'0' * 40, b'', tiny_png(5000, 1)):
            with self.assertRaises(ValueError): w.set_cover_image(bad)
        w.set_cover_image(png); w.save(); w.close()
        raw = (self.r.root / (self.id + '.vault')).read_bytes()
        self.assertNotIn(png[8:40], raw, 'cover image must be stored encrypted')
        w = self.r.open(self.id); self.assertEqual(w.cover_png(), png); self.assertEqual(w.cover_mode(), 'image')
        w.set_auto_cover('auto:2'); self.assertEqual(w.cover_png(), png, 'switching to auto keeps image for later')
        w.use_cover_image(); self.assertEqual(w.cover_mode(), 'image')
        with self.assertRaises(PermissionError): w.delete_cover_image()
        w.delete_cover_image(confirmed=True); self.assertIsNone(w.cover_png()); self.assertEqual(w.cover_mode(), 'auto:1')
        w.save(); w.close()

    def test_listing_shows_12_5_items(self):
        w = self.r.open(self.id); e = w.add_episode('가상 1회'); w.add_character('가상인물')
        w.update_info({'introduction': '가상 소개', 'target_episodes': 8, 'author': '가상 작가'}); w.set_cover_image(tiny_png()); w.save(); w.close()
        rows, errors = self.r.listing(); self.assertEqual(errors, [])
        r = rows[0]
        self.assertEqual((r['episodes'], r['characters'], r['target_episodes'], r['introduction'], r['cover']), (1, 1, 8, '가상 소개', 'image'))
        self.assertTrue(r['cover_png'].startswith(b'\x89PNG'))
        self.assertNotIn('body', str(r.keys()))

    def test_png_checker(self):
        self.assertEqual(check_png(tiny_png(7, 9)), (7, 9))


@unittest.skipUnless(HAVE_QT, 'PySide6 not installed')
class WorkInfoUi(unittest.TestCase):
    def test_dialog_import_strip_and_home_gallery(self):
        os.environ['DRAMA_STUDIO_SETTINGS_DIR'] = tempfile.mkdtemp()
        out = os.environ.get('DRAMA_SHOT_DIR') or tempfile.mkdtemp()
        import app_main, core
        from PySide6.QtGui import QImage, QColor
        from PySide6.QtCore import QSize
        from app_store import FolderPassword
        from device_settings import DeviceSettings
        from ui_workinfo import WorkInfoDialog, import_cover_image, render_cover
        import ui_workinfo
        warnings = []; orig_warn = ui_workinfo.QMessageBox.warning
        ui_workinfo.QMessageBox.warning = staticmethod(lambda *a, **k: warnings.append(a[2]))   # modal box would block offscreen
        try:
            app = app_main.make_app(['x'])
            src = tempfile.mkdtemp()
            # a JPEG with EXIF-like comment text; re-encoded copy must not contain it, original untouched
            img = QImage(3000, 2000, QImage.Format_RGB32); img.fill(QColor('#B6BC9A'))
            img.setText('Comment', 'SECRET-LOCATION-37.5N'); jpg = os.path.join(src, '가상표지.jpg'); img.save(jpg, 'JPEG')
            with open(jpg, 'rb') as f: before = f.read()
            data = import_cover_image(jpg)
            with open(jpg, 'rb') as f: self.assertEqual(f.read(), before, 'original file unchanged')
            self.assertFalse(b'SECRET-LOCATION' in data, 'metadata leaked into stored copy'); self.assertFalse(b'tEXt' in data or b'iTXt' in data or b'eXIf' in data); self.assertLessEqual(max(check_png(data)), 1600)
            bad = os.path.join(src, 'x.png')
            with open(bad, 'wb') as f: f.write(b'not an image')
            with self.assertRaises(ValueError): import_cover_image(bad)
            # broken user image falls back to auto cover
            self.assertFalse(render_cover({'title': 't', 'cover': 'image'}, b'junk', QSize(60, 90)).isNull())

            data_dir = tempfile.mkdtemp(); PW = 'synthetic-pw-info'
            FolderPassword.initialise(data_dir, PW); st = StudioCatalog(data_dir, PW)
            a = st.create('가상 작품 가', '일반 방송 드라마'); b = st.create('가상 작품 나', '영화 시나리오'); c = st.create('가상 작품 다', '웹드라마')
            settings = DeviceSettings(); settings.set('data_folder', data_dir)
            mw = app_main.MainWindow(st, settings); mw.resize(1920, 1080); mw.show(); app.processEvents()
            # edit a work that is NOT open: dialog -> save to vault
            w = st.open(a)
            d = WorkInfoDialog(mw, w)
            d.w['subtitle'].setText('가상 부제'); d.w['tags'].setText('가상, 시험 ,  태그'); d.w['target_episodes'].setValue(16); d.w['episode_runtime'].setValue(60)
            self.assertEqual(d.w['total_runtime'].value(), 960)
            d.new_png = data; d.cover = 'image'; d.apply(); self.assertEqual(warnings, []); self.assertEqual(d.result(), 1)
            w.save(); w.close(); w = st.open(a)
            i = w.info()
            self.assertEqual((i['subtitle'], i['tags'], i['total_runtime'], i['cover']), ('가상 부제', ['가상', '시험', '태그'], 960, 'image'))
            # cancel changes nothing
            d = WorkInfoDialog(mw, w); d.w['subtitle'].setText('바뀌면 안 됨'); d.reject(); self.assertEqual(w.info()['subtitle'], '가상 부제')
            # empty title refused
            d = WorkInfoDialog(mw, w); d.w['title'].setText('  '); d.apply(); self.assertNotEqual(d.result(), 1); self.assertEqual(len(warnings), 1)
            w.close()
            # movie hides runtime fields and keeps values
            w = st.open(b); d = WorkInfoDialog(mw, w); self.assertFalse(d.w['target_episodes'].isEnabled()); w.close()
            mw.go('home'); app.processEvents()
            home = mw.home
            self.assertEqual(home.works.count(), 3)
            home.works.setCurrentRow(next(r for r in range(3) if home.works.item(r).data(0x0100) == a)); app.processEvents()
            self.assertIn('회차: 현재 0개 / 전체 목표 16', home.detail_text.text())
            home.toggle_favorite(); self.assertTrue(home._rows[a]['favorite'])
            mw.grab().save(os.path.join(out, 'home_gallery.png'))
            home.view_mode.setCurrentIndex(home.view_mode.findData('list')); app.processEvents(); self.assertEqual(settings.get('home_view'), 'list')
            mw.grab().save(os.path.join(out, 'home_list.png'))
            mw.close()
        finally:
            ui_workinfo.QMessageBox.warning = orig_warn
            core.STRICT = False


if __name__ == '__main__':
    unittest.main()
