"""v1.91 작품 비교(12-14 '충돌 시 양쪽 버전 보존, 문자 차이 비교, 자동 병합 금지'): 씬별 글자 차이, 한쪽에만 있는 씬,
원고 외 자료 차이 수(내용 없이), 읽기 전용(두 작품 불변). 가상 데이터만."""
import os, tempfile, unittest
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
from app_store import StudioCatalog, FolderPassword
import openmark, workdiff

PW = 'pw-synthetic'


def setup():
    d = tempfile.mkdtemp(); FolderPassword.initialise(d, PW); r = StudioCatalog(d, PW); wid = r.create('가상 비교', '웹드라마')
    w = r.open(wid)
    ep = w.add_episode('가상 1화'); s1 = w.add_scene(ep, '가상 씬 하나'); s2 = w.add_scene(ep, '가상 씬 둘')
    w.add_block(s1, 'action', '가상 지문 첫 줄'); w.add_block(s2, 'action', '그대로인 씬')
    w.save(); copy = openmark.save_conflict_copy(w); w.close()
    c = r.open(copy)
    bid = c.blocks(s1)[0][0]; c.update_body(bid, '가상 지문 둘째 줄'); s3 = c.add_scene(ep, '가상 새 씬'); c.save(); c.close()
    return r, wid, copy, s1, s2, s3


class Data(unittest.TestCase):
    def test_char_diff(self):
        d = workdiff.char_diff('가나다라', '가나마라')
        self.assertEqual(d, [('same', '가나'), ('del', '다'), ('ins', '마'), ('same', '라')])
        self.assertEqual(''.join(t for k, t in d if k != 'ins'), '가나다라'); self.assertEqual(''.join(t for k, t in d if k != 'del'), '가나마라')
        big_a = ''.join(f'가상 줄 {i}\n' for i in range(20_000)); big_b = big_a + '나\n'
        self.assertEqual(workdiff.char_diff(big_a, big_b)[-1], ('ins', '나\n'))     # 긴 글은 줄 단위

    def test_compare(self):
        r, wid, copy, s1, s2, s3 = setup()
        a, b = r.open(wid), r.open(copy)
        try:
            before = (r.path(wid).read_bytes(), r.path(copy).read_bytes())
            rows = {x['scene']: x for x in workdiff.compare(a, b)}
            self.assertEqual((rows[s1]['state'], rows[s2]['state'], rows[s3]['state']), ('changed', 'same', 'only_b'))
            self.assertEqual(workdiff.counts(rows.values()), {'same': 1, 'changed': 1, 'only_a': 0, 'only_b': 1})
            groups = dict((n, (x, y)) for n, x, y in workdiff.other_tables(a, b))
            self.assertIn('회차·씬 정보', groups); self.assertIn('작품 정보', groups)   # 새 씬, 사본 제목
            self.assertNotIn('인물', groups)
            self.assertEqual(before, (r.path(wid).read_bytes(), r.path(copy).read_bytes()))
        finally:
            a.close(); b.close()


try:
    import PySide6  # noqa
    HAVE_QT = True
except ImportError:
    HAVE_QT = False


@unittest.skipUnless(HAVE_QT, 'PySide6 not installed')
class Ui(unittest.TestCase):
    def test_dialog(self):
        os.environ['DRAMA_STUDIO_SETTINGS_DIR'] = tempfile.mkdtemp()
        import app_main
        from device_settings import DeviceSettings
        from ui_workdiff import WorkDiffDialog
        app = app_main.make_app(['x'])
        r, wid, copy, s1, s2, s3 = setup()
        st = DeviceSettings(); st.set('data_folder', str(r.root))
        mw = app_main.MainWindow(r, st); mw.resize(1400, 900); mw.show(); app.processEvents()
        before = (r.path(wid).read_bytes(), r.path(copy).read_bytes())
        d = WorkDiffDialog(mw, mw, wid, copy); d.show(); app.processEvents()
        self.assertIn('바뀐 씬 1개', d.summary.text()); self.assertEqual(d.tree.topLevelItemCount(), 2)
        (_, ea), (_, eb) = d.text
        self.assertEqual(ea.toPlainText(), '가상 지문 첫 줄'); self.assertEqual(eb.toPlainText(), '가상 지문 둘째 줄')
        self.assertTrue(ea.isReadOnly() and eb.isReadOnly())
        d.only.setChecked(False); self.assertEqual(d.tree.topLevelItemCount(), 3)
        shot = os.environ.get('DRAMA_SHOT_DIR')
        if shot: d.grab().save(os.path.join(shot, 'v191_work_compare.png'))
        d._select(1, wid); self.assertFalse(d.run())
        d.reject(); self.assertEqual(d.works, [None, None])
        self.assertEqual(before, (r.path(wid).read_bytes(), r.path(copy).read_bytes()))
        mw.close()


if __name__ == '__main__':
    unittest.main()
