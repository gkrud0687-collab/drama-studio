"""v2.09 인물 '내 항목'을 프로필 출력에 연동 (기본 제외, 고르면 포함). 가상 데이터만."""
import os, tempfile, unittest
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
from app_store import StudioCatalog
import dataexport as dx


class CharFieldExport(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory(); r = StudioCatalog(self.t.name, 'pw-synthetic')
        self.w = r.open(r.create('가상 출력 작품', '웹드라마'))
        self.a = self.w.add_character('가상 하나'); self.b = self.w.add_character('가상 둘')
        self.w.set_char_fields(self.a, [{'name': '가상 취미', 'value': '가상 독서'}, {'name': '가상 빈칸', 'value': ''}])

    def tearDown(self):
        self.w.close(); self.t.cleanup()

    def test_sections(self):
        off = dx.char_sections(self.w, [self.a], ['A:나이'])[0]['rows']
        self.assertNotIn(('가상 취미', '가상 독서'), off)
        on = dx.char_sections(self.w, [self.a], ['A:나이'], custom=True, skip_empty=True)[0]['rows']
        self.assertIn(('가상 취미', '가상 독서'), on); self.assertNotIn('가상 빈칸', [r[0] for r in on])
        full = dx.char_sections(self.w, [self.a], ['A:나이'], custom=True, skip_empty=False)[0]['rows']
        self.assertIn('가상 빈칸', [r[0] for r in full])

    def test_table(self):
        h, rows = dx.char_table(self.w, [self.a, self.b], ['A:나이'])
        self.assertNotIn('가상 취미', h)
        h, rows = dx.char_table(self.w, [self.a, self.b], ['A:나이'], custom=True)
        i = h.index('가상 취미'); self.assertEqual(rows[0][i], '가상 독서'); self.assertEqual(rows[1][i], '')


if __name__ == '__main__': unittest.main()
