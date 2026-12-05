"""v1.90 동시 수정 경고(2-9 '화면별 충돌 방지'): 같은 작품을 두 창에서 열면 알림, 다른 곳이 먼저 저장하면 덮어쓰지 않고
이 창 내용을 충돌 사본(새 작품)으로 따로 저장. 자동 병합 없음. 가상 데이터만."""
import os, tempfile, unittest
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
from app_store import StudioCatalog, FolderPassword
import openmark

PW = 'pw-synthetic'


def catalog():
    d = tempfile.mkdtemp(); FolderPassword.initialise(d, PW); return d, StudioCatalog(d, PW)


class Data(unittest.TestCase):
    def test_open_mark(self):
        d, r = catalog(); wid = r.create('가상 동시', '웹드라마')
        a = openmark.OpenMark(r, wid); b = openmark.OpenMark(StudioCatalog(d, PW), wid)
        self.assertTrue(a.acquire()); self.assertTrue(a.acquire())
        self.assertFalse(b.acquire())
        a.release(); self.assertTrue(b.acquire()); b.release()
        self.assertEqual(a.path.read_bytes(), b'')          # 제목·원고·기기 정보 없음
        with self.assertRaises(ValueError): openmark.OpenMark(r, '../x')

    def test_stale_and_copy(self):
        d, r = catalog(); wid = r.create('가상 원본', '웹드라마')
        w1 = r.open(wid); w2 = r.open(wid)
        try:
            w1.db.execute("UPDATE work SET title='가상 먼저'"); w1.save()
            w2.db.execute("UPDATE work SET title='가상 나중'")
            with self.assertRaises(RuntimeError) as cm: w2.save()
            self.assertTrue(openmark.is_stale(cm.exception)); self.assertFalse(openmark.is_stale(ValueError('stale revision')))
            new = openmark.save_conflict_copy(w2)
        finally:
            w1.close(); w2.close()
        self.assertNotEqual(new, wid)
        o = r.open(wid); c = r.open(new)
        try:
            self.assertEqual(o.info()['title'], '가상 먼저')        # 먼저 저장된 원본은 그대로
            self.assertIn('가상 나중', c.info()['title']); self.assertIn('충돌 사본', c.info()['title'])
        finally:
            o.close(); c.close()


try:
    import PySide6  # noqa
    HAVE_QT = True
except ImportError:
    HAVE_QT = False


@unittest.skipUnless(HAVE_QT, 'PySide6 not installed')
class Ui(unittest.TestCase):
    def test_two_windows(self):
        os.environ['DRAMA_STUDIO_SETTINGS_DIR'] = tempfile.mkdtemp()
        import app_main
        from device_settings import DeviceSettings
        from PySide6.QtWidgets import QMessageBox
        app = app_main.make_app(['x'])
        d, r = catalog(); wid = r.create('가상 두 창', '웹드라마')
        st = DeviceSettings(); st.set('data_folder', d)
        m1 = app_main.MainWindow(r, st); m2 = app_main.MainWindow(StudioCatalog(d, PW), DeviceSettings(tempfile.mkdtemp()))
        saved = (QMessageBox.question, QMessageBox.warning)
        asked = []
        try:
            m1.open_work(wid); self.assertEqual(m1.work.id, wid)
            QMessageBox.question = lambda *a, **k: (asked.append(a[1]), QMessageBox.No)[1]
            m2.open_work(wid); self.assertIsNone(m2.work); self.assertEqual(asked, ['다른 창에서 열려 있음'])
            QMessageBox.question = lambda *a, **k: (asked.append(a[1]), QMessageBox.Yes)[1]
            m2.open_work(wid); self.assertEqual(m2.work.id, wid)
            m1.work.db.execute("UPDATE work SET title='가상 첫 창'"); m1.changed(); self.assertTrue(m1.flush_all())
            m2.work.db.execute("UPDATE work SET title='가상 둘째 창'"); m2.changed()
            QMessageBox.question = lambda *a, **k: (asked.append(a[1]), QMessageBox.Cancel)[1]
            self.assertFalse(m2.flush_all()); self.assertEqual(asked[-1], '다른 곳에서 먼저 저장됨')
            self.assertEqual(len(r.listing()[0]), 1)
            QMessageBox.question = lambda *a, **k: (asked.append(a[1]), QMessageBox.Save)[1]
            self.assertTrue(m2.flush_all())
            self.assertEqual(m2.work.info()['title'], '가상 첫 창')                # 원래 작품을 다시 불러옴
            titles = sorted(x['title'] for x in r.listing()[0]); self.assertEqual(len(titles), 2)
            self.assertTrue(any('가상 둘째 창' in t and '충돌 사본' in t for t in titles))
            m2.work.db.execute("UPDATE work SET title='가상 다시'"); m2.changed(); self.assertTrue(m2.flush_all())   # 이제 정상 저장
            self.assertTrue(m2.close_work()); self.assertTrue(m1.close_work())
            self.assertTrue(openmark.OpenMark(r, wid).acquire())                        # 닫으면 표시가 풀림
        finally:
            QMessageBox.question, QMessageBox.warning = saved
            m1.close(); m2.close()


if __name__ == '__main__':
    unittest.main()
