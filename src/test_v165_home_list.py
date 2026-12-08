"""v1.65 시작 화면·작품 목록(2-1·2-3): 책장형/카드형/목록형·크기 기억, 표시 항목 선택, 최근 작품(개수·숨기기·기록 지우기),
마지막 작품(작업 위치·이어서 집필), 빠른 메뉴(백업·저장 폴더 열기), 손상 표지 대체. 가상 데이터만."""
import os, tempfile, unittest
from pathlib import Path
from unittest import mock
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
from app_store import StudioCatalog, FolderPassword

try:
    import PySide6  # noqa
    HAVE_QT = True
except ImportError:
    HAVE_QT = False


@unittest.skipUnless(HAVE_QT, 'PySide6 not installed')
class Home(unittest.TestCase):
    def test_home(self):
        os.environ['DRAMA_STUDIO_SETTINGS_DIR'] = sdir = tempfile.mkdtemp()
        out = os.environ.get('DRAMA_SHOT_DIR') or tempfile.mkdtemp()
        import app_main, ui_pages
        from device_settings import DeviceSettings
        from PySide6.QtWidgets import QMessageBox
        from PySide6.QtCore import Qt
        app = app_main.make_app(['x'])
        saved = (QMessageBox.question, QMessageBox.information); msgs = []
        QMessageBox.question = staticmethod(lambda *a, **k: QMessageBox.Yes)
        QMessageBox.information = staticmethod(lambda *a, **k: msgs.append(a[2]) or QMessageBox.Ok)
        try:
            d = tempfile.mkdtemp(); FolderPassword.initialise(d, 'pw-synthetic'); r = StudioCatalog(d, 'pw-synthetic')
            ids = [r.create(f'가상 작품 {i}', '웹드라마') for i in range(8)]
            w = r.open(ids[0]); w.update_info({'tags': ['가상키워드'], 'author': '가상 작가'}); e = w.add_episode('1회'); s = w.add_scene(e, 'S#1 가상 장면')
            w.sync_scene(s, [{'kind': 'action', 'body': '본문은 홈에 나오면 안 되는 가상 문장'}]); w.save(); w.close()
            st = DeviceSettings(); st.set('data_folder', d)
            self.assertEqual((st.get('home_view'), st.get('home_size'), st.get('home_recent_count')), ('bookshelf', 'medium', 6))   # v2.0 책장(그림) 기본
            mw = app_main.MainWindow(r, st); mw.resize(1600, 1100); mw.show(); app.processEvents()
            hp = mw.home; hp.refresh()
            # 보기 방식·크기 기억
            self.assertEqual(hp.works.iconSize().width(), 80)
            hp.size_mode.setCurrentIndex(hp.size_mode.findData('large')); self.assertEqual(hp.works.iconSize().width(), 100); self.assertEqual(st.get('home_size'), 'large')
            hp.view_mode.setCurrentIndex(hp.view_mode.findData('gallery')); self.assertEqual(hp.works.iconSize().width(), 150)
            hp.view_mode.setCurrentIndex(hp.view_mode.findData('list')); self.assertEqual(st.get('home_view'), 'list')
            # 표시 항목 선택
            txt = lambda wid: next(hp.works.item(i).text() for i in range(hp.works.count()) if hp.works.item(i).data(Qt.UserRole) == wid)
            self.assertIn('웹드라마', txt(ids[0])); self.assertNotIn('가상키워드', txt(ids[0]))
            hp.set_field('home_fields', 'tags', True); hp.set_field('home_fields', 'author', True); hp.set_field('home_fields', 'type', False)
            self.assertIn('#가상키워드', txt(ids[0])); self.assertIn('가상 작가', txt(ids[0])); self.assertNotIn('웹드라마', txt(ids[0]))
            self.assertEqual(st.get('home_fields'), ['genre', 'status', 'modified', 'author', 'tags'])         # 정해진 순서로
            hp.view_mode.setCurrentIndex(hp.view_mode.findData('shelf')); self.assertNotIn('가상키워드', txt(ids[0]))     # 책장형은 따로
            hp.set_field('shelf_fields', 'status', True); self.assertIn('기획 중', txt(ids[0]))
            # 원고 본문 노출 금지
            for i in range(hp.works.count()): self.assertNotIn('본문은 홈에', hp.works.item(i).text())
            # 최근 작품: 기본 6개, 개수 변경, 숨기기, 기록 지우기
            self.assertEqual(hp.recent.count(), 6)
            hp.recent_n.setCurrentIndex(hp.recent_n.findData(3)); self.assertEqual(hp.recent.count(), 3); self.assertEqual(st.get('home_recent_count'), 3)
            first = hp.recent.item(0).data(Qt.UserRole); hp.hide_recent(first)
            self.assertNotIn(first, [hp.recent.item(i).data(Qt.UserRole) for i in range(hp.recent.count())])
            hp.clear_recent(); self.assertIsNone(hp.recent.item(0).data(Qt.UserRole))
            self.assertEqual(len(r.search_index()[0]), 8)                                                    # 기록 삭제는 작품에 영향 없음
            # 마지막 작품·이어서 집필 (작업 위치 표시, 본문 없음)
            mw.open_work(ids[0]); mw.go('home'); hp.refresh()
            self.assertIn('가상 작품 0', hp.last_text.text()); self.assertIn('S#1 가상 장면', hp.last_text.text()); self.assertNotIn('본문은 홈에', hp.last_text.text())
            self.assertEqual(hp.recent.item(0).data(Qt.UserRole), ids[0])                                    # 다시 작업하면 다시 나타남
            hp.continue_writing(); self.assertIs(mw.stack.currentWidget(), mw.pages['write'])
            # 빠른 메뉴: 백업(일괄)·저장 폴더 열기
            mw.go('home'); hp.refresh(); hp.works.clearSelection()
            for i in range(hp.works.count()):
                if hp.works.item(i).data(Qt.UserRole) in (ids[0], ids[1]): hp.works.item(i).setSelected(True)
            hp.backup_selected(); self.assertIn('2개 중 2개', msgs[-1])
            self.assertTrue(r.backups(ids[1])); self.assertTrue(any('manual' in n for n in r.backups(ids[0])))
            with mock.patch('PySide6.QtGui.QDesktopServices.openUrl') as op:
                hp.open_data_folder(); self.assertEqual(Path(op.call_args[0][0].toLocalFile()).resolve(), Path(d).resolve())
            # 카드 숨기기 목록에 새 카드
            self.assertIn('recent', dict(hp.HOME_CARDS)); self.assertIn('last', dict(hp.HOME_CARDS))
            hp.refresh(); app.processEvents(); mw.grab().save(os.path.join(out, 'home_shelf_recent.png'))
            # 손상 표지 자동 대체
            with mock.patch('ui_workinfo.render_cover', side_effect=[ValueError('손상')] + [__import__('ui_workinfo').QPixmap(10, 10)] * 50):
                hp.fill()
            self.assertGreater(hp.works.count(), 0)
            mw.flush_all(); mw.close(); st.save()
            text = (Path(sdir) / 'device.json').read_text(encoding='utf-8')
            self.assertNotIn('가상', text)
        finally:
            QMessageBox.question, QMessageBox.information = saved


if __name__ == '__main__':
    unittest.main()
