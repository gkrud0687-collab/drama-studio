"""v1.49 집필 기록·목표·통계 데이터 (synthetic data only)."""
import tempfile, unittest
from datetime import date
from app_store import StudioCatalog


def blk(t): return [{'id': None, 'kind': 'action', 'body': t, 'speaker': None, 'label': ''}]


class Records(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory(); self.r = StudioCatalog(self.t.name, 'pw-synthetic')
        self.id = self.r.create('가상 기록 작품', '숏드라마'); self.w = self.r.open(self.id)
        e = self.w.add_episode('1회'); self.s = self.w.add_scene(e, 'S#1'); self.e = e

    def tearDown(self):
        self.w.close(); self.t.cleanup()

    def test_daily_amount_from_document_size_only(self):
        w = self.w
        w.note_amount(date(2026, 12, 1)); w.sync_scene(self.s, blk('가' * 100)); w.note_amount(date(2026, 12, 1))
        w.note_amount(date(2026, 12, 3)); w.sync_scene(self.s, blk('가' * 250)); w.note_amount(date(2026, 12, 3))
        w.sync_scene(self.s, blk('가 나' * 10)); w.note_amount(date(2026, 12, 4))
        d = w.daily_amounts('2026-12-01', '2026-12-06', on=date(2026, 12, 4))
        self.assertEqual([x[1] for x in d], [100, None, 150, -220, None, None], 'net change vs previous recorded day, gaps None')
        self.assertEqual([x[3] for x in d], [False] * 4 + [True, True], 'future days flagged')
        self.assertEqual(w.daily_amounts('2026-12-04', '2026-12-04', 'nonspace', on=date(2026, 12, 4))[0][1], 20 - 250)
        cols = [r[1] for r in w.db.execute('PRAGMA table_info(write_log)')]
        self.assertEqual(cols, ['day', 'start_chars', 'start_ns', 'end_chars', 'end_ns'], 'no timestamps or keystroke data stored')
        self.assertEqual(len(w.week(date(2026, 12, 3))), 7); self.assertEqual(w.week(date(2026, 12, 3))[0][0], '2026-11-30')
        self.assertEqual(w.cumulative('2026-12-02', '2026-12-04'), [('2026-12-02', 100), ('2026-12-03', 250), ('2026-12-04', 30)])
        with self.assertRaises(ValueError): w.daily_amounts('2026-12-05', '2026-12-01')
        with self.assertRaises(ValueError): w.daily_amounts('x', '2026-12-01')

    def test_goals_rest_diary_stamps(self):
        w = self.w
        g = w.add_goal('daily', '하루 100자', 100, style='ring', start='2026-12-01')
        w.note_amount(date(2026, 12, 1)); w.sync_scene(self.s, blk('가' * 120)); w.note_amount(date(2026, 12, 1))
        w.note_amount(date(2026, 12, 2)); w.sync_scene(self.s, blk('가' * 150)); w.note_amount(date(2026, 12, 2))
        self.assertEqual(w.goal_progress(w.goals()[0], date(2026, 12, 1))[3], True)
        v, t, ratio, ok = w.goal_progress(w.goals()[0], date(2026, 12, 2)); self.assertEqual((v, t, ok), (30, 100, False)); self.assertAlmostEqual(ratio, .3)
        self.assertEqual(w.stamps('2026-12-01', '2026-12-07', on=date(2026, 12, 2)), {'2026-12-01'})
        w.set_rest_day('2026-12-03'); self.assertTrue(w.daily_amounts('2026-12-03', '2026-12-03')[0][2]); w.set_rest_day('2026-12-03', False)
        self.assertEqual(w.rest_days(), set())
        ep = w.add_goal('episodes', '2회 완료', 2, style='bar'); w.update_episode(self.e, meta={'status': '완료'})
        self.assertEqual(w.goal_progress(next(x for x in w.goals() if x['id'] == ep))[:2], (1, 2))
        c = w.add_goal('check', '1회 초고 넘기기', style='check'); w.update_goal(c, done=True)
        self.assertTrue(w.goal_progress(next(x for x in w.goals() if x['id'] == c))[3])
        tot = w.add_goal('total', '누적 1000자', 1000, unit='nonspace', style='grass'); self.assertEqual(w.goal_progress(next(x for x in w.goals() if x['id'] == tot))[0], 150)
        for bad in (('daily', '', 1), ('daily', 'x', 0), ('nope', 'x', 1)):
            with self.assertRaises(ValueError): w.add_goal(*bad)
        with self.assertRaises(ValueError): w.update_goal(g, kind='total')
        with self.assertRaises(PermissionError): w.trash_goal(g)
        w.trash_goal(g, confirmed=True); self.assertEqual(len(w.goals()), 3)
        w.set_diary('2026-12-02', '가상 일지 문장', 45); self.assertEqual(w.diary('2026-12-02')['minutes'], 45)
        with self.assertRaises(ValueError): w.set_diary('2026-12-02', 'x', 5000)
        w.set_diary('2026-12-02', ''); self.assertEqual(w.diary_days(), [])
        w.set_diary('2026-12-02', '가상고유일지문장'); w.save()
        raw = (self.r.root / (self.id + '.vault')).read_bytes(); self.assertNotIn('가상고유일지문장'.encode(), raw)

    def test_save_records_today_and_listing_has_numbers(self):
        self.w.sync_scene(self.s, blk('가상 문장')); self.w.save()
        self.assertIn(date.today().isoformat(), self.w.write_log())
        self.w.close(); rows, _ = self.r.listing(); self.w = self.r.open(self.id)
        rec = rows[0]['records']; self.assertEqual(rec['chars'], 5); self.assertNotIn('body', rec)


if __name__ == '__main__':
    unittest.main()
