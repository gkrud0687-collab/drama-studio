import unittest,tempfile
from characters import CharacterCatalog,KEYS,Duplicate
from core import TYPES
class CharacterTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory(); self.r=CharacterCatalog(self.tmp.name,'synthetic password'); self.id=self.r.create('가상 작품',TYPES[0]); self.w=self.r.open(self.id); self.c=self.w.add_character('가상 인물')
 def tearDown(self): self.w.close(); self.tmp.cleanup()
 def test_fields(self): self.assertEqual(len(self.w.profile(self.c)),101)
 def test_duplicate(self):
  with self.assertRaises(Duplicate): self.w.add_character('가상인물')
  self.assertNotEqual(self.c,self.w.add_character('가상인물',allow_duplicate=True))
 def test_search(self):
  self.w.add_alias(self.c,'시험 별칭',True); self.w.add_alias(self.c,'비활성',False)
  for q in ['ㄱㅅ','인물','시험']: self.assertEqual(self.w.speakers(q),[(self.c,'가상 인물')])
  self.assertEqual(self.w.speakers('비활성'),[])
 def test_trash(self):
  e=self.w.add_episode('가상 회차'); s=self.w.add_scene(e,'가상 씬'); self.w.add_block(s,'dialogue','가상 대사',self.c)
  self.assertEqual(self.w.impact(self.c),(1,1)); self.assertRaises(ValueError,self.w.trash_character,self.c); self.w.trash_character(self.c,confirmed=True); self.assertEqual(self.w.speakers('가상'),[]); self.assertEqual(self.w.lines()[0][2],'가상 대사'); self.w.restore_character(self.c); self.assertEqual(len(self.w.speakers('가상')),1)
 def test_clone(self):
  self.w.update_profile(self.c,{'B:키':'180','J:작가 메모':'가상 비밀'}); n=self.w.duplicate_character(self.c); self.assertNotEqual(n,self.c); self.assertEqual(self.w.profile(n)['B:키'],'180'); self.assertEqual(self.w.profile(n)['J:작가 메모'],'')
 def test_roundtrip(self):
  self.w.update_profile(self.c,{'D:성격':'가상 설정 비밀'}); self.w.save(); self.w.discard(); self.assertEqual(self.w.profile(self.c)['D:성격'],'가상 설정 비밀'); self.assertTrue(all('가상 설정 비밀'.encode() not in p.read_bytes() for p in self.r.root.iterdir()))
 def test_candidate(self):
  self.w.candidate('가상 후보'); self.assertEqual(self.w.speakers('후보'),[])
 def test_rename(self):
  e=self.w.add_episode('가상 회차'); s=self.w.add_scene(e,'가상 씬'); self.w.add_block(s,'dialogue','가상 인물이라는 대사',self.c); self.w.rename_character(self.c,'가상 변경'); self.assertEqual(self.w.lines(),[('dialogue','가상 변경','가상 인물이라는 대사')])
 def test_catalog(self):
  self.w.save(); self.assertEqual(self.r.names(),([(self.id,self.c,'가상 인물')],[]))
