"""v1.84 집필 보조 분량 비교·복선 집계(10, 07): 회차별 분량 나란히 보기(판정·권장 없음), 복선 상태·위치 집계와 규칙 확인 문구(상태 자동 변경 없음). 가상 데이터만."""
import os, tempfile, unittest
from pathlib import Path
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
from app_store import StudioCatalog, FolderPassword
import writeaid


def make(r):
    wid = r.create('가상 분량 복선', '웹드라마'); w = r.open(wid); a = w.add_character('가상 가람')
    e1 = w.add_episode('1회'); e2 = w.add_episode('2회'); e3 = w.add_episode('3회')
    s1 = w.add_scene(e1, 'S#1'); s2 = w.add_scene(e1, 'S#2'); s3 = w.add_scene(e2, 'S#3'); s4 = w.add_scene(e2, 'S#4')
    w.sync_scene(s1, [{'kind': 'action', 'body': '가상 지문 하나'}, {'kind': 'dialogue', 'body': '가상 대사', 'speaker': a}])   # 공백 제외 6 + 4
    w.sync_scene(s3, [{'kind': 'dialogue', 'body': '가상가상가상가상가상', 'speaker': a}])                                       # 10
    f = {}
    f['ok'] = w.add_material('복선', '가상 반지', data={'status': '회수', 'planted': s1, 'payoff': s3, 'payoff_plan': '2회 예정'})
    f['nopay'] = w.add_material('복선', '가상 편지', data={'status': '회수', 'planted': s2})
    f['open'] = w.add_material('복선', '가상 열쇠', data={'status': '미회수', 'planted': s3, 'payoff': s4})
    f['back'] = w.add_material('복선', '가상 사진', data={'status': '보류', 'planted': s3, 'payoff': s1}, secret=True)
    f['none'] = w.add_material('복선', '가상 소문', data={'status': '미회수'})
    w.save(); w.close(); return wid, (e1, e2, e3), (s1, s2, s3, s4), f


