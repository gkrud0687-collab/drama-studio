"""v1.57 대사 유형 수동 지정(04-2·3-6)·대사 필터. 가상 데이터만."""
import os, tempfile, unittest
from pathlib import Path
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
import dialogue_types
from app_store import StudioCatalog, FolderPassword


class Base(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(); FolderPassword.initialise(self.d, 'pw-synthetic'); self.r = StudioCatalog(self.d, 'pw-synthetic')
        self.wid = self.r.create('가상 유형 작품', '웹드라마'); self.w = w = self.r.open(self.wid)
        self.a = w.add_character('가상 가람'); self.e1 = w.add_episode('1회'); self.e2 = w.add_episode('2회')
        self.s1 = w.add_scene(self.e1, 'S#1'); self.s2 = w.add_scene(self.e2, 'S#2')

    def tearDown(self):
        try: self.w.close()
        except Exception: pass


class Data(Base):
    def test_candidates_match_original(self):
        # 04-2·3-6 원문 후보 13종 그대로 (순서 포함)
        self.assertEqual([n for _, n in dialogue_types.DTYPES], ['일반', '독백', '내레이션', '전화', 'O.S.', 'V.O.', '문자', '방송', '회상', '상상', '동시', '외국어', '기타'])
        self.assertEqual(dialogue_types.mark(''), ''); self.assertEqual(dialogue_types.mark('os'), ' (O.S.)'); self.assertEqual(dialogue_types.clean('???'), '')

    def test_store_keep_and_validate(self):
        w = self.w
        ids = w.sync_scene(self.s1, [{'kind': 'dialogue', 'body': '가상 전화 대사', 'speaker': self.a, 'dtype': 'phone'},
                                     {'kind': 'action', 'body': '가상 지문'}])
        self.assertEqual(w.blocks(self.s1)[0][5], 'phone'); self.assertEqual(w.blocks(self.s1)[0][4], '가상 전화 대사')     # 글자 그대로
        # 유형을 주지 않는 다른 기능(찾기·바꾸기·교체 등)은 기존 유형을 지우지 않음
        w.sync_scene(self.s1, [{'id': ids[0], 'kind': 'dialogue', 'body': '가상 전화 대사 2', 'speaker': self.a}, {'id': ids[1], 'kind': 'action', 'body': '가상 지문'}])
        self.assertEqual(w.blocks(self.s1)[0][5], 'phone')
        sid = w.swap_line(ids[0], '가상 바뀐 대사', approved=True); self.assertEqual(w.blocks(self.s1)[0][5], 'phone'); w.undo_swap(sid)
        with self.assertRaises(ValueError): w.sync_scene(self.s1, [{'kind': 'dialogue', 'body': 'x', 'speaker': self.a, 'dtype': '추천'}])
        with self.assertRaises(ValueError): w.sync_scene(self.s1, [{'kind': 'action', 'body': 'x', 'dtype': 'os'}])
        self.assertEqual(len(w.blocks(self.s1)), 2)                                             # 실패 시 그대로
        # 대사가 지문으로 바뀌면 유형도 비움
        w.sync_scene(self.s1, [{'id': ids[0], 'kind': 'action', 'body': '가상 전화 대사 2'}, {'id': ids[1], 'kind': 'action', 'body': '가상 지문'}])
        self.assertEqual(w.blocks(self.s1)[0][5], '')
        w.save(); w.close(); self.w = w = self.r.open(self.wid); self.assertEqual(w.blocks(self.s1)[0][1], 'action')

    def test_filters_and_output(self):
        w = self.w
        w.sync_scene(self.s1, [{'kind': 'dialogue', 'body': '가상 하나', 'speaker': self.a, 'dtype': 'os'}, {'kind': 'dialogue', 'body': '가상 둘', 'speaker': self.a}])
        w.sync_scene(self.s2, [{'kind': 'dialogue', 'body': '가상 셋', 'speaker': self.a, 'dtype': 'os'}])
        self.assertEqual([d['body'] for d in w.dialogues(self.a, dtype='os')], ['가상 하나', '가상 셋'])
        self.assertEqual([d['body'] for d in w.dialogues(self.a, dtype='')], ['가상 둘'])
        self.assertEqual([d['body'] for d in w.dialogues(self.a, episode=self.e2)], ['가상 셋'])
        self.assertEqual([d['body'] for d in w.dialogues(self.a, '하나', self.e1, 'os')], ['가상 하나'])
        with self.assertRaises(ValueError): w.dialogues(self.a, dtype='nope')
        before = [w.blocks(s) for s in (self.s1, self.s2)]
        txt = w.text_with_template(w.template('builtin:1'))
        self.assertIn('가상 가람 (O.S.)', txt); self.assertIn('가상 가람\t가상 둘', txt.replace('가상 가람 (O.S.)', ''))
        self.assertEqual(before, [w.blocks(s) for s in (self.s1, self.s2)])                     # 출력은 원고를 바꾸지 않음

    def test_duplicate_scene_keeps_type(self):
        w = self.w; w.sync_scene(self.s1, [{'kind': 'dialogue', 'body': '가상 하나', 'speaker': self.a, 'dtype': 'vo'}])
        n = w.duplicate_scene_into(self.s1, self.e2); self.assertEqual(w.blocks(n)[0][5], 'vo')

    def test_no_auto_classification(self):
        src = Path(dialogue_types.__file__).read_text(encoding='utf-8')
        for bad in ('socket', 'http', 're.', 'import re', 'Counter'): self.assertNotIn(bad, src)


try:
    import PySide6  # noqa
    HAVE_QT = True
except ImportError:
    HAVE_QT = False


@unittest.skipUnless(HAVE_QT, 'PySide6 not installed')
class EditorUi(unittest.TestCase):
    def test_editor_assign_undo_filter(self):
        os.environ['DRAMA_STUDIO_SETTINGS_DIR'] = sdir = tempfile.mkdtemp()
        out = os.environ.get('DRAMA_SHOT_DIR') or tempfile.mkdtemp()
        import app_main
        from device_settings import DeviceSettings
        from PySide6.QtGui import QTextCursor
        app = app_main.make_app(['x'])
        d = tempfile.mkdtemp(); FolderPassword.initialise(d, 'pw-synthetic'); r = StudioCatalog(d, 'pw-synthetic')
        wid = r.create('가상 유형 화면', '웹드라마'); w = r.open(wid)
        a = w.add_character('가상 가람'); b = w.add_character('가상 가온'); e1 = w.add_episode('1회'); e2 = w.add_episode('2회')
        s1 = w.add_scene(e1, 'S#1. 가상 거실'); s2 = w.add_scene(e2, 'S#2. 가상 방송국')
        w.sync_scene(s1, [{'kind': 'action', 'body': '가상 전화벨이 울린다.'}, {'kind': 'dialogue', 'body': '가상 여보세요?', 'speaker': a},
                          {'kind': 'dialogue', 'body': '가상 나야.', 'speaker': b}])
        w.sync_scene(s2, [{'kind': 'dialogue', 'body': '가상 오늘의 소식입니다.', 'speaker': a}])
        w.save(); w.close()
        st = DeviceSettings(); st.set('data_folder', d); st.set('char_display', 'list'); st.set('char_group', 'none'); st.set('last_work', wid)
        mw = app_main.MainWindow(r, st); mw.resize(1600, 1000); mw.show(); app.processEvents()
        try:
            mw.open_scene(s1); pe = mw.editor; ed = pe.editor
            def goto(n):
                c = ed.textCursor(); c.movePosition(QTextCursor.Start)
                for _ in range(n): c.movePosition(QTextCursor.NextBlock)
                ed.setTextCursor(c); app.processEvents()
            goto(0); self.assertFalse(pe.dtype.isEnabled()); self.assertFalse(ed.set_dtype('os'))            # 지문에는 지정 안 됨
            goto(2); self.assertTrue(pe.dtype.isEnabled())
            pe.dtype.setCurrentIndex(pe.dtype.findData('phone')); pe.dtype.activated.emit(pe.dtype.currentIndex()); pe.flush()
            self.assertEqual(mw.work.blocks(s1)[2][5], 'phone'); self.assertEqual(mw.work.blocks(s1)[2][4], '가상 나야.')
            goto(1); self.assertEqual(pe.dtype.currentData(), ''); goto(2); self.assertEqual(pe.dtype.currentData(), 'phone')
            mw.refresh_reference(); self.assertIn('가상 가온 (전화): 가상 나야.', [mw.ref_lines.item(i).text() for i in range(mw.ref_lines.count())])
            app.processEvents(); mw.grab().save(os.path.join(out, 'editor_dialogue_type.png'))
            ed.undo(); pe.flush(); self.assertEqual(mw.work.blocks(s1)[2][5], '')                       # 실행 취소 한 단계
            ed.redo(); pe.flush(); self.assertEqual(mw.work.blocks(s1)[2][5], 'phone')
            ed.set_kind('action'); pe.flush(); self.assertEqual(mw.work.blocks(s1)[2][5], '')             # 지문으로 바꾸면 유형 해제
            ed.undo(); pe.flush(); self.assertEqual(mw.work.blocks(s1)[2][5], 'phone')
            mw.open_scene(s2); goto(0); ed.set_dtype('broadcast'); pe.flush()
            mw.open_scene(s1); goto(2); self.assertEqual(pe.dtype.currentData(), 'phone')                 # 다시 열어도 유지
            # 인물 '대사' 탭: 회차·유형 필터
            mw.go('characters'); pg = mw.characters; pg.list.setCurrentRow(0); self.assertEqual(pg.cid, a)
            ln = pg.lines; pg.tabs.setCurrentWidget(ln)
            self.assertEqual(ln.list.count(), 2)
            ln.ep.setCurrentIndex(ln.ep.findData(e2)); ln.fill_dialogues(); self.assertEqual(ln.list.count(), 1); self.assertIn('(방송)', ln.list.item(0).text())
            ln.ep.setCurrentIndex(0); ln.dt.setCurrentIndex(ln.dt.findData('')); ln.fill_dialogues(); self.assertEqual(ln.list.count(), 1)
            self.assertIn('가상 여보세요?', ln.list.item(0).text())
            app.processEvents(); mw.grab().save(os.path.join(out, 'character_lines_filter.png'))
            mw.flush_all(); mw.close(); st.save()
            self.assertNotIn('가상', (Path(sdir) / 'device.json').read_text(encoding='utf-8'))
        finally:
            mw.close()


if __name__ == '__main__':
    unittest.main()
