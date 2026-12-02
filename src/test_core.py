import tempfile, unittest, sqlite3
from pathlib import Path
from unittest.mock import patch
from cryptography.exceptions import InvalidTag
import core

def make_link(test, link, target):
    """v1.42: Windows without Developer Mode/admin cannot create symlinks; skip rather than fail."""
    try: link.symlink_to(target)
    except OSError: test.skipTest('symlink creation not permitted on this OS account')

class Tests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(); self.r=core.Repository(self.temp.name,'가상 시험 암호'); self.id=self.r.create('가상 작품','숏드라마'); self.w=self.r.open(self.id)
    def tearDown(self): self.w.close(); self.temp.cleanup()
    def fill(self):
        c=self.w.add_character('가상 인물','가인'); e=self.w.add_episode('가상 1화'); s=self.w.add_scene(e,'S#1. 가상 장소 / 내부 / 밤'); self.w.add_block(s,'dialogue','가상 원고 문장 ✨',c); self.w.add_block(s,'action','가상 지문'); return c
    def test_roundtrip(self):
        self.fill(); self.w.save(); w=self.r.open(self.id); self.assertEqual(w.lines()[0],('dialogue','가상 인물','가상 원고 문장 ✨')); w.close()
    def test_rename(self):
        c=self.fill(); self.w.rename_character(c,'가상 변경'); self.assertEqual(self.w.lines()[0],('dialogue','가상 변경','가상 원고 문장 ✨'))
    def test_search(self):
        c=self.fill(); self.assertEqual(self.w.speakers('가인'),[(c,'가상 인물')])
    def test_fk(self):
        with self.assertRaises(sqlite3.IntegrityError): self.w.add_scene(core.uid(),'가상')
    def test_type_trash(self):
        self.fill(); self.w.change_type('웹드라마'); self.w.trash(); self.w.save(); w=self.r.open(self.id); self.assertEqual(w.db.execute('SELECT type,deleted FROM work').fetchone(),('웹드라마',1)); w.trash(False); w.save(); self.assertEqual(len(w.lines()),2); w.close()
    def test_no_plaintext(self):
        self.fill(); self.w.save(); self.w.save(); self.assertTrue(all('가상 원고 문장'.encode() not in p.read_bytes() for p in self.r.root.iterdir()))
    def test_wrong_password(self):
        with self.assertRaises(InvalidTag): core.Repository(self.temp.name,'wrong').open(self.id)
    def test_tamper(self):
        p=self.r.path(self.id); data=p.read_bytes(); p.write_bytes(data[:-1]+bytes([data[-1]^1]));
        with self.assertRaises(InvalidTag): self.r.open(self.id)
    def test_backup(self):
        self.fill(); self.w.save(); self.w.rename('가상 수정'); self.w.save(); self.r.restore(self.id); w=self.r.open(self.id); self.assertEqual(w.db.execute('SELECT title FROM work').fetchone(),('가상 작품',)); self.assertEqual(len(w.lines()),2); w.close()
    def test_stale(self):
        other=self.r.open(self.id); self.w.rename('가상 수정'); self.w.save();
        with self.assertRaises(RuntimeError): other.save()
        other.close()
    def test_failed_replace(self):
        p=self.r.path(self.id); before=p.read_bytes(); self.w.rename('가상 수정'); original=core.os.replace
        def fail(a,b):
            if b==p: raise OSError('simulated')
            return original(a,b)
        with patch('core.os.replace',side_effect=fail):
            with self.assertRaises(OSError): self.w.save()
        self.assertEqual(p.read_bytes(),before)
    def test_path(self):
        with self.assertRaises(ValueError): self.r.path('../outside')
    def test_link(self):
        p=self.r.path(self.id); p.unlink(); make_link(self,p,self.r.root/'other');
        with self.assertRaises(ValueError): self.r.open(self.id)
if __name__=='__main__': unittest.main(verbosity=2)
