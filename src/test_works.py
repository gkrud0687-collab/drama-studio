import unittest,tempfile
from pathlib import Path
from unittest.mock import patch
from core import Repository,TYPES
from works import Catalog,FIELDS
class TestWorks(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory(); self.r=Catalog(self.tmp.name,'synthetic-test-password'); self.id=self.r.create('가상 작품',TYPES[0]); self.w=self.r.open(self.id)
 def tearDown(self): self.w.close(); self.tmp.cleanup()
 def test_fields(self):
  self.assertEqual(set(self.w.info()),set(FIELDS)); self.w.update_info({'subtitle':'가상 부제','coauthors':['가상 작가'],'target_episodes':15,'episode_runtime':2}); self.w.save(); self.w.discard(); self.assertEqual(self.w.info()['total_runtime'],30); self.assertEqual(self.w.info()['coauthors'],['가상 작가'])
 def test_invalid_atomic(self):
  old=self.w.info(); self.assertRaises(ValueError,self.w.update_info,{'subtitle':'가상','target_episodes':-1}); self.assertEqual(self.w.info(),old)
 def test_history(self):
  self.w.rename('가상 새 제목'); self.assertIn('가상 작품',self.w.info()['former_titles']); h=next(x for x in self.w.history() if x[2]=='title'); self.w.restore_field(h[0]); self.assertEqual(self.w.info()['title'],'가상 작품'); self.assertGreater(len(self.w.history()),2)
 def test_discard(self):
  self.w.update_info({'memo':'가상 변경'}); self.w.discard(); self.assertEqual(self.w.info()['memo'],'')
 def test_catalog(self):
  self.w.set_favorite(True); self.w.set_status('집필 중'); self.w.save(); rows,errors=self.r.listing(query='가상',favorite=True); self.assertEqual([x['id'] for x in rows],[self.id]); self.assertFalse(errors); self.assertEqual(rows[0]['status'],'집필 중')
 def test_archive_trash(self):
  self.w.set_archived(True); self.w.save(); self.assertFalse(self.r.listing()[0]); self.assertEqual(len(self.r.listing(archived=True)[0]),1); self.w.trash(); self.w.save(); self.assertEqual(len(self.r.listing(trash=True)[0]),1); self.assertIsNotNone(self.w.flags()['trashed_at']); self.w.trash(False); self.w.save(); self.assertIsNone(self.w.flags()['trashed_at']); self.assertEqual(len(self.r.listing(archived=True)[0]),1)
 def test_backups(self):
  self.w.rename('가상 둘'); self.w.save(); first=self.r.backups(self.id)[0]; self.w.rename('가상 셋'); self.w.save(); self.assertEqual(len(self.r.backups(self.id)),1)  # v1.42: one auto backup per day (D1)
  self.r.restore_snapshot(self.id,first); self.w.discard(); self.assertEqual(self.w.info()['title'],'가상 작품'); self.assertEqual(len(self.r.backups(self.id)),2)
 def test_restore_invalid(self):
  self.w.save(); name=self.r.backups(self.id)[0]; p=Path(self.tmp.name)/name; p.write_bytes(b'bad'); before=self.r.path(self.id).read_bytes(); self.assertRaises(Exception,self.r.restore_snapshot,self.id,name); self.assertEqual(self.r.path(self.id).read_bytes(),before); self.assertRaises(ValueError,self.r.restore_snapshot,self.id,'../bad')
 def test_save_failure(self):
  before=self.r.path(self.id).read_bytes(); self.w.rename('가상 실패'); from works import atomic_write
  def fail(p,d):
   if p==self.r.path(self.id): raise OSError('simulated')
   atomic_write(p,d)
  with patch('works.atomic_write',side_effect=fail): self.assertRaises(OSError,self.w.save)
  self.assertEqual(self.r.path(self.id).read_bytes(),before); self.w.save(); self.w.discard(); self.assertEqual(self.w.info()['title'],'가상 실패')
 def test_stale(self):
  other=self.r.open(self.id)
  try:
   self.w.rename('가상 먼저'); self.w.save(); other.rename('가상 나중'); self.assertRaises(RuntimeError,other.save)
  finally: other.close()
 def test_migrate(self):
  old=Repository(self.tmp.name,'synthetic-test-password'); id=old.create('가상 이전',TYPES[0]); oldw=old.open(id); c=oldw.add_character('가상 인물'); e=oldw.add_episode('가상 회'); s=oldw.add_scene(e,'가상 장면'); oldw.add_block(s,'dialogue','가상 대사',c); oldw.save(); oldw.close(); raw=old.path(id).read_bytes(); w=self.r.open(id)
  try:
   self.assertEqual(old.path(id).read_bytes(),raw); self.assertEqual(w.lines(),[('dialogue','가상 인물','가상 대사')]); w.save(); self.assertTrue(any((Path(self.tmp.name)/n).read_bytes()==raw for n in self.r.backups(id)))
  finally: w.close()
 def test_encrypted(self):
  self.w.update_info({'memo':'가상 비밀 문자열'}); self.w.save(); self.w.rename('가상 다른 제목'); self.w.save(); self.assertTrue(all('가상 비밀 문자열'.encode() not in p.read_bytes() for p in Path(self.tmp.name).iterdir()))
 def test_duplicate(self):
  second=self.r.create('가상 작품',TYPES[0]); self.assertNotEqual(second,self.id); self.assertEqual(len(self.r.listing()[0]),2)
if __name__=='__main__': unittest.main()
