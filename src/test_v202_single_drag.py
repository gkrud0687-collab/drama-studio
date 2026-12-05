"""v2.02 단막·영화 작품은 단일 원고 컨테이너('본편')로 시작(06), 시작 화면 카드 끌어서 순서 바꾸기(12-4). 가상 데이터만."""
import os, tempfile, unittest
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
from app_store import StudioCatalog, FolderPassword
import newwork


class Data(unittest.TestCase):
    def test_single_container(self):
        d = tempfile.mkdtemp(); FolderPassword.initialise(d, 'pw-synthetic'); r = StudioCatalog(d, 'pw-synthetic')
        for kind, want in (('단막극', ['본편']), ('영화 시나리오', ['본편']), ('웹드라마', []), ('일반 방송 드라마', [])):
            w = r.open(newwork.create_work(r, '가상 ' + kind, kind))
            try: self.assertEqual([e['title'] for e in w.episodes()], want, kind)
            finally: w.close()
        w = r.open(newwork.create_work(r, '가상 단막 둘', '단막극', episodes=3))              # 작가가 회차 수를 정하면 그대로
        try: self.assertEqual([e['title'] for e in w.episodes()], ['1회', '2회', '3회']); w.add_episode('후일담'); self.assertEqual(len(w.episodes()), 4)   # 필요하면 회차 추가
        finally: w.close()


try:
    import PySide6  # noqa
    HAVE_QT = True
except ImportError:
    HAVE_QT = False


@unittest.skipUnless(HAVE_QT, 'PySide6 not installed')
class Ui(unittest.TestCase):
    def test_card_drag(self):
        os.environ['DRAMA_STUDIO_SETTINGS_DIR'] = tempfile.mkdtemp()
        import app_main, dashboard
        from device_settings import DeviceSettings
        from PySide6.QtWidgets import QDialog, QAbstractItemView
        from PySide6.QtCore import QTimer
        app = app_main.make_app(['x'])
        d = tempfile.mkdtemp(); FolderPassword.initialise(d, 'pw-synthetic'); r = StudioCatalog(d, 'pw-synthetic')
        st = DeviceSettings(); st.set('data_folder', d)
        mw = app_main.MainWindow(r, st); mw.show(); app.processEvents(); hp = mw.home
        orig = QDialog.exec; t = self
        def fake(_dlg):
            hp_, lst, move = hp._card_dialog
            t.assertEqual(lst.dragDropMode(), QAbstractItemView.InternalMove)
            top = len(dashboard.TOP_KEYS)
            it = lst.takeItem(lst.count() - 1); lst.insertItem(0, it)        # 맨 아래 카드를 맨 위로 끌어다 놓은 것처럼
            hp._card_keep_top(); app.processEvents()
            keys = [lst.item(i).data(0x0100) for i in range(lst.count())]
            t.assertEqual(keys[:top], list(dashboard.TOP_KEYS)); t.assertEqual(sorted(keys), sorted(dashboard.TOP_KEYS + dashboard.CARD_KEYS))
            t.assertEqual(keys[top], dashboard.clean_order(None)[-1])           # 끌어온 카드는 고정 카드 바로 아래
            return QDialog.Accepted
        QDialog.exec = fake
        try:
            hp.card_settings()
            self.assertEqual(hp.card_order()[0], dashboard.clean_order(None)[-1])
        finally:
            QDialog.exec = orig; mw.close()


if __name__ == '__main__':
    unittest.main()
