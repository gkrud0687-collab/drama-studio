"""v1.76 작품 탭(2-8): 한도 1/3/5/10, 중복 열기 시 기존 탭, 한도 초과 안내, 고정, 다른/전체 닫기, 드래그 순서, 재실행 복원 선택. 가상 데이터만."""
import json, os, tempfile, unittest
from pathlib import Path
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
import worktabs as wt

A, B, C, D = ('a' * 32, 'b' * 32, 'c' * 32, 'd' * 32)


class Data(unittest.TestCase):
    def test_admit(self):
        t, g, s = wt.admit([], A, 3, []); self.assertEqual((t, g, s), ([[A, False]], None, 'added'))
        t, g, s = wt.admit(t, A, 3, [A]); self.assertEqual(s, 'exists'); self.assertEqual(len(t), 1)                  # 중복 열기: 기존 탭
        t = [[A, False], [B, False], [C, False]]
        n, g, s = wt.admit(t, D, 3, [B, A, C]); self.assertEqual((g, s), (B, 'replaced')); self.assertEqual(wt.ids(n), [A, C, D])   # 가장 오래 안 쓴 탭
        n, g, s = wt.admit([[A, True], [B, True]], C, 2, []); self.assertEqual((n, g, s), ([[A, True], [B, True]], None, 'full'))
        n, g, s = wt.admit([[A, True], [B, False]], C, 2, [B, A]); self.assertEqual(g, B)                              # 고정 탭은 닫지 않음
        n, g, s = wt.admit([[A, False]], B, 1, [A]); self.assertEqual((wt.ids(n), g), ([B], A))                        # 1개 한도

    def test_close_pin_move(self):
        t = [[A, False], [B, True], [C, False]]
        self.assertEqual(wt.clean(t), [[B, True], [A, False], [C, False]])                                            # 고정 탭 앞으로
        self.assertEqual(wt.close_others(t, C), [[B, True], [C, False]]); self.assertEqual(wt.close_all(t), [[B, True]])
        self.assertEqual(wt.close(t, A), [[B, True], [C, False]])
        self.assertEqual(wt.set_pinned(t, C, True), [[B, True], [C, True], [A, False]])
        u = [[A, False], [B, False], [C, False]]; self.assertEqual(wt.ids(wt.move(u, 0, 2)), [B, C, A])
        self.assertEqual(wt.ids(wt.move([[A, True], [B, False]], 1, 0)), [A, B])                                      # 일반 탭은 고정 탭 앞으로 못 감
        self.assertEqual(wt.move(u, 0, 9), u)
        self.assertEqual(wt.neighbour(u, B), C); self.assertEqual(wt.neighbour(u, C), B); self.assertIsNone(wt.neighbour([[A, False]], A))
        self.assertEqual(wt.touch([A, B, C], A), [B, C, A])

    def test_clean(self):
        bad = [[A, False], [A, True], ['x', False], [B, 'yes'], 'c', [C, False, 1], [D, True]]
        self.assertEqual(wt.clean(bad), [[D, True], [A, False]]); self.assertEqual(wt.clean('nope'), [])
        self.assertEqual(len(wt.clean([[c * 32, False] for c in 'abcdef'], 3)), 3)
        from device_settings import DeviceSettings
        os.environ['DRAMA_STUDIO_SETTINGS_DIR'] = d = tempfile.mkdtemp()
        (Path(d) / 'device.json').write_text(json.dumps({'work_tabs': bad, 'work_tabs_limit': 4, 'work_tabs_restore': 'x'}), encoding='utf-8')
        s = DeviceSettings(); self.assertEqual(s.get('work_tabs'), [[D, True], [A, False]])
        self.assertEqual((s.get('work_tabs_limit'), s.get('work_tabs_restore')), (5, 'ask'))                          # 허용 밖 값은 기본값

    def test_no_network(self):
        src = (Path(__file__).parent / 'worktabs.py').read_text(encoding='utf-8')
        for bad in ('socket', 'urllib', 'http', 'subprocess', 'QNetwork', 'open('): self.assertNotIn(bad, src)


try:
    import PySide6  # noqa
    HAVE_QT = True
except ImportError:
    HAVE_QT = False


