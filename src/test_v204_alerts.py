"""v2.04 마감 임박 알림(2-6): 목표일이 가까운 작품을 홈에서 알려 주기만 한다(작품 상태 변경 없음). 가상 데이터만."""
import os, tempfile, unittest
from datetime import date
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
import dashboard


def row(i, title, target, status='집필 중', archived=False):
    return {'id': i, 'title': title, 'status': status, 'archived': archived, 'search': {'target_date': target}}


class Data(unittest.TestCase):
    def test_alerts(self):
        t = date(2026, 12, 5)
        rows = [row('a', '가 작품', '2026-12-08'), row('b', '나 작품', '2026-12-20'), row('c', '다 작품', '2026-12-01'), row('d', '완결 작품', '2026-12-06', '완결'),
                row('e', '보관 작품', '2026-12-06', archived=True), row('f', '날짜 없음', ''), row('g', '이상한 날짜', '내일쯤')]
        al = dashboard.deadline_alerts(rows, t, 7)
        self.assertEqual([x[1] for x in al], ['다 작품', '가 작품']); self.assertEqual([x[3] for x in al], [-4, 3])      # 지난 것 먼저
        self.assertEqual(dashboard.alert_text(al), '마감 임박: 다 작품 2026-12-01 (4일 지남) 외 1개')
        self.assertEqual([x[1] for x in dashboard.deadline_alerts(rows, t, 14)], ['다 작품', '가 작품'])
        self.assertEqual(len(dashboard.deadline_alerts(rows, t, 3)), 2); self.assertEqual(dashboard.deadline_alerts(rows, t, 0), [])
        self.assertEqual(dashboard.deadline_alerts(rows, t, 5), []); self.assertEqual(dashboard.alert_text([]), '')      # 허용 값이 아니면 끔


try:
    import PySide6  # noqa
    HAVE_QT = True
except ImportError:
    HAVE_QT = False


@unittest.skipUnless(HAVE_QT, 'PySide6 not installed')
class Ui(unittest.TestCase):
    def test_home(self):
        os.environ['DRAMA_STUDIO_SETTINGS_DIR'] = tempfile.mkdtemp()
        import app_main
        from app_store import StudioCatalog, FolderPassword
        from device_settings import DeviceSettings
        app = app_main.make_app(['x'])
        d = tempfile.mkdtemp(); FolderPassword.initialise(d, 'pw-synthetic'); r = StudioCatalog(d, 'pw-synthetic')
        wid = r.create('가상 마감 작품', '웹드라마'); w = r.open(wid); w.update_info({'target_date': date.today().isoformat()}); w.save(); w.close()
        st = DeviceSettings(); st.set('data_folder', d)
        mw = app_main.MainWindow(r, st); mw.show(); app.processEvents(); hp = mw.home
        try:
            hp.refresh(); self.assertTrue(hp.alert_label.isVisibleTo(hp) or hp.shelf_alert.isVisibleTo(hp)); self.assertEqual(hp.shelf_alert.text(), hp.alert_label.text()); self.assertIn('가상 마감 작품', hp.alert_label.text()); self.assertIn('D-day', hp.alert_label.text())
            hp.alert_days.setCurrentIndex(hp.alert_days.findData(0)); self.assertFalse(hp.alert_label.isVisibleTo(hp)); self.assertFalse(hp.shelf_alert.isVisibleTo(hp)); self.assertEqual(st.get('deadline_alert_days'), 0)
        finally:
            mw.close()


if __name__ == '__main__':
    unittest.main()
