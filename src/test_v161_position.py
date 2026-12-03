"""v1.61 불러오기 및 위치 기억(2-8): 작품별 마지막 위치, 열 때 이동할 곳(전체·작품별), 위치 예외, 창 크기/위치. 가상 데이터만."""
import json, os, tempfile, unittest
from pathlib import Path
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
from app_store import StudioCatalog, FolderPassword
import workpos

A = 'a' * 32; B = 'b' * 32; C = 'c' * 32; D = 'd' * 32; E1 = '1' * 32; E2 = '2' * 32


class Logic(unittest.TestCase):
    def test_clean(self):
        self.assertEqual(workpos.clean_entry({'menu': 'write', 'scene': A, 'pos': 5, 'scroll': 3, 'ref_tab': 2, 'focus': True, 'title': '가상'}),
                         {'menu': 'write', 'scene': A, 'pos': 5, 'scroll': 3, 'ref_tab': 2, 'focus': True})   # 글자 칸은 버림
        self.assertEqual(workpos.clean_entry({'menu': '../x', 'scene': '가상 씬', 'pos': -1, 'focus': 1}), {})  # 손상 칸은 위치만 초기화
        self.assertEqual(workpos.clean_positions({A: {'menu': 'write'}, '가상': {'menu': 'write'}, B: 'x'}), {A: {'menu': 'write'}})
        self.assertEqual(workpos.clean_targets({A: 'characters', B: 'run', C: 'ask'}), {A: 'characters', C: 'ask'})
        self.assertEqual(workpos.clean_geom([10, 20, 800, 600, 1]), [10, 20, 800, 600, 1])
        for bad in ([10, 20, 800, 600], [1, 2, 3, 4, 0], [10, 20, 800, 600, True], 'x'): self.assertEqual(workpos.clean_geom(bad), [])

    def test_resolve(self):
        order = [(E1, [A, B]), (E2, [C])]
        self.assertEqual(workpos.resolve_scene(order, {}), (A, ''))                                   # 기록 없음: 기본 이동
        self.assertEqual(workpos.resolve_scene(order, {'scene': C, 'episode': E2}), (C, ''))
        s, n = workpos.resolve_scene(order, {'scene': D, 'episode': E1}); self.assertEqual(s, A); self.assertIn('같은 회차', n)
        s, n = workpos.resolve_scene([(E1, [A]), (E2, [])], {'scene': D, 'episode': E2}); self.assertEqual(s, A); self.assertIn('가까운', n)
        s, n = workpos.resolve_scene(order, {'scene': D, 'episode': D}); self.assertEqual(s, A); self.assertIn('첫 씬', n)
        s, n = workpos.resolve_scene([(E1, [])], {'scene': D, 'episode': E1}); self.assertIsNone(s); self.assertIn('목록', n)

    def test_place(self):
        scr = [(0, 0, 1920, 1040)]
        self.assertEqual(workpos.place_geom([100, 100, 800, 600, 0], scr), (100, 100, 800, 600, False))
        self.assertEqual(workpos.place_geom([5000, 3000, 800, 600, 0], scr), (1120, 440, 800, 600, False))   # 사라진 모니터: 화면 안으로
        self.assertEqual(workpos.place_geom([-50, -50, 3000, 2000, 1], scr), (0, 0, 1920, 1040, True))
        self.assertEqual(workpos.place_geom([2000, 10, 800, 600, 0], scr + [(1920, 0, 1280, 1000)]), (2000, 10, 800, 600, False))  # 두 번째 화면
        self.assertIsNone(workpos.place_geom([], scr))

    def test_settings_file(self):
        from device_settings import DeviceSettings
        d = tempfile.mkdtemp(); s = DeviceSettings(d)
        self.assertEqual((s.get('open_target'), s.get('work_pos'), s.get('window_geom')), ('last', {}, []))
        for i in range(workpos.MAX_WORKS + 5): workpos.remember(s, f'{i:032x}', {'menu': 'write', 'pos': i})
        self.assertEqual(len(s.get('work_pos')), workpos.MAX_WORKS); self.assertNotIn(f'{0:032x}', s.get('work_pos'))   # 오래된 것부터
        workpos.set_work_target(s, A, 'planning'); self.assertEqual(workpos.target_for(s, A), 'planning'); self.assertEqual(workpos.target_for(s, B), 'last')
        workpos.set_work_target(s, A, None); self.assertEqual(workpos.target_for(s, A), 'last')
        s.save()
        raw = json.loads((Path(d) / 'device.json').read_text(encoding='utf-8'))
        raw['work_pos'] = {A: {'menu': 'write', 'scene': '가상 씬'}, 'zz': {}}; raw['open_target'] = 'evil'; raw['window_geom'] = [1, 2]
        (Path(d) / 'device.json').write_text(json.dumps(raw), encoding='utf-8')
        t = DeviceSettings(d)
        self.assertEqual((t.get('work_pos'), t.get('open_target'), t.get('window_geom')), ({A: {'menu': 'write'}}, 'last', []))
        workpos.forget(t, A); self.assertEqual(t.get('work_pos'), {}); workpos.remember(t, '가상', {'menu': 'write'}); self.assertEqual(t.get('work_pos'), {})

    def test_no_network_or_files(self):
        src = (Path(__file__).parent / 'workpos.py').read_text(encoding='utf-8')
        for bad in ('import socket', 'urllib', 'http', 'open(', 'os.walk', 'glob', 'subprocess'): self.assertNotIn(bad, src)