class Data(unittest.TestCase):
    def setUp(self):
        d = tempfile.mkdtemp(); FolderPassword.initialise(d, 'pw-synthetic'); self.r = StudioCatalog(d, 'pw-synthetic')
        self.wid, self.e, self.s, self.f = make(self.r); self.w = self.r.open(self.wid)

    def tearDown(self): self.w.close()

    def test_volume(self):
        rows, avg = writeaid.volume_compare(self.w)
        self.assertEqual([(r['title'], r['scenes'], r['chars_ns'], r['dialogue_ns'], r['action_ns']) for r in rows],
                         [('1회', 2, 10, 4, 6), ('2회', 2, 10, 10, 0), ('3회', 0, 0, 0, 0)])
        self.assertEqual(avg, 10.0)                                                     # 빈 회차는 평균에서 뺌
        self.assertEqual([r['vs_avg'] for r in rows], [100, 100, None]); self.assertEqual(rows[0]['dialogue_pct'], 40.0)
        self.assertEqual(rows[0]['chars'], len('가상 지문 하나') + len('가상 대사'))

    def test_foreshadow(self):
        s1, s2, s3, s4 = self.s
        rows, sm, by_ep = writeaid.foreshadow_report(self.w)
        by = {r['title']: r for r in rows}
        self.assertEqual([r['title'] for r in rows], ['가상 반지', '가상 편지', '가상 열쇠', '가상 사진', '가상 소문'])   # 등록 위치 원고 순, 미지정 마지막
        self.assertEqual((by['가상 반지']['gap'], by['가상 반지']['notes']), (1, []))
        self.assertEqual(by['가상 편지']['notes'], ['회수 위치 미지정'])
        self.assertEqual((by['가상 열쇠']['gap'], by['가상 열쇠']['notes']), (0, ['회수 위치가 있는데 상태가 미회수']))
        self.assertEqual((by['가상 사진']['gap'], by['가상 사진']['notes']), (-1, ['회수 위치가 등록 위치보다 앞']))
        self.assertEqual(by['가상 반지']['planted_label'], '1회 · S#1')
        self.assertEqual({k: sm[k] for k in ('미회수', '회수', '보류', 'unplaced', 'notes')}, {'미회수': 2, '회수': 2, '보류': 1, 'unplaced': 1, 'notes': 3})
        self.assertEqual([(e['title'], e['미회수'], e['회수'], e['보류']) for e in by_ep], [('1회', 0, 2, 0), ('2회', 1, 0, 1)])
        self.assertEqual(len(writeaid.foreshadow_report(self.w, include_secret=False)[0]), 4)
        # 씬을 지우면 '지워진 씬' — 상태는 그대로
        self.w.trash_section('scene', s4, confirmed=True)
        by = {r['title']: r for r in writeaid.foreshadow_report(self.w)[0]}
        self.assertIn('회수 위치의 씬이 지워짐', by['가상 열쇠']['notes']); self.assertEqual((by['가상 열쇠']['status'], by['가상 열쇠']['payoff_label']), ('미회수', '(지워진 씬)'))
        self.assertEqual(self.w.material(self.f['open'])['data']['status'], '미회수')       # 자동 변경 없음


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
        import app_main, ui_writeaid
        from device_settings import DeviceSettings
        app = app_main.make_app(['x'])
        d = tempfile.mkdtemp(); FolderPassword.initialise(d, 'pw-synthetic'); r = StudioCatalog(d, 'pw-synthetic')
        wid, e, s, f = make(r)
        st = DeviceSettings(); st.set('data_folder', d)
        mw = app_main.MainWindow(r, st); mw.resize(1500, 950); mw.show(); app.processEvents()
        saved = ui_writeaid.WriteAidDialog.exec
        try:
            mw.open_work(wid)
            def ex(dlg):
                dlg.resize(1000, 660); names = [dlg.tabs.tabText(i) for i in range(dlg.tabs.count())]
                self.assertIn('분량 비교', names); self.assertIn('복선 집계', names)
                dlg.tabs.setCurrentIndex(names.index('분량 비교')); app.processEvents()
                self.assertEqual(dlg.vol.rowCount(), 3); self.assertEqual(dlg.vol.item(2, 8).text(), '-'); self.assertIn('10', dlg.vol_avg.text())
                dlg.vol_basis.setCurrentIndex(dlg.vol_basis.findData('scenes')); self.assertEqual([i[2] for i in dlg.vol_chart.items], [2, 2, 0])
                dlg.vol_basis.setCurrentIndex(0); app.processEvents(); dlg.grab().save(os.path.join(out, 'writeaid_volume.png'))
                dlg.tabs.setCurrentIndex(names.index('복선 집계')); app.processEvents()
                self.assertEqual(dlg.fs.rowCount(), 5); self.assertIn('미회수 2', dlg.fs_sum.text()); self.assertEqual(dlg.fs_ep.rowCount(), 2)
                self.assertEqual(dlg.fs.item(3, 0).text(), '가상 사진 (비밀)'); self.assertEqual(dlg.fs.item(3, 5).text(), '1회 앞')
                dlg.fs_secret.setChecked(False); self.assertEqual(dlg.fs.rowCount(), 4); dlg.fs_secret.setChecked(True)
                dlg.fs_filter.setCurrentIndex(dlg.fs_filter.findData('notes')); self.assertEqual(dlg.fs.rowCount(), 3)
                dlg.fs_filter.setCurrentIndex(0); app.processEvents(); dlg.grab().save(os.path.join(out, 'writeaid_foreshadow.png'))
                dlg.fs.selectRow(0); dlg.open_foreshadow(4); return 0                                # 회수 위치 열기
            ui_writeaid.WriteAidDialog.exec = ex
            mw.go('records'); mw.records.write_aid()
            self.assertEqual(mw.editor.scene, s[2])
            mw.flush_all(); mw.close(); st.save()
            self.assertNotIn('가상', (Path(sdir) / 'device.json').read_text(encoding='utf-8'))
        finally:
            ui_writeaid.WriteAidDialog.exec = saved


if __name__ == '__main__':
    unittest.main()
