import unittest,tempfile,zipfile
from io import BytesIO
from writing import WritingCatalog
from docx import Document
class WritingTests(unittest.TestCase):
 def setUp(self):
  self.t=tempfile.TemporaryDirectory(); self.r=WritingCatalog(self.t.name,'가상 암호'); self.id=self.r.create('가상 작품','숏드라마'); self.w=self.r.open(self.id); self.c=self.w.add_character('가상 인물'); self.e=self.w.add_episode('가상 회차'); self.s=self.w.add_scene(self.e,'가상 장소'); self.b=self.w.append(self.s,'dialogue','  가상 대사\n두 번째 줄 ✨',speaker=self.c)
 def tearDown(self): self.w.close(); self.t.cleanup()
 def test_roundtrip(self):
  self.w.append(self.s,'parenthetical','(가상 지문)'); self.w.save(); w=self.r.open(self.id)
  try: self.assertEqual(w.blocks(self.s)[0][4],'  가상 대사\n두 번째 줄 ✨'); self.assertEqual(w.blocks(self.s)[1][1],'parenthetical')
  finally: w.close()
 def test_unregistered(self):
  self.w.append(self.s,'dialogue','가상',label='미등록 가상'); self.assertEqual(self.w.blocks(self.s)[1][3],'미등록 가상'); self.assertEqual(self.w.speakers('미등록'),[])
 def test_move(self):
  e=self.w.add_episode('가상 2'); self.w.move_scene(self.s,e,confirmed=True); self.assertEqual(self.w.active_scenes(self.e),[]); self.assertEqual(self.w.blocks(self.s)[0][0],self.b)
 def test_duplicate(self):
  self.w.set_meta('scene',self.s,{'장소':'가상'}); s=self.w.duplicate_scene(self.s,self.e); self.assertNotEqual(self.w.blocks(s)[0][0],self.b); self.assertEqual(self.w.blocks(s)[0][1:],self.w.blocks(self.s)[0][1:])
 def test_trash(self):
  self.w.trash_section('episode',self.e,confirmed=True); self.assertEqual(self.w.text(),''); self.w.trash_section('episode',self.e,confirmed=True,deleted=False); self.assertIn('가상 대사',self.w.text())
 def test_relation(self):
  b=self.w.add_character('가상 둘'); self.w.relationship(self.c,b,'가상 관계'); self.assertEqual(self.w.db.execute('SELECT COUNT(*) FROM relation').fetchone(),(1,))
 def test_notes(self):
  self.w.add_note('설정','가상 비밀','가상',True); self.assertEqual(self.w.notes(),[]); self.assertEqual(len(self.w.notes(True)),1)
 def test_docx(self):
  raw=self.w.docx_bytes(); d=Document(BytesIO(raw)); self.assertEqual(d.paragraphs[-1].text,'  가상 대사\n두 번째 줄 ✨'); self.assertEqual(d.core_properties.author,'');
  with zipfile.ZipFile(BytesIO(raw)) as z: self.assertFalse(any(b'TargetMode="External"' in z.read(n) for n in z.namelist() if n.endswith('.rels')))
 def test_stats(self):
  self.assertEqual(self.w.stats()['dialogues'],1); self.assertEqual(self.w.search_body('가상 대사')[0][1],self.b); self.w.add_journal('2026-01-01','가상 기록',100)
 def test_invalid(self):
  with self.assertRaises(ValueError): self.w.append(self.s,'action','가상',speaker=self.c)
  self.assertEqual(len(self.w.blocks(self.s)),1)
 def test_encrypted(self):
  self.w.add_note('설정','가상 비밀','가상 비밀 본문',True); self.w.save(); self.assertNotIn('가상 비밀 본문'.encode(),self.r.path(self.id).read_bytes())
if __name__=='__main__': unittest.main()
