"""v1.43 name book (3-10/12-10). Synthetic data only."""
import tempfile, unittest
from pathlib import Path
from app_store import StudioCatalog
from namebook import NameBook, FIELDS, index_key, NAMEBOOK_ID

PW = 'synthetic-test-password'


class NameBookTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.r = StudioCatalog(self.tmp.name, PW)
        self.id = self.r.create('가상 작품', '숏드라마'); w = self.r.open(self.id)
        self.c = w.add_character('가상인물 가'); w.save(); w.close()

    def tearDown(self): self.tmp.cleanup()

    def test_22_fields(self):
        self.assertEqual(len(FIELDS), 22)

    def test_encrypted_roundtrip_and_reference(self):
        b = NameBook(self.r); i = b.add('가상이름', meaning='가상 뜻', tags=['태그']); b.save()
        self.assertNotIn('가상이름'.encode(), (Path(self.tmp.name) / 'namebook.vault').read_bytes())
        b2 = NameBook(self.r); rows = b2.rows()
        cand = next(x for x in rows if x['id'] == i); ref = next(x for x in rows if x['source'] == 'character')
        self.assertEqual((cand['meaning'], cand['tags']), ('가상 뜻', ['태그']))
        self.assertEqual((ref['name'], ref['work'], ref['status']), ('가상인물 가', '가상 작품', '사용 중'))

    def test_duplicates_across_candidates_and_characters(self):
        b = NameBook(self.r); b.add('가상인물 가'); b.add('다른 이름')
        rows = {(r['source'], r['name']): r['duplicate'] for r in b.rows()}
        self.assertTrue(rows[('candidate', '가상인물 가')]); self.assertTrue(rows[('character', '가상인물 가')]); self.assertFalse(rows[('candidate', '다른 이름')])

    def test_trash_and_deleted_character_not_duplicate(self):
        b = NameBook(self.r); i = b.add('가상인물 가'); b.trash(i)
        self.assertFalse(any(r['duplicate'] for r in b.rows()))
        self.assertEqual([r['id'] for r in b.rows(include_trash=True)], [i])

    def test_stale_write_refused(self):
        a = NameBook(self.r); b = NameBook(self.r)
        a.add('하나'); a.save(); b.add('둘')
        self.assertRaises(RuntimeError, b.save)

    def test_lines_search_index(self):
        b = NameBook(self.r); b.add_lines('강하늘\n\n  Alice \n123')
        self.assertEqual([r['name'] for r in b.search('ㄱㅎ')], ['강하늘'])
        self.assertEqual(index_key('강하늘'), 'ㄱ'); self.assertEqual(index_key('Alice'), 'A'); self.assertEqual(index_key('123'), '기타'); self.assertEqual(index_key('쌍둥이'), 'ㅅ')

    def test_validation(self):
        b = NameBook(self.r)
        self.assertRaises(ValueError, b.add, '  ')
        i = b.add('가상'); self.assertRaises(ValueError, b.update, i, {'created': 'x'}); self.assertRaises(ValueError, b.update, i, {'status': '없는 상태'})

    def test_namebook_not_listed_as_work(self):
        b = NameBook(self.r); b.add('가상'); b.save()
        rows, errors = self.r.listing(); self.assertEqual(errors, []); self.assertEqual(len(rows), 1)


if __name__ == '__main__':
    unittest.main()
