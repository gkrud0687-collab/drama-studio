"""v1.96 회차 관리 보강(06, 05-3): 선택 회차 뒤에 추가, 회차 검색·상태 필터, 회차 복제 선택(원고·정보),
목표 글자 수·목표 분량 대비, 여러 씬 상태·태그 일괄 변경. 가상 데이터만."""
import os, tempfile, unittest
from pathlib import Path
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
from app_store import StudioCatalog, FolderPassword


class Data(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(); FolderPassword.initialise(self.d, 'pw-synthetic'); self.r = StudioCatalog(self.d, 'pw-synthetic')
        self.wid = self.r.create('가상 회차', '웹드라마'); self.w = w = self.r.open(self.wid)
        self.e1 = w.add_episode('1회'); self.e2 = w.add_episode('2회')
        self.s1 = w.add_scene(self.e1, 'S#1'); self.s2 = w.add_scene(self.e1, 'S#2')
        w.sync_scene(self.s1, [{'kind': 'action', 'body': '가상 지문 열 글자입니다'}])

    def tearDown(self):
        try: self.w.close()
        except Exception: pass

    def test_insert_after(self):
        w = self.w
        n = w.insert_episode('가운데', self.e1); self.assertEqual([e['id'] for e in w.episodes()], [self.e1, n, self.e2])
        m = w.insert_episode('끝'); self.assertEqual(w.episodes()[-1]['id'], m)
        w.trash_section('episode', self.e2, confirmed=True)
        k = w.insert_episode('휴지통 뒤', self.e2); self.assertEqual(w.episodes()[-1]['id'], k)        # 휴지통 회차면 맨 뒤

    def test_search_filter(self):
        w = self.w
        w.update_episode(self.e1, meta={'summary': '가상 첫 만남', 'tags': ['봄'], 'status': '집필 중'})
        w.update_episode(self.e2, meta={'memo': '가상 이별', 'number': '2A'})
        self.assertEqual(w.search_episodes('만남'), [self.e1]); self.assertEqual(w.search_episodes('봄'), [self.e1])
        self.assertEqual(w.search_episodes('2A'.lower()), [self.e2]); self.assertEqual(w.search_episodes('가상 이별'), [self.e2])
        self.assertEqual(w.search_episodes('가상 만남'), [self.e1])                                   # 여러 낱말 모두 포함
        self.assertEqual(w.search_episodes('', '집필 중'), [self.e1]); self.assertEqual(w.search_episodes('', '기획 중'), [self.e2])
        self.assertEqual(w.search_episodes(''), [self.e1, self.e2])

    def test_duplicate_options(self):
        w = self.w
        w.update_episode(self.e1, meta={'summary': '가상 요약', 'target_minutes': 60})
        w.update_scene_info(self.s1, meta={'place': '가상 거리', 'number': '1A'})
        a = w.duplicate_episode(self.e1, body=False, info=False)
        sc = w.scenes(a); self.assertEqual([s['heading'] for s in sc], ['S#1', 'S#2'])
        self.assertEqual(w.blocks(sc[0]['id']), []); self.assertEqual(w.episode_meta(a), {})
        self.assertEqual(sc[0]['meta'], {'number': '1A'})                                               # 번호는 항상 유지
        b = w.duplicate_episode(self.e1)
        self.assertEqual(w.episode_meta(b)['target_minutes'], 60); self.assertEqual(w.scenes(b)[0]['meta']['place'], '가상 거리')
        self.assertEqual(len(w.blocks(w.scenes(b)[0]['id'])), 1)
        self.assertEqual([e['id'] for e in w.episodes()], [self.e1, b, a, self.e2])

    def test_progress(self):
        w = self.w
        p = w.episode_target(self.e1); self.assertIsNone(p['chars_pct']); self.assertIsNone(p['minutes_pct'])
        w.update_episode(self.e1, meta={'target_chars': 26, 'target_minutes': 10})
        p = w.episode_target(self.e1, 5.0); self.assertEqual((p['chars'], p['chars_pct'], p['minutes_pct']), (13, 50, 50))
        self.assertIsNone(w.episode_target(self.e1, None)['minutes_pct'])                          # 예상 미산정이면 비교 안 함
        with self.assertRaises(ValueError): w.update_episode(self.e1, meta={'target_minutes': -1})

    def test_bulk(self):
        w = self.w
        w.update_scene_info(self.s1, meta={'tags': ['낮', '가상']})
        before = w.blocks(self.s1)
        self.assertEqual(w.bulk_scene_meta([self.s1, self.s2], status='완료', add_tags=['수정'], remove_tags=['낮']), 2)
        self.assertEqual(w.scene_meta(self.s1)['tags'], ['가상', '수정']); self.assertEqual(w.scene_meta(self.s2)['tags'], ['수정'])
        self.assertEqual({w.scene_meta(x)['status'] for x in (self.s1, self.s2)}, {'완료'})
        self.assertEqual(w.blocks(self.s1), before)                                                    # 원고 그대로
        self.assertEqual(w.bulk_scene_meta([self.s1], status='완료'), 0)                              # 바뀐 것 없음
        self.assertEqual(w.bulk_scene_meta([self.s1, self.s2], remove_tags=['수정']), 2); self.assertNotIn('tags', w.scene_meta(self.s2))
        with self.assertRaises(ValueError): w.bulk_scene_meta(['0' * 32], status='완료')
        with self.assertRaises(ValueError): w.bulk_scene_meta([self.s1], status='  ')


try:
    import PySide6  # noqa
    HAVE_QT = True
except ImportError:
    HAVE_QT = False


@unittest.skipUnless(HAVE_QT, 'PySide6 not installed')
class Ui(unittest.TestCase):
    def test_page(self):
        os.environ['DRAMA_STUDIO_SETTINGS_DIR'] = sdir = tempfile.mkdtemp()
        out = os.environ.get('DRAMA_SHOT_DIR') or tempfile.mkdtemp()
        import app_main, ui_sections
        from device_settings import DeviceSettings
        from PySide6.QtWidgets import QDialog
        from PySide6.QtCore import Qt
        app = app_main.make_app(['x'])
        d = tempfile.mkdtemp(); FolderPassword.initialise(d, 'pw-synthetic'); r = StudioCatalog(d, 'pw-synthetic')
        wid = r.create('가상 회차 화면', '웹드라마'); w = r.open(wid)
        e1 = w.add_episode('1회'); e2 = w.add_episode('2회'); s1 = w.add_scene(e1, 'S#1. 가상 거리'); s2 = w.add_scene(e1, 'S#2. 가상 카페')
        w.sync_scene(s1, [{'kind': 'action', 'body': '가상 지문'}]); w.update_episode(e1, meta={'summary': '가상 만남', 'target_chars': 10, 'target_minutes': 30})
        w.save(); w.close()
        st = DeviceSettings(); st.set('data_folder', d); st.set('last_work', wid)
        mw = app_main.MainWindow(r, st); mw.resize(1600, 1000); mw.show(); app.processEvents()
        saved = QDialog.exec
        try:
            mw.go('episodes'); p = mw.episodes; app.processEvents()
            # 선택 회차 뒤에 추가
            p.select('episode', e1); p.add_episode()
            ids = [x['id'] for x in mw.work.episodes()]; self.assertEqual(ids[0], e1); self.assertEqual(ids[2], e2)
            new = ids[1]; self.assertEqual(mw.work.episodes()[1]['title'], '새 회차'); self.assertEqual(p.sel, ('episode', new))
            # 회차 검색
            p.ep_search.setText('만남'); app.processEvents()
            self.assertEqual([p.ep_cards.item(i).data(Qt.UserRole) for i in range(p.ep_cards.count())], [e1])
            self.assertEqual(p.ep_table.rowCount(), 1); self.assertIn('%', p.ep_table.item(0, 5).text())
            self.assertIn('예상 미산정', p.ep_table.item(0, 6).text())
            p.ep_search.setText(''); p.ep_filter.setCurrentIndex(p.ep_filter.findData('완료')); app.processEvents()
            self.assertEqual(p.ep_table.rowCount(), 0)
            p.ep_filter.setCurrentIndex(0); app.processEvents(); self.assertEqual(p.ep_table.rowCount(), 3)
            # 목표 분량 입력
            p.select('episode', e2); p.f_minutes.setValue(45); p.apply()
            self.assertEqual(mw.work.episode_meta(e2)['target_minutes'], 45)
            p.select('episode', e1); self.assertEqual(p.f_minutes.value(), 30); self.assertIn('목표 글자 수 대비', p.f_stats.text())
            self.assertIn('미산정', p.f_stats.text())
            # 복제 선택: 원고 빼고
            def dup_exec(dlg):
                from PySide6.QtWidgets import QCheckBox
                dlg.findChildren(QCheckBox)[0].setChecked(False); return QDialog.Accepted
            QDialog.exec = dup_exec
            p.select('episode', e1); p.dup_episode(); dup = p.sel[1]
            self.assertEqual([x['id'] for x in mw.work.episodes()][1], dup)
            self.assertEqual([len(mw.work.blocks(s['id'])) for s in mw.work.scenes(dup)], [0, 0])
            self.assertEqual(mw.work.episode_meta(dup)['summary'], '가상 만남')
            # 씬 일괄 변경
            p.episode = e1; p.sc_view.setCurrentIndex(1); app.processEvents(); p.fill_scenes()
            p.sc_table.selectAll(); self.assertEqual(set(p.selected_scenes()), {s1, s2})
            def bulk_exec(dlg):
                dlg.st.setCurrentIndex(dlg.st.findData('수정 중')); dlg.add.setText('가상 태그, 다시'); return QDialog.Accepted
            QDialog.exec = bulk_exec; p.bulk_scenes()
            for s in (s1, s2):
                m = mw.work.scene_meta(s); self.assertEqual(m['status'], '수정 중'); self.assertEqual(m['tags'], ['가상 태그', '다시'])
            QDialog.exec = saved
            p.sc_view.setCurrentIndex(0); p.ep_view.setCurrentIndex(2); p.select('episode', e1); app.processEvents()
            mw.grab().save(os.path.join(out, 'episodes_manage.png'))
            mw.flush_all(); mw.close(); st.save()
            self.assertNotIn('가상', (Path(sdir) / 'device.json').read_text(encoding='utf-8'))
        finally:
            QDialog.exec = saved; mw.close()


if __name__ == '__main__':
    unittest.main()
