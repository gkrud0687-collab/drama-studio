"""v2.00 설정 자료 참고 이미지 (07 장소 참고 이미지, 12-12 표시 정책 (13) 등록 시 표시 (14) 클릭 시 원본 확대 (15) 미등록 이미지 영역 숨김). 가상 데이터만."""
import os, tempfile, unittest
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
from app_store import StudioCatalog, FolderPassword
from test_v159_scene_images import png


class Data(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(); FolderPassword.initialise(self.d, 'pw-synthetic'); self.r = StudioCatalog(self.d, 'pw-synthetic')
        self.wid = self.r.create('가상 자료 이미지', '웹드라마'); self.w = self.r.open(self.wid)
        self.m = self.w.add_material('장소', '가상 옥상', '바람 부는 곳'); self.m2 = self.w.add_material('장소', '가상 골목')

    def tearDown(self):
        try: self.w.close()
        except Exception: pass

    def test_add_hide_order_delete_limits(self):
        w = self.w
        self.assertEqual(w.material_images(self.m), []); self.assertEqual(w.material_cover_map(), {})          # (15) 미등록이면 카드 그림 없음
        a = w.add_material_image(self.m, png(), '가상 전경'); b = w.add_material_image(self.m, png(4, 4, (1, 2, 3)))
        self.assertEqual([x['id'] for x in w.material_images(self.m)], [a, b]); self.assertEqual(w.material_cover_map()[self.m][1], png())
        self.assertEqual(w.material_image_png(b), png(4, 4, (1, 2, 3)))
        w.set_material_image(a, hidden=True); self.assertEqual(w.material_cover_map()[self.m][1], png(4, 4, (1, 2, 3)))
        w.set_material_image(b, hidden=True); self.assertNotIn(self.m, w.material_cover_map())
        w.move_material_image(b, -1); self.assertEqual([x['id'] for x in w.material_images(self.m)], [b, a])
        for bad in (b'', b'not png', png()[:20]):
            with self.assertRaises(ValueError): w.add_material_image(self.m, bad)
        with self.assertRaises(ValueError): w.add_material_image('0' * 32, png())
        with self.assertRaises(PermissionError): w.delete_material_image(a)
        w.delete_material_image(a, confirmed=True); self.assertEqual([x['id'] for x in w.material_images(self.m)], [b])
        for _ in range(9): w.add_material_image(self.m2, png())
        w.add_material_image(self.m2, png())
        with self.assertRaises(ValueError): w.add_material_image(self.m2, png())                                  # 자료 하나 10장
        w.trash_material(self.m2, confirmed=True)
        with self.assertRaises(ValueError): w.add_material_image(self.m2, png())                                  # 휴지통 자료에는 추가 안 됨
        w.trash_material(self.m2, confirmed=True, deleted=False)
        dup = w.duplicate_material(self.m); self.assertEqual(len(w.material_images(dup)), 1)
        self.assertNotEqual(w.material_images(dup)[0]['id'], b)

    def test_saved_encrypted(self):
        w = self.w; w.add_material_image(self.m, png(), '가상 전경'); w.save(); w.close()
        w = self.w = self.r.open(self.wid)
        self.assertEqual(w.material_images(self.m, with_png=True)[0]['png'], png())
        n = 0
        for root, _d, files in os.walk(self.d):
            for f in files:
                with open(os.path.join(root, f), 'rb') as fh: self.assertNotIn(png(), fh.read()); n += 1        # 평문 PNG로 남지 않음
        self.assertGreater(n, 0)


try:
    import PySide6  # noqa
    HAVE_QT = True
except ImportError:
    HAVE_QT = False


@unittest.skipUnless(HAVE_QT, 'PySide6 not installed')
class Ui(unittest.TestCase):
    def test_editor_and_cards(self):
        os.environ['DRAMA_STUDIO_SETTINGS_DIR'] = tempfile.mkdtemp()
        import app_main, ui_planning, ui_charimages
        from device_settings import DeviceSettings
        from PySide6.QtWidgets import QMessageBox, QDialog
        app = app_main.make_app(['x'])
        d = tempfile.mkdtemp(); FolderPassword.initialise(d, 'pw-synthetic'); r = StudioCatalog(d, 'pw-synthetic')
        wid = r.create('가상 자료 그림', '웹드라마'); w = r.open(wid)
        m = w.add_material('장소', '가상 옥상', '바람 부는 곳'); m2 = w.add_material('장소', '가상 골목'); w.save(); w.close()
        st = DeviceSettings(); st.set('data_folder', d)
        viewed = []
        orig = (ui_planning.QMessageBox.question, ui_charimages.pick_image, ui_charimages.ImageViewer.exec)
        ui_planning.QMessageBox.question = staticmethod(lambda *a, **k: QMessageBox.Yes)
        ui_charimages.pick_image = lambda *a, **k: png(40, 30)
        ui_charimages.ImageViewer.exec = lambda self: viewed.append(self.windowTitle()) or QDialog.Accepted
        mw = app_main.MainWindow(r, st); mw.resize(1600, 1000); mw.show(); app.processEvents()
        shot = os.environ.get('DRAMA_SHOT_DIR')
        try:
            mw.open_work(wid, go_editor=False); mw.go('planning'); app.processEvents(); pg = mw.planning
            pg.card_mode.setCurrentIndex(pg.card_mode.findData('cards'))
            pg.select_material(m); app.processEvents(); ed = pg.editor
            self.assertTrue(ed.form.isRowVisible(ed.img_row)); self.assertFalse(ed.form.isRowVisible(ed.imgs))       # (15) 없으면 그림 칸 숨김
            self.assertFalse(ed.img_del.isVisibleTo(ed)); self.assertEqual(pg.cards.gridSize().height(), 96)
            self.assertTrue(all(pg.cards.item(i).icon().isNull() for i in range(pg.cards.count())))
            ed.add_image(); app.processEvents()
            self.assertEqual(len(mw.work.material_images(m)), 1); self.assertTrue(ed.form.isRowVisible(ed.imgs))       # (13) 등록하면 표시
            self.assertGreater(pg.cards.gridSize().height(), 96)
            icons = {pg.cards.item(i).data(0x0100): not pg.cards.item(i).icon().isNull() for i in range(pg.cards.count())}
            self.assertEqual(icons, {m: True, m2: False})
            ed.view_image(ed.imgs.item(0)); self.assertEqual(len(viewed), 1)                                       # (14) 누르면 원본 보기
            card = next(pg.cards.item(i) for i in range(pg.cards.count()) if pg.cards.item(i).data(0x0100) == m)
            pg.view_card_image(card); self.assertEqual(len(viewed), 2)
            if shot: mw.grab().save(os.path.join(shot, 'v200_material_images.png'))
            ed.imgs.setCurrentRow(0); ed.toggle_image(); self.assertTrue(mw.work.material_images(m)[0]['hidden'])
            self.assertIn('숨김', ed.imgs.item(0).text()); self.assertEqual(pg.cards.gridSize().height(), 96)           # 카드에서 숨기면 그림 칸도 없음
            ed.imgs.setCurrentRow(0); ed.delete_image(); self.assertEqual(mw.work.material_images(m), []); self.assertFalse(ed.form.isRowVisible(ed.imgs))
        finally:
            ui_planning.QMessageBox.question, ui_charimages.pick_image, ui_charimages.ImageViewer.exec = orig
            mw.close()


if __name__ == '__main__':
    unittest.main()
