"""v1.63 진행 상태·진행률·일정(2-6): 진행률 기준 5종·유형별 기본값·목표 없음/초과, 일정 계산, 상태 이력(사유·유지 기간·검색·복원·삭제),
진행 보드(끌어서 상태 변경·빈 칸 숨김·표시 상태·정렬), 100% 안내. 가상 데이터만."""
import os, tempfile, unittest
from datetime import date, datetime, timezone, timedelta
from pathlib import Path
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
from app_store import StudioCatalog, FolderPassword
import progress


class Data(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(); FolderPassword.initialise(self.d, 'pw-synthetic'); self.r = StudioCatalog(self.d, 'pw-synthetic')

    def test_modes(self):
        for kind, mode in (('일반 방송 드라마', 'episodes'), ('웹드라마', 'episodes'), ('단막극', 'scenes'), ('영화 시나리오', 'scenes'), ('사용자 정의', 'none')):
            self.assertEqual(progress.default_mode(kind), mode)
        w = self.r.open(self.r.create('가상 작품', '웹드라마'))
        try:
            p = progress.compute(w); self.assertEqual((p['mode'], p['percent']), ('episodes', None)); self.assertIn('미설정', p['basis'])   # 목표 없음
            e1 = w.add_episode('1회'); e2 = w.add_episode('2회'); s1 = w.add_scene(e1, 'S#1'); w.add_scene(e1, 'S#2')
            w.sync_scene(s1, [{'kind': 'action', 'body': '가' * 300}])
            w.update_info({'target_episodes': 4}); w.update_episode(e1, meta={'status': '완료'})
            p = progress.compute(w); self.assertEqual((p['done'], p['target'], p['percent']), (1, 4, 25.0))
            self.assertEqual(w.flags()['status'], '기획 중')                                                  # 상태와 독립
            progress.set_config(w, 'scenes', target_scenes=1); w.update_scene_info(s1, meta={'status': '완료'})
            self.assertEqual(progress.compute(w)['percent'], 100.0)
            progress.set_config(w, 'chars', target_chars=200); p = progress.compute(w)
            self.assertEqual(p['percent'], 150.0); self.assertIn('300자 ÷ 200자', p['basis'])                 # 초과 실제 수치
            progress.set_config(w, 'manual', manual=40); self.assertEqual(progress.compute(w)['percent'], 40)
            progress.set_config(w, 'none'); self.assertIsNone(progress.compute(w)['percent'])
            for bad in ({'mode': 'ai'}, {'manual': 101}, {'target_chars': -1}, {'target_scenes': 1.5}):
                with self.assertRaises(ValueError): progress.set_config(w, **bad)
            self.assertEqual(progress.config(w)['mode'], 'none')                                              # 실패 시 그대로
            progress.set_config(w); self.assertEqual(progress.compute(w)['mode'], 'episodes')                 # 유형 기본값으로
            w.save()
        finally: w.close()
        rows = self.r.search_index()[0]; self.assertEqual(rows[0]['prog']['percent'], 25.0); self.assertAlmostEqual(rows[0]['num']['progress'], .25)
        self.assertNotIn(progress.FLAG, rows[0])

    def test_schedule(self):
        info = {'start_date': '2027-01-01', 'target_date': '2027-01-11'}
        prog = {'done': 2, 'target': 10, 'unit': '회차'}
        s = progress.schedule(info, prog, date(2027, 1, 6))
        self.assertEqual((s['elapsed'], s['left'], s['remaining'], s['per_day']), (5, 5, 8, 2))
        self.assertIn('하루 평균 2회차 필요', progress.schedule_lines(info, prog, date(2027, 1, 6)))
        self.assertIn('지남', progress.schedule_lines(info, prog, date(2027, 2, 1)))
        self.assertIn('날짜 형식', progress.schedule_lines({'target_date': '내일'}, prog))
        self.assertEqual(progress.schedule_lines({}, {}), '일정 미설정')

    def test_status_history(self):
        w = self.r.open(self.r.create('가상 작품', '웹드라마'))
        try:
            w.set_status('집필 중'); w.set_status('보류'); w.set_status('집필 중')
            h = progress.status_history(w); self.assertEqual([(x['before'], x['after']) for x in h], [('기획 중', '집필 중'), ('집필 중', '보류'), ('보류', '집필 중')])
            later = datetime.now(timezone.utc) + timedelta(days=3)
            self.assertEqual(progress.status_history(w, now=later)[-1]['kept'], 3)                           # 유지 기간
            progress.set_reason(w, h[1]['id'], '가상 사유 휴식')
            self.assertEqual([x['after'] for x in progress.status_history(w, '휴식')], ['보류'])            # 검색
            with self.assertRaises(PermissionError): progress.delete_history(w, h[0]['id'])
            progress.delete_history(w, h[0]['id'], confirmed=True); self.assertEqual(len(progress.status_history(w)), 2)
            self.assertEqual(w.flags()['status'], '집필 중')                                                 # 삭제해도 현재 상태 그대로
            progress.restore_status(w, h[2]['id']); self.assertEqual(w.flags()['status'], '보류')            # 복원도 이력으로
            self.assertEqual(len(progress.status_history(w)), 3)
            w.update_info({'subtitle': '가상 부제'}); self.assertEqual(len(progress.status_history(w)), 3)   # 다른 정보 이력과 구분
            with self.assertRaises(ValueError): progress.set_reason(w, 'x' * 32, '없음')
            w.save()
        finally: w.close()

    def test_no_network(self):
        for f in ('progress.py', 'ui_progress.py'):
            src = (Path(__file__).parent / f).read_text(encoding='utf-8')
            for bad in ('socket', 'urllib', 'http', 'subprocess', 'QNetwork'): self.assertNotIn(bad, src)


try:
    import PySide6  # noqa
    HAVE_QT = True
except ImportError:
    HAVE_QT = False


@unittest.skipUnless(HAVE_QT, 'PySide6 not installed')
class Ui(unittest.TestCase):
    def test_board_and_dialogs(self):
        os.environ['DRAMA_STUDIO_SETTINGS_DIR'] = sdir = tempfile.mkdtemp()
        out = os.environ.get('DRAMA_SHOT_DIR') or tempfile.mkdtemp()
        import app_main, ui_progress, ui_workinfo
        from device_settings import DeviceSettings
        from PySide6.QtWidgets import QMessageBox, QDialog, QInputDialog
        app = app_main.make_app(['x'])
        saved = (QMessageBox.question, QInputDialog.getText, ui_progress.ProgressBoard.exec, ui_progress.StatusHistoryDialog.exec, ui_workinfo.WorkInfoDialog.exec)
        QMessageBox.question = staticmethod(lambda *a, **k: QMessageBox.Yes)
        QInputDialog.getText = staticmethod(lambda *a, **k: ('가상 사유', True))
        try:
            d = tempfile.mkdtemp(); FolderPassword.initialise(d, 'pw-synthetic'); r = StudioCatalog(d, 'pw-synthetic')
            a = r.create('가상 작품 가', '웹드라마'); b = r.create('가상 작품 나', '단막극')
            w = r.open(a); w.update_info({'target_episodes': 2, 'start_date': '2026-01-01', 'target_date': '2099-01-01'}); e = w.add_episode('1회'); w.add_episode('2회')
            w.update_episode(e, meta={'status': '완료'}); w.save(); w.close()
            st = DeviceSettings(); st.set('data_folder', d)
            mw = app_main.MainWindow(r, st); mw.resize(1600, 1000); mw.show(); app.processEvents()
            hp = mw.home; hp.refresh()
            for i in range(hp.works.count()):
                if hp.works.item(i).data(app_main.Qt.UserRole) == a: hp.works.setCurrentRow(i)
            app.processEvents(); txt = hp.detail_text.text()
            self.assertIn('진행률: 50%', txt); self.assertIn('완료 회차', txt); self.assertIn('목표일까지', txt); self.assertIn('남은 목표량 1회차', txt)
            # 진행 보드
            got = {}
            def bexec(dlg):
                got['states'] = dlg.visible_states()
                self.assertEqual(dlg.cols['기획 중'].count(), 2)
                dlg.move_work(a, '집필 중'); got['after'] = (dlg.cols['집필 중'].count(), dlg.cols['기획 중'].count())
                dlg.hide_empty.setChecked(False); got['all'] = len(dlg.visible_states())
                dlg.set_state_visible('보류', False); got['hidden'] = '보류' not in dlg.visible_states()
                dlg.hide_empty.setChecked(True); dlg.sort.setCurrentIndex(dlg.sort.findData('progress'))
                got['first'] = dlg.cols['기획 중'].item(0).text() if dlg.cols['기획 중'].count() else ''
                dlg.resize(1200, 500); dlg.grab().save(os.path.join(out, 'progress_board.png')); return 0
            ui_progress.ProgressBoard.exec = bexec
            hp.progress_board()
            self.assertEqual(got['states'], ['기획 중']); self.assertEqual(got['after'], (1, 1)); self.assertEqual(got['all'], 15); self.assertTrue(got['hidden'])
            w = r.open(a); self.assertEqual(w.flags()['status'], '집필 중'); w.close()                       # 끌어 놓기 → 저장
            self.assertEqual(st.get('board_hidden_states'), ['보류']); self.assertEqual(st.get('board_sort'), 'progress')
            # 상태 이력: 사유 적기·복원
            def hexec(dlg):
                dlg.table.selectRow(0); dlg.edit_reason(); got['reason'] = dlg.table.item(0, 4).text()
                dlg.restore(); return 0
            ui_progress.StatusHistoryDialog.exec = hexec
            for i in range(hp.works.count()):
                if hp.works.item(i).data(app_main.Qt.UserRole) == a: hp.works.setCurrentRow(i)
            hp.status_history(); self.assertEqual(got['reason'], '가상 사유')
            w = r.open(a); self.assertEqual(w.flags()['status'], '기획 중'); self.assertEqual(len(progress.status_history(w)), 2); w.close()
            # 상세 정보 창: 진행률 기준 바꾸기
            def iexec(dlg):
                dlg.p_mode.setCurrentIndex(dlg.p_mode.findData('manual')); dlg.p_manual.setValue(70); dlg.apply(); return QDialog.Accepted
            ui_workinfo.WorkInfoDialog.exec = iexec
            for i in range(hp.works.count()):
                if hp.works.item(i).data(app_main.Qt.UserRole) == a: hp.works.setCurrentRow(i)
            hp.edit_info(); app.processEvents()
            self.assertIn('진행률: 70%', hp.detail_text.text())
            # 100% 안내 (상태는 그대로)
            mw.open_work(b); w = mw.work; ep = w.add_episode('1회'); s1 = w.add_scene(ep, 'S#1')
            progress.set_config(w, 'scenes', target_scenes=1); mw.flush_all()
            notes = []; orig = mw.notify; mw.notify = lambda lv, t, *a, **k: notes.append(t)
            w.update_scene_info(s1, meta={'status': '완료'}); mw.flush_all(); mw.notify = orig
            self.assertTrue(any('100%' in t for t in notes)); self.assertEqual(w.flags()['status'], '기획 중')
            mw.flush_all(); mw.close(); st.save()
            self.assertNotIn('가상', (Path(sdir) / 'device.json').read_text(encoding='utf-8'))
        finally:
            QMessageBox.question, QInputDialog.getText, ui_progress.ProgressBoard.exec, ui_progress.StatusHistoryDialog.exec, ui_workinfo.WorkInfoDialog.exec = saved


if __name__ == '__main__':
    unittest.main()
