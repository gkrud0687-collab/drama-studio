"""v1.86 동기화 화면: 기본 꺼짐(단추 숨김·통신 없음 표시), 켜면 기기 연결 탭, 등록 창(확인 숫자 비교)·대기 창·동기화 창(비교→실행),
열린 작품은 먼저 닫음. 127.0.0.1과 같은 PC 안 두 폴더로만 시험. 가상 데이터만."""
import os, socket, tempfile, time, types, unittest
from pathlib import Path
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
from app_store import StudioCatalog, FolderPassword
try:
    import PySide6  # noqa
    HAVE_QT = True
except ImportError:
    HAVE_QT = False


def free_port():
    while True:
        s = socket.socket(); s.bind(('127.0.0.1', 0)); p = s.getsockname()[1]; s.close()
        if p >= 1024: return p


@unittest.skipUnless(HAVE_QT, 'PySide6 not installed')
class Ui(unittest.TestCase):
    def test_flow(self):
        os.environ['DRAMA_STUDIO_SETTINGS_DIR'] = sdir = tempfile.mkdtemp()
        out = os.environ.get('DRAMA_SHOT_DIR') or tempfile.mkdtemp()
        import app_main, ui_sync, syncplan
        from device_settings import DeviceSettings
        from PySide6.QtWidgets import QMessageBox
        app = app_main.make_app(['x'])
        def wait(cond, sec=10):
            end = time.time() + sec
            while time.time() < end:
                app.processEvents()
                if cond(): return True
                time.sleep(0.02)
            return False
        da = tempfile.mkdtemp(); FolderPassword.initialise(da, 'pw-synthetic-a'); A = StudioCatalog(da, 'pw-synthetic-a')
        db = tempfile.mkdtemp(); FolderPassword.initialise(db, 'pw-synthetic-b'); B = StudioCatalog(db, 'pw-synthetic-b')
        wa = A.create('가상 데스크톱 작품', '웹드라마'); wb = B.create('가상 노트북 작품', '웹드라마')
        st = DeviceSettings(); st.set('data_folder', db); st.set('sync_label_kind', 'laptop')
        mw = app_main.MainWindow(B, st); mw.resize(1500, 950); mw.show(); app.processEvents()
        side_a = types.SimpleNamespace(store=A, settings=types.SimpleNamespace(get=lambda k: {'sync_port': 47820, 'sync_label_kind': 'desktop'}[k]))
        saved = QMessageBox.question
        try:
            # 기본 꺼짐
            self.assertIn('꺼짐 · 통신 없음', mw.st_sync.text())
            mw.go('backup'); pg = mw.backup; pg.tabs.setCurrentIndex(2); app.processEvents()
            self.assertIn('꺼짐', pg.dev_head.text()); self.assertFalse(any(b.isVisible() for b in pg.dev_btns))
            self.assertFalse((Path(db) / 'sync_device.vault').exists())                      # 꺼져 있으면 기기 신원도 만들지 않음
            # 켜기
            sp = mw.settings_page; self.assertFalse(sp.sync_on.isChecked())
            sp.sync_on.setChecked(True); self.assertTrue(st.get('sync_enabled')); mw.go('backup'); pg.refresh(); app.processEvents()
            self.assertIn('켜짐', mw.st_sync.text()); self.assertTrue(pg.dev_btns[0].isVisible()); self.assertFalse(pg.dev_btns[3].isEnabled())
            # 등록: A 대기, B 요청
            p = free_port()
            wd = ui_sync.WaitDialog(side_a, 'pair', None, port=p, bind='127.0.0.1', allow_loopback=True); wd.show()
            self.assertIn('등록 코드', wd.info.text())
            pd = ui_sync.PairDialog(mw, None, allow_loopback=True); pd.show()
            pd.host.setText('8.8.8.8'); pd.start(); self.assertIn('사설 주소', pd.msg.text())                  # 인터넷 주소 거부
            pd.host.setText('127.0.0.1'); pd.port.setValue(p); pd.code.setText(wd.listener.code); pd.start()
            self.assertTrue(wait(lambda: wd.same.isEnabled() and pd.same.isEnabled()))
            self.assertEqual(wd.sas_lbl.text(), pd.sas_lbl.text())
            wd.resize(620, 420); wd.grab().save(os.path.join(out, 'sync_pair_wait.png')); pd.grab().save(os.path.join(out, 'sync_pair_request.png'))
            wd.answer(True); pd.answer(True)
            self.assertTrue(wait(lambda: pd.peer is not None)); self.assertIn('등록했습니다', pd.msg.text())
            wd.close(); pd.close()
            pg.refresh(); app.processEvents(); self.assertEqual(pg.dev_list.count(), 1); self.assertTrue(pg.dev_btns[3].isEnabled())
            mw.grab().save(os.path.join(out, 'sync_device_tab.png'))
            # 동기화: 열린 작품은 먼저 닫기
            mw.open_work(wb, go_editor=False); QMessageBox.question = lambda *a, **k: QMessageBox.No
            self.assertFalse(ui_sync.need_closed(mw, mw)); self.assertIsNotNone(mw.work)
            QMessageBox.question = lambda *a, **k: QMessageBox.Yes
            self.assertTrue(ui_sync.need_closed(mw, mw)); self.assertIsNone(mw.work)
            p2 = free_port()
            ws = ui_sync.WaitDialog(side_a, 'sync', None, port=p2, bind='127.0.0.1', allow_loopback=True); ws.show()
            sd = ui_sync.SyncDialog(mw, None, allow_loopback=True); sd.show(); sd.host.setText('127.0.0.1'); sd.port.setValue(p2)
            self.assertTrue(sd.compare()); self.assertEqual(sd.table.rowCount(), 2)
            sd.resize(900, 560); app.processEvents(); sd.grab().save(os.path.join(out, 'sync_compare.png'))
            sd.run(); self.assertIn('동기화를 마쳤습니다', sd.msg.text()); sd.close()
            self.assertTrue(wait(lambda: not ws.listener.thread.is_alive())); ws.close()
            self.assertEqual(syncplan.local_state(A), syncplan.local_state(B))
            self.assertGreater(st.get('sync_last'), 0)
            # 등록 해제
            pg.refresh(); pg.dev_list.setCurrentRow(0); pg.sync_forget(); self.assertEqual(pg.dev_list.count(), 0)
            mw.flush_all(); mw.close(); st.save()
            txt = (Path(sdir) / 'device.json').read_text(encoding='utf-8'); self.assertNotIn('가상', txt); self.assertIn('"sync_enabled": true', txt)
            for f in Path(db).iterdir(): self.assertNotIn(b'PRIVATE KEY', f.read_bytes()) if f.is_file() else None
        finally:
            QMessageBox.question = saved


if __name__ == '__main__':
    unittest.main()
