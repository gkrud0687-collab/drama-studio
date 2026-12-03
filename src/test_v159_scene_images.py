"""v1.59 씬 카드 등장인물 이미지(12-11 (12)(13))·씬 참고 이미지(12-11 (17)). 가상 데이터만."""
import os, struct, tempfile, unittest, zlib
from pathlib import Path
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
from app_store import StudioCatalog, FolderPassword


def png(w=8, h=6, color=(120, 150, 200)):
    """가상 PNG (외부 이미지 아님)."""
    raw = b''.join(b'\x00' + bytes(color) * w for _ in range(h))
    chunk = lambda t, d: struct.pack('>I', len(d)) + t + d + struct.pack('>I', zlib.crc32(t + d) & 0xffffffff)
    return b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 2, 0, 0, 0)) + chunk(b'IDAT', zlib.compress(raw)) + chunk(b'IEND', b'')


class Data(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(); FolderPassword.initialise(self.d, 'pw-synthetic'); self.r = StudioCatalog(self.d, 'pw-synthetic')
        self.wid = self.r.create('가상 씬 이미지', '웹드라마'); self.w = w = self.r.open(self.wid)
        self.e = w.add_episode('1회'); self.s = w.add_scene(self.e, 'S#1'); self.s2 = w.add_scene(self.e, 'S#2')

    def tearDown(self):
        try: self.w.close()
        except Exception: pass

    def test_add_hide_order_delete_limits(self):
        w = self.w
        a = w.add_scene_image(self.s, png(), '가상 장소'); b = w.add_scene_image(self.s, png(4, 4, (1, 2, 3)))
        self.assertEqual([x['id'] for x in w.scene_images(self.s)], [a, b]); self.assertEqual(w.scene_cover_map()[self.s][1], png())
        w.set_scene_image(a, hidden=True); self.assertEqual(w.scene_cover_map()[self.s][1], png(4, 4, (1, 2, 3)))     # 숨긴 이미지는 카드에 안 나옴
        w.set_scene_image(b, hidden=True); self.assertNotIn(self.s, w.scene_cover_map())                               # 모두 숨기면 영역 없음
        w.move_scene_image(b, -1); self.assertEqual([x['id'] for x in w.scene_images(self.s)], [b, a])
        for bad in (b'not png', b'GIF89a' + b'0' * 40):
            with self.assertRaises(ValueError): w.add_scene_image(self.s, bad)
        with self.assertRaises(ValueError): w.add_scene_image('0' * 32, png())
        with self.assertRaises(ValueError): w.set_scene_image(a, hidden='yes')
        for _ in range(8): w.add_scene_image(self.s2, png())
        w.add_scene_image(self.s2, png()); w.add_scene_image(self.s2, png())
        with self.assertRaises(ValueError): w.add_scene_image(self.s2, png())                                          # 씬당 10장
        with self.assertRaises(PermissionError): w.delete_scene_image(a)
        w.delete_scene_image(a, confirmed=True); self.assertEqual(len(w.scene_images(self.s)), 1)
        w.save(); w.close(); self.w = w = self.r.open(self.wid); self.assertEqual(w.scene_images(self.s)[0]['hidden'], True)
        self.assertNotIn(png(4, 4, (1, 2, 3)), (Path(self.d) / (self.wid + '.vault')).read_bytes())                  # 작품 파일 안에 암호화

    def test_duplicate_scene(self):
        w = self.w; w.add_scene_image(self.s, png(), '가상')
        n = w.duplicate_scene_into(self.s); self.assertEqual([x['title'] for x in w.scene_images(n)], ['가상'])
        self.assertNotEqual(w.scene_images(n)[0]['id'], w.scene_images(self.s)[0]['id'])
        m = w.duplicate_scene_into(self.s, info=False); self.assertEqual(w.scene_images(m), [])

    def test_no_network(self):
        import sceneimages
        src = Path(sceneimages.__file__).read_text(encoding='utf-8')
        for bad in ('socket', 'urllib', 'http', 'QtNetwork'): self.assertNotIn(bad, src)


try:
    import PySide6  # noqa
    HAVE_QT = True
except ImportError:
    HAVE_QT = False


@unittest.skipUnless(HAVE_QT, 'PySide6 not installed')
class Ui(unittest.TestCase):
    def test_cards(self):
        os.environ['DRAMA_STUDIO_SETTINGS_DIR'] = sdir = tempfile.mkdtemp()
        out = os.environ.get('DRAMA_SHOT_DIR') or tempfile.mkdtemp()
        import app_main, ui_sections, ui_charimages
        from device_settings import DeviceSettings
        from PySide6.QtWidgets import QMessageBox
        from PySide6.QtCore import Qt
        app = app_main.make_app(['x'])
        saved = (ui_charimages.pick_image, QMessageBox.question)
        d = tempfile.mkdtemp(); FolderPassword.initialise(d, 'pw-synthetic'); r = StudioCatalog(d, 'pw-synthetic')
        wid = r.create('가상 씬 카드', '웹드라마'); w = r.open(wid)
        a = w.add_character('가상 가람'); b = w.add_character('가상 가온'); c = w.add_character('가상 나래')
        w.set_main_image(a, png(30, 40, (200, 120, 120)))
        e = w.add_episode('1회'); s = w.add_scene(e, 'S#1. 가상 거리'); s2 = w.add_scene(e, 'S#2. 가상 카페')
        w.sync_scene(s, [{'kind': 'dialogue', 'body': '가상 대사', 'speaker': a}])
        w.update_scene_info(s, meta={'planned': [b, c], 'summary': '가상 요약'}); w.trash_character(c, confirmed=True)
        w.save(); w.close()
        st = DeviceSettings(); st.set('data_folder', d); st.set('last_work', wid)
        mw = app_main.MainWindow(r, st); mw.resize(1600, 1000); mw.show(); app.processEvents()
        try:
            mw.go('episodes'); p = mw.episodes; app.processEvents()
            item = next(p.sc_cards.item(i) for i in range(p.sc_cards.count()) if p.sc_cards.item(i).data(Qt.UserRole) == s)
            dd = item.data(ui_sections.DATA)
            self.assertEqual(dd['faces'], [(a, True), (b, False)])               # 실제 / 예정 구분, 휴지통 인물 제외
            self.assertIsNone(dd['image'])                                         # 미등록이면 영역 없음
            # 씬 참고 이미지 추가 → 카드 표시 → 숨김
            p.select('scene', s); self.assertTrue(p.img_add.isEnabled())
            ui_charimages.pick_image = lambda *a_, **k: png(64, 48, (90, 160, 110))
            p.add_scene_image(); self.assertEqual(p.f_imgs.count(), 1)
            item = next(p.sc_cards.item(i) for i in range(p.sc_cards.count()) if p.sc_cards.item(i).data(Qt.UserRole) == s)
            self.assertEqual(item.data(ui_sections.DATA)['image'][1], png(64, 48, (90, 160, 110)))
            app.processEvents(); mw.grab().save(os.path.join(out, 'scene_cards_images.png'))
            p.f_imgs.item(0).setCheckState(Qt.Unchecked)
            item = next(p.sc_cards.item(i) for i in range(p.sc_cards.count()) if p.sc_cards.item(i).data(Qt.UserRole) == s)
            self.assertIsNone(item.data(ui_sections.DATA)['image']); self.assertTrue(mw.work.scene_images(s)[0]['hidden'])
            QMessageBox.question = staticmethod(lambda *a_, **k: QMessageBox.Yes)
            p.f_imgs.setCurrentRow(0); p.del_scene_image(); self.assertEqual(mw.work.scene_images(s), [])
            p.select('episode', e); self.assertFalse(p.img_add.isEnabled())
            mw.flush_all(); mw.close(); st.save()
            self.assertNotIn('가상', (Path(sdir) / 'device.json').read_text(encoding='utf-8'))
        finally:
            ui_charimages.pick_image, QMessageBox.question = saved; mw.close()


if __name__ == '__main__':
    unittest.main()
