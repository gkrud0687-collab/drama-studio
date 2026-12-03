"""v1.53 등장인물 이미지 화면 (synthetic data only, 시험 중 프로그램이 직접 그린 가상 이미지만 사용)."""
import json, os, tempfile, unittest
from pathlib import Path
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
try:
    import PySide6  # noqa
    HAVE_QT = True
except ImportError:
    HAVE_QT = False


@unittest.skipUnless(HAVE_QT, 'PySide6 not installed')
class CharImagesUi(unittest.TestCase):
    def test_images_everywhere(self):
        os.environ['DRAMA_STUDIO_SETTINGS_DIR'] = tempfile.mkdtemp()
        out = os.environ.get('DRAMA_SHOT_DIR') or tempfile.mkdtemp()
        import app_main, ui_charimages
        from app_store import FolderPassword, StudioCatalog
        from device_settings import DeviceSettings
        from PySide6.QtWidgets import QMessageBox, QFileDialog, QDialog
        from PySide6.QtGui import QImage, QColor, QPainter
        from PySide6.QtCore import Qt, QSize
        app = app_main.make_app(['x'])
        src = Path(tempfile.mkdtemp())
        def make(name, color, w=300, h=420, fmt='JPG'):
            img = QImage(w, h, QImage.Format_RGB32); img.fill(QColor(color)); p = QPainter(img); p.fillRect(40, 40, w - 80, h // 3, QColor('#FFFFFF')); p.end()
            img.setText('Description', '가상 메타데이터 위치 37.5'); path = src / name; img.save(str(path), fmt); return path
        a, b = make('가상_대표.jpg', '#8CA6C5'), make('가상_참고.png', '#C58F82', 500, 300, 'PNG')
        a_bytes = a.read_bytes()
        picks = []
        saved = {(QFileDialog, 'getOpenFileName'): QFileDialog.getOpenFileName, (QMessageBox, 'question'): QMessageBox.question,
                 (ui_charimages.RefEditDialog, 'exec'): ui_charimages.RefEditDialog.exec, (ui_charimages.ImageViewer, 'exec'): ui_charimages.ImageViewer.exec}
        QFileDialog.getOpenFileName = staticmethod(lambda *a, **k: (str(picks.pop(0)), ''))
        QMessageBox.question = staticmethod(lambda *a, **k: QMessageBox.Yes)
        def ref_exec(d): d.cat.setCurrentText('의상'); d.title.setText('가상 의상 참고'); return QDialog.Accepted
        ui_charimages.RefEditDialog.exec = ref_exec
        viewed = []; ui_charimages.ImageViewer.exec = lambda d: viewed.append(d.windowTitle()) or 0
        try:
            data = tempfile.mkdtemp(); FolderPassword.initialise(data, 'pw-synthetic'); r = StudioCatalog(data, 'pw-synthetic')
            wid = r.create('가상 이미지 작품', '웹드라마'); w = r.open(wid)
            c1 = w.add_character('가상인물 가람'); c2 = w.add_character('가상인물 가온'); e = w.add_episode('1회'); s = w.add_scene(e, 'S#1')
            m = w.add_rel_map('가상 관계도'); w.add_node(m, c1, 0, 0, style='polaroid')
            w.save(); w.close()
            settings = DeviceSettings(); settings.set('data_folder', data); settings.set('char_display', 'list'); settings.set('char_group', 'none')
            mw = app_main.MainWindow(r, settings); mw.resize(1600, 1000); mw.show(); app.processEvents()
            mw.open_work(wid, go_editor=False); mw.go('characters'); app.processEvents(); pg = mw.characters
            pg.list.setCurrentRow(0); app.processEvents(); cid = pg.cid
            self.assertEqual(pg.photo_btn.text(), '대표 이미지 등록…'); self.assertFalse(pg.photo_del.isEnabled(), '미등록 → 실루엣')
            ph_icon = pg.list.item(0).icon().pixmap(64, 85).toImage()
            picks.append(a); pg.pick_photo(); app.processEvents()
            stored = mw.work.main_image(cid); self.assertTrue(stored.startswith(b'\x89PNG'))
            img = QImage(); img.loadFromData(stored); self.assertEqual(img.textKeys(), [], '메타데이터 제거')
            self.assertNotIn('가상 메타데이터'.encode(), stored); self.assertEqual(a.read_bytes(), a_bytes, '원본 파일 그대로')
            self.assertEqual(pg.photo_btn.text(), '대표 이미지 바꾸기…'); self.assertNotEqual(pg.list.item(0).icon().pixmap(64, 85).toImage(), ph_icon)
            pg.view_photo(); self.assertTrue(viewed, '클릭 확대 원본 보기')
            # 목록 크기·비율 설정 (기기별 저장)
            pg.thumb.setCurrentIndex(pg.thumb.findData('large')); pg.ratio.setCurrentIndex(pg.ratio.findData('1:1'))
            self.assertEqual((settings.get('char_thumb_size'), settings.get('char_image_ratio')), ('large', '1:1')); self.assertEqual(pg.list.iconSize(), QSize(96, 96))
            pg.ratio.setCurrentIndex(pg.ratio.findData('3:4')); pg.thumb.setCurrentIndex(pg.thumb.findData('medium'))
            # 참고 이미지
            pg.tabs.setCurrentWidget(pg.refs); picks.append(b); pg.refs.add(); self.assertEqual([x['title'] for x in mw.work.ref_images(cid)], ['가상 의상 참고'])
            self.assertEqual(mw.work.ref_images(cid)[0]['category'], '의상'); pg.refs.list.setCurrentRow(0); pg.refs.view(); self.assertEqual(len(viewed), 2)
            mw.grab().save(os.path.join(out, 'characters_images.png'))
            pg.refs.list.setCurrentRow(0); pg.refs.delete(); self.assertEqual(mw.work.ref_images(cid), [])
            # 깨진 파일은 거부
            bad = src / '가상_깨짐.png'; bad.write_bytes(b'not an image'); picks.append(bad)
            warned = []; orig_w = QMessageBox.warning; QMessageBox.warning = staticmethod(lambda *a, **k: warned.append(a[2]))
            try: pg.list.setCurrentRow(1); pg.pick_photo()
            finally: QMessageBox.warning = orig_w
            self.assertTrue(warned); self.assertIsNone(mw.work.main_image(pg.cid))
            # 자동완성·참고 패널에 대표 이미지
            icon_a = mw.char_icon(cid).pixmap(28, 37).toImage(); icon_b = mw.char_icon(pg.cid).pixmap(28, 37).toImage()
            self.assertNotEqual(icon_a, icon_b, '등록 인물과 미등록(실루엣) 아이콘이 다름')
            mw.editor.load_scene(s); ed = mw.editor.editor
            ed.popup.set_candidates([{'id': cid, 'name': '가상인물 가람', 'role': '주연'}], ed.candidate_icon)
            self.assertEqual(ed.popup.item(0).icon().pixmap(28, 37).toImage(), icon_a)
            mw.refresh_reference(); self.assertFalse(mw.ref_chars.item(0).icon().isNull())
            # 관계도 노드
            mw.go('relations'); app.processEvents(); rp = mw.relations
            rp.maps.setCurrentIndex(rp.maps.findData(m)); rp.load_map(); node = rp.nodes[cid]
            self.assertEqual((node.photo.width(), node.photo.height()), (img.width(), img.height()), '관계도 노드에 대표 이미지')
            rp.view.fitInView(rp.scene.itemsBoundingRect().adjusted(-200, -200, 200, 200), Qt.KeepAspectRatio); app.processEvents()
            mw.grab().save(os.path.join(out, 'relmap_photo.png'))
            # 복제 시 이미지 포함, 기기 설정에 이미지·글자 없음
            import ui_charlife; from PySide6.QtWidgets import QDialog                                              # v1.71부터 복제는 선택 창을 거침
            saved[(ui_charlife.DuplicateCharDialog, 'exec')] = ui_charlife.DuplicateCharDialog.exec; ui_charlife.DuplicateCharDialog.exec = lambda dlg: QDialog.Accepted
            mw.go('characters'); pg.list.setCurrentRow(0); pg.dup(); self.assertIsNotNone(mw.work.main_image(pg.cid))
            settings.save(); dev = (Path(os.environ['DRAMA_STUDIO_SETTINGS_DIR']) / 'device.json').read_text(encoding='utf-8'); self.assertNotIn('가상', dev)
            mw.flush_all(); self.assertNotIn(b'IHDR', r.path(wid).read_bytes(), '작품 파일 안 이미지도 암호화')
        finally:
            for (c, n), v in saved.items(): setattr(c, n, v)


if __name__ == '__main__':
    unittest.main()
