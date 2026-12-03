"""v1.49 집필 기록 화면·시작 화면 오늘 카드 (synthetic data only)."""
import os, tempfile, unittest
from datetime import date, timedelta
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
try:
    import PySide6  # noqa
    HAVE_QT = True
except ImportError:
    HAVE_QT = False


def blk(t): return [{'id': None, 'kind': 'action', 'body': t, 'speaker': None, 'label': ''}]


@unittest.skipUnless(HAVE_QT, 'PySide6 not installed')
class RecordsUi(unittest.TestCase):
    def test_pages(self):
        os.environ['DRAMA_STUDIO_SETTINGS_DIR'] = tempfile.mkdtemp()
        out = os.environ.get('DRAMA_SHOT_DIR') or tempfile.mkdtemp()
        import app_main, core, ui_records, ui_pages
        from app_store import FolderPassword, StudioCatalog
        from device_settings import DeviceSettings
        from PySide6.QtWidgets import QMessageBox, QDialog
        from PySide6.QtCore import Qt
        orig = (ui_records.QMessageBox.question, ui_records.GoalDialog.exec, QDialog.exec)
        ui_records.QMessageBox.question = staticmethod(lambda *a, **k: QMessageBox.Yes)
        goal_inputs = []
        def fake_goal(d):
            kind, title, target, style = goal_inputs.pop(0)
            d.kind.setCurrentIndex(d.kind.findData(kind)); d.title.setText(title); d.target.setValue(target); d.style.setCurrentIndex(d.style.findData(style)); return QDialog.Accepted
        ui_records.GoalDialog.exec = fake_goal
        try:
            app = app_main.make_app(['x'])
            data = tempfile.mkdtemp(); FolderPassword.initialise(data, 'pw-synthetic')
            r = StudioCatalog(data, 'pw-synthetic'); wid = r.create('가상 기록 작품', '숏드라마'); w = r.open(wid)
            e = w.add_episode('1회'); s = w.add_scene(e, 'S#1. 가상')
            t = date.today()
            for i, n in ((6, 100), (4, 400), (2, 700), (1, 750)):
                w.sync_scene(s, blk('가' * n)); w.note_amount(t - timedelta(days=i))
            w.set_rest_day(t - timedelta(days=3)); w.set_diary(t - timedelta(days=2), '가상 일지')
            w.add_material('자유 메모', '가상 오늘 메모', '포스트잇 내용'); w.add_todo('가상 할 일')
            w.save(); w.close()
            settings = DeviceSettings(); settings.set('data_folder', data)
            mw = app_main.MainWindow(r, settings); mw.resize(1600, 1000); mw.show(); app.processEvents()
            mw.open_work(wid, go_editor=False)
            mw.go('home'); app.processEvents(); hp = mw.home
            self.assertIn('가상 오늘 메모', hp.memo_text.text()); self.assertEqual(hp.todo_list.item(0).text(), '가상 할 일')
            mw.grab().save(os.path.join(out, 'home_today.png'))
            hp.continue_writing(); self.assertIs(mw.stack.currentWidget(), mw.editor)
            settings.set('home_hidden', ['memo']); hp.apply_hidden(); self.assertTrue(hp.home_cards['memo'].isHidden()); settings.set('home_hidden', []); hp.apply_hidden()
            mw.go('records'); app.processEvents(); pg = mw.records
            self.assertEqual(pg.view.currentData(), 'mixed', 'D view default')
            self.assertEqual(pg.today_lbl.text(), '0자')
            mw.editor.load_scene(s); mw.work.sync_scene(s, blk('가' * 900)); mw.work.save(); pg.refresh()
            self.assertEqual(pg.today_lbl.text(), '150자')
            goal_inputs[:] = [('daily', '하루 100자', 100, 'ring'), ('episodes', '1회 완료', 1, 'bar'), ('check', '초고 넘기기', 1, 'check'), ('total', '누적 2000자', 2000, 'grass')]
            for _ in range(4): pg.add_goal()
            self.assertEqual(len(mw.work.goals()), 4); self.assertEqual(pg.goal_box.count(), 4)
            self.assertEqual(len(pg.week_chart.items), 7)
            app.processEvents(); mw.grab().save(os.path.join(out, 'records_mixed.png'))
            # card hide
            settings.set('records_hidden', ['memo']); pg.layout_cards(); self.assertFalse(pg.cards['memo'].isVisible())
            settings.set('records_hidden', []); pg.layout_cards()
            # A stats
            pg.view.setCurrentIndex(1); app.processEvents(); pg.range.setCurrentIndex(0)
            self.assertEqual(len(pg.bar.items), 7); self.assertIn('기록한 날', pg.sum_lbl.text())
            pg.scope.setCurrentIndex(1); app.processEvents(); self.assertEqual(len(pg.hbar.items), 1)
            mw.grab().save(os.path.join(out, 'records_stats.png'))
            # B diary
            pg.view.setCurrentIndex(2); app.processEvents(); pg.open_day((t - timedelta(days=2)).isoformat())
            self.assertEqual(pg.diary.toPlainText(), '가상 일지'); self.assertIn('300', pg.day_amt.text())
            pg.open_day(t.isoformat()); pg.diary.setPlainText('오늘 가상 일지'); pg.minutes.setValue(30); pg.save_diary()
            self.assertEqual(mw.work.diary(t)['minutes'], 30)
            self.assertIsNotNone(pg.day_stamp.pixmap()); self.assertFalse(pg.day_stamp.pixmap().isNull(), 'daily goal met -> stamp')
            n = pg.checklist.count(); self.assertEqual(n, 2)
            pg.checklist.item(0).setCheckState(Qt.Checked); self.assertTrue(next(g for g in mw.work.goals() if g['kind'] == 'check')['done'])
            pg.rest.setChecked(True); self.assertIn(t.isoformat(), mw.work.rest_days()); pg.rest.setChecked(False)
            mw.grab().save(os.path.join(out, 'records_diary.png'))
            pg.stamp.setChecked(False); pg.open_day(t.isoformat()); self.assertTrue(pg.day_stamp.pixmap().isNull(), 'stamp hidden by setting'); pg.stamp.setChecked(True)
            # C calendar
            pg.view.setCurrentIndex(3); app.processEvents(); self.assertEqual(len(pg.grid.cells), 42)
            mw.grab().save(os.path.join(out, 'records_calendar.png'))
            pg.grid.picked.emit(t.isoformat()); self.assertEqual(pg.view.currentData(), 'diary')
            pg.trash_goal(); self.assertEqual(len(mw.work.goals()), 3)
            self.assertNotIn('가상', settings.path.read_text(encoding='utf-8'), 'no work text in device settings')
            self.assertTrue(mw.flush_all()); mw.close()
        finally:
            ui_records.QMessageBox.question, ui_records.GoalDialog.exec, _ = orig
            core.STRICT = False


if __name__ == '__main__':
    unittest.main()