@unittest.skipUnless(HAVE_QT, 'PySide6 not installed')
class Ui(unittest.TestCase):
    def test_tabs(self):
        os.environ['DRAMA_STUDIO_SETTINGS_DIR'] = sdir = tempfile.mkdtemp()
        out = os.environ.get('DRAMA_SHOT_DIR') or tempfile.mkdtemp()
        import app_main
        from app_store import StudioCatalog, FolderPassword
        from device_settings import DeviceSettings
        from PySide6.QtWidgets import QMessageBox
        app = app_main.make_app(['x']); saved = QMessageBox.question
        QMessageBox.question = staticmethod(lambda *a, **k: QMessageBox.Yes)
        try:
            d = tempfile.mkdtemp(); FolderPassword.initialise(d, 'pw-synthetic'); r = StudioCatalog(d, 'pw-synthetic')
            ids = []
            for n in ('가상 하나', '가상 둘', '가상 셋', '가상 넷'):
                id = r.create(n, '웹드라마'); w = r.open(id); e = w.add_episode('1회'); w.add_scene(e, 'S#1'); w.save(); w.close(); ids.append(id)
            st = DeviceSettings(); st.set('data_folder', d); st.set('work_tabs_limit', 3); st.set('open_last_work', False)
            mw = app_main.MainWindow(r, st); mw.resize(1400, 900); mw.show(); app.processEvents()
            self.assertFalse(mw.tabbar.isVisible()); toasts = []; real = mw.toast; mw.toast = lambda t: toasts.append(t) or real(t)
            for i in ids[:3]: mw.open_work(i)
            self.assertEqual(wt.ids(mw.tabs), ids[:3]); self.assertEqual(mw.tabbar.count(), 3); self.assertEqual(mw.tabbar.currentIndex(), 2)
            mw.open_work(ids[0]); self.assertEqual(mw.tabbar.count(), 3); self.assertEqual(mw.work.id, ids[0])          # 중복 열기 → 기존 탭
            mw.go('characters')
            mw.tabbar.setCurrentIndex(1); app.processEvents(); self.assertEqual(mw.work.id, ids[1])                    # 탭 전환
            mw.tabbar.setCurrentIndex(0); app.processEvents(); self.assertEqual((mw.work.id, mw.stack.currentWidget()), (ids[0], mw.characters))   # 작품별 위치
            mw.pin_tab(ids[2], True); self.assertEqual(wt.ids(mw.tabs)[0], ids[2]); self.assertTrue(mw.tabbar.tabText(0).startswith('고정 · '))
            mw.open_work(ids[3]); app.processEvents()                                                                  # 한도 초과: 가장 오래 안 쓴 '가상 둘' 닫음
            self.assertEqual(wt.ids(mw.tabs), [ids[2], ids[0], ids[3]]); self.assertIn("'가상 둘' 탭을 닫았습니다", toasts[-1])
            mw.grab().save(os.path.join(out, 'work_tabs.png'))
            mw.close_other_tabs(ids[3]); self.assertEqual(wt.ids(mw.tabs), [ids[2], ids[3]])                          # 고정 탭 남김
            mw.close_tab(ids[3]); self.assertEqual((wt.ids(mw.tabs), mw.work.id), ([ids[2]], ids[2]))                 # 이웃 탭으로
            mw.open_work(ids[1]); mw.close_all_tabs(); self.assertEqual((wt.ids(mw.tabs), mw.work.id), ([ids[2]], ids[2]))
            mw.pin_tab(ids[2], False); mw.open_work(ids[0])
            mw.flush_all(); mw.close(); st.save()
            txt = (Path(sdir) / 'device.json').read_text(encoding='utf-8'); self.assertNotIn('가상', txt)
            self.assertEqual(json.loads(txt)['work_tabs'], [[ids[2], False], [ids[0], False]])
            st2 = DeviceSettings(); st2.set('open_last_work', False)                                                   # 재실행: 시작 화면 우선, 복원은 선택
            mw2 = app_main.MainWindow(r, st2); mw2.resize(1400, 900); mw2.show(); app.processEvents()
            self.assertEqual((mw2.tabs, mw2.restore_tabs_btn.isVisible(), mw2.work), ([], True, None))
            mw2.restore_tabs(); self.assertEqual(wt.ids(mw2.tabs), [ids[2], ids[0]]); self.assertIsNone(mw2.work)
            self.assertEqual(mw2.tabbar.tabText(1), '가상 하나')
            from PySide6.QtTest import QTest; QTest.mouseClick(mw2.tabbar, app_main.Qt.LeftButton, pos=mw2.tabbar.tabRect(0).center()); app.processEvents()
            self.assertEqual(mw2.work.id, ids[2])
            mw2.flush_all(); mw2.close(); st2.save()
            st3 = DeviceSettings(); st3.set('work_tabs_restore', 'never'); st3.set('open_last_work', False)
            mw3 = app_main.MainWindow(r, st3); self.assertEqual((mw3.tabs, mw3.restore_tabs_btn.isHidden()), ([], True)); mw3.close()
        finally:
            QMessageBox.question = saved


if __name__ == '__main__':
    unittest.main()