try:
    import PySide6  # noqa
    HAVE_QT = True
except ImportError:
    HAVE_QT = False


@unittest.skipUnless(HAVE_QT, 'PySide6 not installed')
class Ui(unittest.TestCase):
    def test_remember_and_restore(self):
        os.environ['DRAMA_STUDIO_SETTINGS_DIR'] = sdir = tempfile.mkdtemp()
        import app_main
        from device_settings import DeviceSettings
        from PySide6.QtWidgets import QInputDialog
        app = app_main.make_app(['x'])
        saved = QInputDialog.getItem; asked = []
        QInputDialog.getItem = staticmethod(lambda *a, **k: (asked.append(a[3]) or '등장인물', True))
        try:
            d = tempfile.mkdtemp(); FolderPassword.initialise(d, 'pw-synthetic'); r = StudioCatalog(d, 'pw-synthetic')
            a = r.create('가상 작품 가', '웹드라마'); b = r.create('가상 작품 나', '웹드라마')
            w = r.open(a); e1 = w.add_episode('1회'); e2 = w.add_episode('2회')
            s1 = w.add_scene(e1, 'S#1'); s2 = w.add_scene(e1, 'S#2'); s3 = w.add_scene(e2, 'S#3')
            w.sync_scene(s2, [{'kind': 'action', 'body': '가상 지문 ' * 30}]); w.save(); w.close()
            st = DeviceSettings(); st.set('data_folder', d)
            mw = app_main.MainWindow(r, st); mw.resize(1200, 800); mw.show(); app.processEvents()
            mw.open_work(a); self.assertEqual(mw.editor.scene, s1)                                          # 기록 없음: 첫 씬
            mw.open_scene(s2); app.processEvents(); ed = mw.editor.editor
            c = ed.textCursor(); c.setPosition(42); ed.setTextCursor(c); mw.ref_tabs.setCurrentIndex(2); mw.go('characters')
            mw.open_work(b)                                                                                  # 작품 전환 시 저장
            pos = st.get('work_pos')[a]
            self.assertEqual((pos['menu'], pos['scene'], pos['episode'], pos['pos'], pos['ref_tab']), ('characters', s2, e1, 42, 2))
            mw.open_work(a)                                                                                  # 마지막 작업 위치로
            self.assertEqual(mw.editor.scene, s2); self.assertEqual(mw.editor.editor.textCursor().position(), 42)
            self.assertIs(mw.stack.currentWidget(), mw.pages['characters']); self.assertEqual(mw.ref_tabs.currentIndex(), 2)
            mw.go('home'); mw.open_work(b); mw.open_work(a)                                                  # 홈은 작품 위치로 치지 않음
            self.assertIs(mw.stack.currentWidget(), mw.pages['characters'])
            # 전체 기본값 / 작품별 재정의 / 매번 선택
            mw.open_work(b); st.set('open_target', 'planning'); mw.open_work(a); self.assertIs(mw.stack.currentWidget(), mw.pages['planning'])
            self.assertEqual(mw.editor.scene, s2)                                                            # 씬·커서는 그대로 기억
            mw.open_work(b); workpos.set_work_target(st, a, 'write'); mw.open_work(a); self.assertIs(mw.stack.currentWidget(), mw.pages['write'])
            mw.open_work(b); workpos.set_work_target(st, a, 'ask'); mw.open_work(a)
            self.assertIs(mw.stack.currentWidget(), mw.pages['characters']); self.assertNotIn('매번 선택', asked[-1])
            workpos.set_work_target(st, a, None); st.set('open_target', 'last')
            # 지워진 씬: 같은 회차 첫 씬 + 안내, 커서는 유효 위치
            mw.open_scene(s2); mw.go('write'); mw.open_work(b)
            w = r.open(a); w.trash_section('scene', s2, confirmed=True); w.save(); w.close()
            toasts = []; orig = mw.toast; mw.toast = lambda t: toasts.append(t)
            mw.open_work(a); mw.toast = orig
            self.assertEqual(mw.editor.scene, s1); self.assertTrue(any('같은 회차' in t for t in toasts))
            # 홈 오른쪽 메뉴: 작품별 재정의·위치 기록 지우기 (원고 보존)
            mw.go('home'); mw.home.set_open_target(a, 'characters'); self.assertEqual(st.get('work_open_target')[a], 'characters')
            mw.home.forget_position(a); self.assertNotIn(a, st.get('work_pos'))
            w = r.open(a); self.assertEqual(len([s for e in w.episodes() for s in w.scenes(e['id'])]), 2); w.close()
            mw.go('settings'); sp = mw.pages['settings']; sp.cats.setCurrentRow(0); app.processEvents()
            self.assertEqual(sp.open_target.count(), len(workpos.TARGETS))
            sp.open_target.setCurrentIndex(sp.open_target.findData('episodes')); self.assertEqual(st.get('open_target'), 'episodes')
            mw.grab().save(os.path.join(os.environ.get('DRAMA_SHOT_DIR') or tempfile.mkdtemp(), 'settings_open_target.png'))
            sp.open_target.setCurrentIndex(0)
            # 창 크기/위치는 공통 설정
            mw.setGeometry(50, 60, 1100, 700); app.processEvents(); mw.close()
            g = st.get('window_geom'); self.assertEqual(len(g), 5); self.assertEqual(g[2:4], [1100, 700])
            mw2 = app_main.MainWindow(r, DeviceSettings()); app.processEvents()
            from PySide6.QtGui import QGuiApplication
            scr = [(q.x(), q.y(), q.width(), q.height()) for q in (x.availableGeometry() for x in QGuiApplication.screens())]
            ex = workpos.place_geom(g, scr); gg = mw2.geometry()
            self.assertEqual((gg.x(), gg.y(), gg.width(), gg.height()), ex[:4]); self.assertLessEqual(gg.width(), 1100)   # 화면 안으로 배치
            self.assertEqual(mw2.editor.scene, s1)                                                           # 시작 시 마지막 작품, 기록 없으면 첫 씬
            mw2.close()
            text = (Path(sdir) / 'device.json').read_text(encoding='utf-8')
            self.assertNotIn('가상', text); self.assertNotIn('S#', text)                                     # 평문 설정에 작품 글자 없음
        finally:
            QInputDialog.getItem = saved


if __name__ == '__main__':
    unittest.main()
