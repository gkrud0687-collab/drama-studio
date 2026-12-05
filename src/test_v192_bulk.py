"""v1.92 대량 작업 진행률·취소(2-7·2-9): 몇 번째/전체 표시, 취소하면 지금 항목을 마친 뒤 멈춤, 처리한 것·남은 것·실패를 따로 알림.
작품 하나가 반쯤 바뀐 채로 남지 않음. 가상 데이터만."""
import os, tempfile, unittest
from unittest import mock
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

try:
    import PySide6  # noqa
    HAVE_QT = True
except ImportError:
    HAVE_QT = False


@unittest.skipUnless(HAVE_QT, 'PySide6 not installed')
class Bulk(unittest.TestCase):
    def setUp(self):
        os.environ['DRAMA_STUDIO_SETTINGS_DIR'] = tempfile.mkdtemp()
        import app_main
        self.app = app_main.make_app(['x'])

    def test_run_and_cancel(self):
        import ui_bulk
        seen = []
        def fn(x):
            seen.append(x)
            if x == 'b': ui_bulk.active.cancel()
            if x == 'a': raise ui_bulk.Skip('가상 이유')
        res = ui_bulk.run(None, '가상 작업', ['a', 'b', 'c', 'd'], fn)
        self.assertEqual(seen, ['a', 'b']); self.assertEqual(res, {'done': 1, 'failed': [('a', '가상 이유')], 'cancelled': 2})
        self.assertIsNone(ui_bulk.active)
        msg = ui_bulk.summary(res, '백업'); self.assertIn('4개 중 1개', msg); self.assertIn('2개는 손대지 않았습니다', msg); self.assertIn('가상 이유', msg)
        res = ui_bulk.run(None, '가상 작업', ['x'], lambda x: 1 / 0)          # 하나면 진행 창 없이
        self.assertEqual(res, {'done': 0, 'failed': [('x', '처리하지 못함')], 'cancelled': 0})

    def test_home_batch_cancel(self):
        import app_main, ui_bulk
        from app_store import StudioCatalog, FolderPassword
        from device_settings import DeviceSettings
        from PySide6.QtWidgets import QMessageBox
        d = tempfile.mkdtemp(); FolderPassword.initialise(d, 'pw-synthetic'); r = StudioCatalog(d, 'pw-synthetic')
        ids = [r.create(f'가상 대량 {i}', '웹드라마') for i in range(4)]
        st = DeviceSettings(); st.set('data_folder', d)
        mw = app_main.MainWindow(r, st); mw.show(); hp = mw.home; msgs = []
        saved = QMessageBox.information
        QMessageBox.information = lambda *a, **k: msgs.append(a[2])
        try:
            calls = []
            def fav(w):
                calls.append(w.id); w.set_favorite(True)
                if len(calls) == 2: ui_bulk.active.cancel()
            with mock.patch.object(hp, 'selected_ids', return_value=ids):
                hp.batch('즐겨찾기', fav)
            self.assertIn('4개 중 2개', msgs[-1]); self.assertIn('2개는 손대지 않았습니다', msgs[-1])
            favs = []
            for i in ids:
                w = r.open(i); favs.append(w.flags()['favorite']); w.close()
            self.assertEqual(favs, [True, True, False, False])
            with mock.patch.object(hp, 'selected_ids', return_value=ids[:3]):
                hp.backup_selected()
            self.assertIn('3개 중 3개를 백업', msgs[-1])
        finally:
            QMessageBox.information = saved; mw.close()


if __name__ == '__main__':
    unittest.main()
