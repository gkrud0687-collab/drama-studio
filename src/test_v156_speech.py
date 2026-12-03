"""v1.56 시기별 프로필(3-2)·말투·호칭·대사 보관(3-6). 가상 데이터만."""
import io, os, tempfile, unittest, zipfile
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
from app_store import StudioCatalog, FolderPassword
import speech


class Base(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(); FolderPassword.initialise(self.d, 'pw-synthetic'); self.r = StudioCatalog(self.d, 'pw-synthetic')
        self.wid = self.r.create('가상 말투 작품', '웹드라마'); self.w = w = self.r.open(self.wid)
        self.a = w.add_character('가상 가람'); self.b = w.add_character('가상 가온')
        self.e1 = w.add_episode('1회'); self.e2 = w.add_episode('2회'); self.e3 = w.add_episode('3회')
        self.s1 = w.add_scene(self.e1, 'S#1'); self.s2 = w.add_scene(self.e2, 'S#2'); self.s3 = w.add_scene(self.e3, 'S#3')

    def tearDown(self):
        try: self.w.close()
        except Exception: pass


class Periods(Base):
    def test_periods_share_common(self):
        w = self.w; w.update_profile(self.a, {'C:직업': '가상 작가', 'D:성격': '차분함', 'A:성별': '여'})
        p = w.add_period(self.a, '어린 시절', {'C:직업': '학생', 'A:나이': '10'}, self.e1, self.e1)
        q = w.add_period(self.a, '10년 뒤', {'D:성격': '단단함'}, self.e2, '')
        self.assertEqual(w.profile_at(self.a, p)['C:직업'], '학생'); self.assertEqual(w.profile_at(self.a, p)['A:성별'], '여')     # 공통 공유
        self.assertEqual(w.profile_at(self.a)['C:직업'], '가상 작가')
        self.assertEqual((w.period_for_scene(self.a, self.s1), w.period_for_scene(self.a, self.s3)), (p, q))
        with self.assertRaises(ValueError): w.add_period(self.a, '이름 칸', {'A:이름': '다른 이름'})     # 이름·ID는 공통
        with self.assertRaises(ValueError): w.add_period(self.a, '역순', {}, self.e3, self.e1)
        w.update_profile(self.a, {'D:성격': '바뀐 공통'}); self.assertEqual(w.profile_at(self.a, q)['D:성격'], '단단함')
        w.move_period(q, -1); self.assertEqual([x['id'] for x in w.periods(self.a)], [q, p])
        with self.assertRaises(PermissionError): w.trash_period(p)
        w.trash_period(p, confirmed=True); self.assertEqual(len(w.periods(self.a)), 1)
        w.save(); w.close(); self.w = w = self.r.open(self.wid); self.assertEqual(w.profile_at(self.a, q)['D:성격'], '단단함')

    def test_age_from_work_dates_no_guess(self):
        w = self.w; w.update_profile(self.a, {'A:생일': '1996-06-01'})
        self.assertIsNone(w.age_at(self.a, self.s1))                                        # 씬 날짜 없음 → 추측 안 함
        w.update_scene(self.s1, meta={'story_date': '2026-05-31'}); self.assertEqual(w.age_at(self.a, self.s1)['age'], '만 29세')
        w.update_scene(self.s1, meta={'story_date': '2026-06-01'}); self.assertEqual(w.age_at(self.a, self.s1)['age'], '만 30세')
        w.update_scene(self.s1, meta={'story_date': '봄 어느 날'}); self.assertIsNone(w.age_at(self.a, self.s1))
        w.update_profile(self.a, {'A:나이': '서른쯤'}); self.assertEqual(w.age_at(self.a, self.s1)['age'], '서른쯤')
        p = w.add_period(self.a, '어린 시절', {'A:나이': '열 살'}, self.e1, self.e1); self.assertEqual(w.age_at(self.a, self.s1)['age'], '열 살')
        self.assertIsNone(speech.parse_date('2026-02-30'))

    def test_period_image_and_duplicate(self):
        w = self.w; p = w.add_period(self.a, '시기', {'C:직업': '학생'})
        with self.assertRaises(ValueError): w.set_period_image(p, b'GIF89a')
        w.set_period_image(p, b'\x89PNG\r\n\x1a\nxx'); self.assertTrue(w.periods(self.a)[0]['has_image'])
        w.add_tone(self.a, '', '가상 기본 말투'); w.add_address(self.a, self.b, '가온아')
        d = w.duplicate_character(self.a)
        self.assertEqual((len(w.periods(d)), len(w.tones(d)), len(w.addresses(d))), (1, 1, 0))


class Address(Base):
    def test_direction_scope_conflict_history(self):
        w = self.w
        x = w.add_address(self.a, self.b, '오빠'); y = w.add_address(self.b, self.a, '가람아')
        self.assertEqual(w.address_at(self.a, self.b, self.s1)['term'], '오빠'); self.assertEqual(w.address_at(self.b, self.a, self.s1)['term'], '가람아')  # 방향
        e = w.add_address(self.a, self.b, '가온 씨', 'episode', self.e2, self.e3)
        s = w.add_address(self.a, self.b, '야', 'scene', self.s3)
        self.assertEqual([w.address_at(self.a, self.b, sc)['term'] for sc in (self.s1, self.s2, self.s3)], ['오빠', '가온 씨', '야'])   # 씬 > 회차 > 전체
        w.update_scene(self.s1, meta={'story_date': '2026-03-01'}); dt = w.add_address(self.a, self.b, '자기', 'date', '2026-01-01', '2026-12-31')
        self.assertEqual(w.address_at(self.a, self.b, self.s1)['term'], '자기')
        self.assertEqual(w.address_conflicts(), [])
        c = w.add_address(self.a, self.b, '형', 'episode', self.e3, ''); self.assertEqual(w.address_conflicts(), [(e, c)])     # 겹침 표시만
        with self.assertRaises(ValueError): w.add_address(self.a, self.a, '나')
        with self.assertRaises(ValueError): w.add_address(self.a, self.b, '')
        with self.assertRaises(ValueError): w.add_address(self.a, self.b, 'x', 'date', '어제')
        with self.assertRaises(ValueError): w.add_address(self.a, self.b, 'x', 'episode', self.e3, self.e1)
        w.update_address(x, term='오라버니'); w.delete_address(y, confirmed=True)
        h = w.address_history(x); self.assertEqual((h[0]['old'], h[-1]['new']['term']), ({}, '오라버니'))
        self.assertTrue(w.address_history(y)[-1]['new']['deleted'])
        rows = w.address_table(); self.assertIn(('가상 가람', '가상 가온', '오라버니', '작품 전체', ''), rows)
        w.trash_character(self.b, confirmed=True); self.assertEqual(w.address_table(), [])                                    # 휴지통 인물 제외

    def test_exports(self):
        import address_export
        from PySide6.QtWidgets import QApplication
        QApplication.instance() or QApplication(['x'])
        rows = [('가상 가람', '가상 가온', '오빠 <&>', '작품 전체', '가상 메모\x01')]
        x = address_export.xlsx_bytes(rows); z = zipfile.ZipFile(io.BytesIO(x))
        self.assertIn('xl/worksheets/sheet1.xml', z.namelist()); sheet = z.read('xl/worksheets/sheet1.xml').decode()
        self.assertIn('오빠 &lt;&amp;&gt;', sheet); self.assertNotIn('\x01', sheet)
        self.assertTrue(all(i.date_time == (2026, 1, 1, 0, 0, 0) for i in z.infolist()))
        self.assertTrue(address_export.pdf_bytes(rows).startswith(b'%PDF'))


class Lines(Base):
    def test_dialogues_archive_swap_undo(self):
        w = self.w
        w.sync_scene(self.s1, [{'kind': 'action', 'body': '가상 지문'}, {'kind': 'dialogue', 'body': '가상 첫 대사', 'speaker': self.a},
                               {'kind': 'dialogue', 'body': '가상 대답', 'speaker': self.b}])
        w.sync_scene(self.s2, [{'kind': 'dialogue', 'body': '가상 둘째 대사', 'speaker': self.a}])
        self.assertEqual([d['body'] for d in w.dialogues(self.a)], ['가상 첫 대사', '가상 둘째 대사'])
        self.assertEqual([d['body'] for d in w.dialogues(self.a, '둘째')], ['가상 둘째 대사'])
        blk = w.dialogues(self.a)[0]['block']; ctx = w.block_context(blk)
        self.assertEqual([c['body'] for c in ctx], ['가상 지문', '가상 첫 대사', '가상 대답']); self.assertTrue(ctx[1]['current'])
        k = w.add_line(self.a, '대표', '가상 첫 대사', blk); alt = w.add_line(self.a, '대체', '가상 다른 대사')
        with self.assertRaises(ValueError): w.add_line(self.a, '추천', 'x')
        with self.assertRaises(PermissionError): w.swap_line(blk, '가상 다른 대사')                       # 승인 없이는 안 바뀜
        self.assertEqual(w.swap_preview(blk, '가상 다른 대사')['old'], '가상 첫 대사')
        sid = w.swap_line(blk, '가상 다른 대사', approved=True); self.assertEqual(w.blocks(self.s1)[1][4], '가상 다른 대사')
        self.assertEqual(w.blocks(self.s1)[1][2], self.a)                                                 # 화자 연결 유지
        w.undo_swap(sid); self.assertEqual(w.blocks(self.s1)[1][4], '가상 첫 대사')
        with self.assertRaises(ValueError): w.undo_swap(sid)
        sid = w.swap_line(blk, '가상 다른 대사', approved=True)
        w.sync_scene(self.s1, [{'id': b[0], 'kind': b[1], 'body': (b[4] + '!' if b[0] == blk else b[4]), 'speaker': b[2]} for b in w.blocks(self.s1)])
        with self.assertRaises(ValueError): w.undo_swap(sid)                                               # 그 뒤 바뀐 원고는 덮어쓰지 않음
        action = w.blocks(self.s1)[0][0]
        with self.assertRaises(ValueError): w.swap_line(action, 'x', approved=True)                        # 지문은 대상 아님
        w.delete_line(k, confirmed=True); self.assertEqual(len(w.blocks(self.s1)), 3)                       # 보관 삭제 ≠ 원고 삭제
        self.assertEqual([x['id'] for x in w.lines(self.a)], [alt])

    def test_backup_includes_periods_tones_addresses(self):
        w = self.w; p = w.add_period(self.a, '어린 시절', {'C:직업': '학생'}, self.e1, self.e1); w.add_tone(self.a, '화날 때', '가상 짧은 말')
        w.add_address(self.a, self.b, '오빠'); w.add_address(self.a, self.b, '가온 씨', 'episode', self.e2, '')
        raw = w.export_character(self.a)
        n = w.restore_character_backup(raw, 'new')
        self.assertEqual(w.periods(n)[0]['data'], {'C:직업': '학생'}); self.assertEqual(w.periods(n)[0]['start_ep'], '')    # 범위는 비움
        self.assertEqual(w.tones(n)[0]['text'], '가상 짧은 말'); self.assertEqual([x['term'] for x in w.addresses(n)], ['오빠'])
        w2 = self.r.open(self.r.create('가상 다른 작품', '웹드라마'))
        try:
            m = w2.restore_character_backup(raw, 'new'); self.assertEqual(w2.addresses(m), [])                 # 상대가 없으면 호칭은 건너뜀
        finally: w2.close()

    def test_no_analysis_code(self):
        from pathlib import Path
        import ui_speech
        for mod in (speech, ui_speech):
            src = Path(mod.__file__).read_text(encoding='utf-8')
            for bad in ('socket', 'urllib', 'http', 'QtNetwork', 'Counter(', 'most_common'): self.assertNotIn(bad, src)


if __name__ == '__main__':
    unittest.main()
