"""v2.14 작품 정보: 변경 이력 검색·기간, 파일 정보 탭(2-5). 가상 데이터만."""
import os, tempfile, unittest
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
from PySide6.QtWidgets import QApplication
from app_store import StudioCatalog
import ui_workinfo as wi


class WorkInfoFile(unittest.TestCase):
    def setUp(self):
        self.qapp = QApplication.instance() or QApplication([])
        self.t = tempfile.TemporaryDirectory(); self.r = StudioCatalog(self.t.name, 'pw-synthetic')
        self.id = self.r.create('가상 정보 작품', '웹드라마'); self.w = self.r.open(self.id)

    def tearDown(self): self.w.close(); self.t.cleanup()

    def test_file_info_and_size(self):
        self.w.update_info({'logline': '가상 한 줄'}); self.w.save(); self.r.manual_backup(self.id)
        i = wi.file_info(self.r, self.id)
        self.assertTrue(i['path'].endswith('.vault')); self.assertGreater(i['size'], 0); self.assertGreaterEqual(i['backups'], 1)
        self.assertEqual(wi.fmt_size(512), '512 B'); self.assertEqual(wi.fmt_size(2048), '2.0 KB')

    def test_history_filter_and_tab(self):
        self.w.update_info({'logline': '가상 첫 줄'}); self.w.update_info({'memo': '가상 전제'})
        d = wi.WorkInfoDialog(None, self.w); n = d.hist.rowCount(); self.assertGreaterEqual(n, 2)
        d.hist_q.setText('전제'); self.assertLess(d.hist.rowCount(), n); self.assertEqual(len(d._hist_ids), d.hist.rowCount())
        d.hist_q.setText('없는말없는말'); self.assertEqual(d.hist.rowCount(), 0)
        d.hist_q.setText(''); d.hist_days.setCurrentIndex(1); self.assertEqual(d.hist.rowCount(), n)
        self.assertIn('파일 정보', [d.tabs.tabText(i) for i in range(d.tabs.count())])


if __name__ == '__main__': unittest.main()
