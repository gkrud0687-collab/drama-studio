"""v1.46 회차·씬 관리 데이터 (synthetic data only)."""
import tempfile, unittest
from app_store import StudioCatalog


class SectionTests(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory(); self.r = StudioCatalog(self.t.name, 'pw-synthetic')
        self.id = self.r.create('가상 회차 작품', '일반 방송 드라마'); self.w = self.r.open(self.id)
        w = self.w; self.c = w.add_character('가상인물 가')
        self.e1 = w.add_episode('1회'); self.e2 = w.add_episode('2회')
        self.s = [w.add_scene(self.e1, f'S#{i}. 가상 장소 {i}') for i in range(1, 5)]
        w.sync_scene(self.s[0], [{'id': None, 'kind': 'dialogue', 'body': '가상 대사 하나', 'speaker': self.c, 'label': ''},
                                 {'id': None, 'kind': 'action', 'body': '가상 지문', 'speaker': None, 'label': ''}])

    def tearDown(self):
        self.w.close(); self.t.cleanup()

    def ids(self, ep): return [s['id'] for s in self.w.scenes(ep)]

    def test_reorder_keeps_ids_blocks_and_auto_numbers(self):
        w = self.w; blocks = [b[0] for b in w.blocks(self.s[0])]
        w.update_scene_info(self.s[2], meta={'number': '2A'})
        w.reorder_scenes(self.e1, [self.s[3], self.s[0], self.s[1], self.s[2]])
        self.assertEqual(self.ids(self.e1), [self.s[3], self.s[0], self.s[1], self.s[2]])
        self.assertEqual([b[0] for b in w.blocks(self.s[0])], blocks)
        nums, warn = w.numbering(self.e1)
        self.assertEqual([n[1] for n in nums], ['1', '2', '3', '2A'])
        with self.assertRaises(ValueError): w.reorder_scenes(self.e1, self.s[:3])
        with self.assertRaises(ValueError): w.reorder_scenes(self.e1, [self.s[0]] * 4)
        w.save(); w.close(); self.w = self.r.open(self.id)
        self.assertEqual(self.ids(self.e1)[0], self.s[3])

    def test_number_warnings(self):
        w = self.w
        w.update_scene_info(self.s[1], meta={'number': '1'}); w.update_scene_info(self.s[3], meta={'number': '9'})
        _, warn = w.numbering(self.e1)
        kinds = {k for k, *_ in warn}; self.assertEqual(kinds, {'duplicate', 'missing'})
        with self.assertRaises(ValueError): w.update_scene_info(self.s[1], meta={'number': '<script>'})

    def test_move_between_episodes_needs_confirmation_and_preserves(self):
        w = self.w; blocks = [b[0] for b in w.blocks(self.s[0])]
        with self.assertRaises(PermissionError): w.move_scene_to(self.s[0], self.e2)
        w.move_scene_to(self.s[0], self.e2, confirmed=True)
        self.assertEqual(self.ids(self.e2), [self.s[0]]); self.assertEqual(len(self.ids(self.e1)), 3)
        self.assertEqual([b[0] for b in w.blocks(self.s[0])], blocks)
        self.assertEqual(w.blocks(self.s[0])[0][2], self.c, 'speaker link kept')
        w.move_scene_to(self.s[1], self.e1, 0)   # same-episode move needs no confirmation
        self.assertEqual(self.ids(self.e1)[0], self.s[1])

    def test_duplicate_scene_options_and_episode(self):
        w = self.w
        w.update_scene_info(self.s[0], meta={'place': '가상 카페', 'planned': [self.c], 'number': '7', 'tags': ['가상']})
        a = w.duplicate_scene_into(self.s[0])
        self.assertEqual(self.ids(self.e1)[1], a, 'copy placed right after original')
        self.assertEqual([b[4] for b in w.blocks(a)], [b[4] for b in w.blocks(self.s[0])])
        self.assertNotEqual({b[0] for b in w.blocks(a)} & {b[0] for b in w.blocks(self.s[0])}, {b[0] for b in w.blocks(self.s[0])})
        self.assertNotIn('number', w.scene_meta(a))
        b = w.duplicate_scene_into(self.s[0], body=False, planned=False)
        self.assertEqual(w.blocks(b), []); self.assertNotIn('planned', w.scene_meta(b)); self.assertEqual(w.scene_meta(b)['place'], '가상 카페')
        ne = w.duplicate_episode(self.e1)
        self.assertEqual([e['id'] for e in w.episodes()], [self.e1, ne, self.e2])
        self.assertEqual(len(w.scenes(ne)), len(w.scenes(self.e1)))
        self.assertTrue(set(self.ids(ne)).isdisjoint(self.ids(self.e1)))
        self.assertEqual(w.episode_stats(ne)['chars'], w.episode_stats(self.e1)['chars'])

    def test_status_manual_colors_and_stats(self):
        w = self.w
        w.update_scene_info(self.s[0], meta={'status': '완료'}); w.update_episode(self.e1, meta={'status': '집필 중', 'target_chars': 30000})
        self.assertEqual(w.episode_stats(self.e1)['done_scenes'], 1)
        st = w.scene_stats(self.s[0]); self.assertEqual((st['dialogues'], st['actual']), (1, [self.c]))
        self.assertEqual(w.status_colors()['집필 중'], '#EED583')
        w.set_status_color('집필 중', '#112233'); self.assertEqual(w.status_colors()['집필 중'], '#112233')
        with self.assertRaises(ValueError): w.set_status_color('집필 중', 'red')
        w.reset_status_colors(); self.assertEqual(w.status_colors()['집필 중'], '#EED583')
        with self.assertRaises(ValueError): w.update_scene_info(self.s[0], meta={'planned': ['0' * 32]})
        with self.assertRaises(ValueError): w.update_scene_info(self.s[0], meta={'unknown': 'x'})
        with self.assertRaises(ValueError): w.update_episode(self.e1, meta={'target_chars': -1})

    def test_trash_impact_and_search(self):
        w = self.w
        self.assertEqual(w.trash_impact('episode', self.e1)['scenes'], 4)
        self.assertEqual(w.trash_impact('scene', self.s[0])['blocks'], 2)
        w.update_scene_info(self.s[2], meta={'memo': '가상 복선 메모', 'status': '보류'})
        self.assertEqual(w.search_sections('복선'), [self.s[2]])
        self.assertEqual(w.search_sections('', status='보류'), [self.s[2]])


import os
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
try:
    import PySide6  # noqa
    HAVE_QT = True
except ImportError:
    HAVE_QT = False


@unittest.skipUnless(HAVE_QT, 'PySide6 not installed')
class SectionsUi(unittest.TestCase):
    def test_views_reorder_detail_and_settings(self):
        os.environ['DRAMA_STUDIO_SETTINGS_DIR'] = tempfile.mkdtemp()
        out = os.environ.get('DRAMA_SHOT_DIR') or tempfile.mkdtemp()
        import app_main, core, ui_sections
        from app_store import FolderPassword
        from device_settings import DeviceSettings
        from PySide6.QtCore import Qt
        asked = []; orig_q = ui_sections.QMessageBox.question; orig_w = ui_sections.QMessageBox.warning
        ui_sections.QMessageBox.question = staticmethod(lambda *a, **k: (asked.append(a[2]), ui_sections.QMessageBox.Yes)[1])
        ui_sections.QMessageBox.warning = staticmethod(lambda *a, **k: asked.append(a[2]))
        try:
            app = app_main.make_app(['x'])
            data = tempfile.mkdtemp(); PW = 'synthetic-pw-sec'
            FolderPassword.initialise(data, PW); st = StudioCatalog(data, PW)
            wid = st.create('가상 회차 화면', '일반 방송 드라마'); w = st.open(wid)
            a = w.add_character('가상인물 가'); b = w.add_character('가상인물 나')
            eps = [w.add_episode(f'{i}회 · 가상') for i in (1, 2, 3)]
            places = ['가상 카페', '가상 옥상', '가상 사무실', '가상 카페', '가상 거리']
            sc = []
            for i, pl in enumerate(places):
                s = w.add_scene(eps[0], f'S#{i + 1}. {pl}'); sc.append(s)
                w.update_scene_info(s, meta={'place': pl, 'time': '낮' if i % 2 else '밤', 'io': '내부', 'status': ['미작성', '집필 중', '초고', '완료', '보류'][i],
                                             'summary': f'가상 요약 {i + 1}', 'memo': '가상 복선' if i == 2 else '', 'planned': [b]})
            w.sync_scene(sc[0], [{'id': None, 'kind': 'dialogue', 'body': '가상 대사', 'speaker': a, 'label': ''}])
            w.update_episode(eps[0], meta={'status': '집필 중', 'target_chars': 20000, 'summary': '가상 1회 줄거리'}); w.update_episode(eps[1], meta={'status': '기획 중'})
            w.save(); w.close()
            settings = DeviceSettings(); settings.set('data_folder', data)
            mw = app_main.MainWindow(st, settings); mw.resize(1920, 1080); mw.show(); app.processEvents()
            mw.open_work(wid, go_editor=False); mw.open_scene(sc[0]); mw.go('episodes'); app.processEvents()
            p = mw.episodes
            self.assertEqual(p.ep_cards.count(), 3); self.assertEqual(p.sc_cards.count(), 5)
            self.assertTrue(p.sc_cards.item(0).data(ui_sections.DATA)['current'], 'current writing scene highlighted')
            mw.grab().save(os.path.join(out, 'sections_story.png'))
            # simulate drag-reorder result and move buttons
            p.scenes_reordered([sc[4], sc[0], sc[1], sc[2], sc[3]])
            self.assertEqual([s['id'] for s in mw.work.scenes(eps[0])][0], sc[4])
            p.select('scene', sc[4]); p.shift_scene(1)
            self.assertEqual([s['id'] for s in mw.work.scenes(eps[0])][:2], [sc[0], sc[4]])
            # detail apply: custom number + status
            p.select('scene', sc[1]); p.f_number.setText('2A'); p.f_status.setCurrentText('수정 중'); p.apply()
            self.assertEqual(mw.work.scene_meta(sc[1])['number'], '2A'); self.assertEqual(mw.work.scene_meta(sc[1])['status'], '수정 중')
            self.assertEqual(mw.work.scene_meta(sc[1])['planned'], [b])
            p.select('scene', sc[1]); p.f_title.setText(''); p.apply(); self.assertTrue(asked and '입력값' in asked[-1])
            # filter limits reorder
            p.search.setText('복선'); app.processEvents(); self.assertEqual(p.sc_cards.count(), 1)
            self.assertEqual(p.sc_cards.dragDropMode(), ui_sections.QAbstractItemView.NoDragDrop); p.search.setText('')
            # move to other episode with impact confirmation
            asked.clear(); p.select('scene', sc[0])
            orig_item = ui_sections.QInputDialog.getItem
            ui_sections.QInputDialog.getItem = staticmethod(lambda *a, **k: ('2회 · 가상', True))
            try: p.move_scene_other()
            finally: ui_sections.QInputDialog.getItem = orig_item
            self.assertIn('원고 1블록', asked[-1])
            self.assertEqual([s['id'] for s in mw.work.scenes(eps[1])], [sc[0]])
            # trash shows impact
            asked.clear(); p.episode = eps[0]; p.refresh(); p.select('episode', eps[0]); p.trash('episode'); self.assertIn('씬 4개', asked[-1])
            self.assertEqual(len(mw.work.episodes()), 2)
            # views + device settings
            for i in range(3):
                p.ep_view.setCurrentIndex(i); p.sc_view.setCurrentIndex(i); app.processEvents()
            p.ep_view.setCurrentIndex(1); p.sc_view.setCurrentIndex(1); p.size.setCurrentIndex(2); app.processEvents()
            self.assertEqual((settings.get('episode_view'), settings.get('scene_view'), settings.get('card_size')), ('board', 'table', 'large'))
            mw.work.restore_section('episode', eps[0]); p.episode = eps[0]; p.refresh(); app.processEvents()
            mw.grab().save(os.path.join(out, 'sections_board_table.png'))
            self.assertEqual(p.board_lists['집필 중'].count(), 1)
            p.ep_view.setCurrentIndex(0); p.sc_view.setCurrentIndex(0); p.size.setCurrentIndex(1); settings.set('mode', 'dark'); mw.apply_theme(); p.refresh(); app.processEvents()
            mw.grab().save(os.path.join(out, 'sections_story_dark.png'))
            self.assertTrue(mw.flush_all()); mw.close()
        finally:
            ui_sections.QMessageBox.question = orig_q; ui_sections.QMessageBox.warning = orig_w
            core.STRICT = False


if __name__ == '__main__':
    unittest.main()
