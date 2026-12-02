import unittest,tempfile,os
from unittest.mock import patch
from autosave import Autosave
from recovery import RecoveryCatalog

# v1.42: Windows lock implemented; these tests now also run on Windows (previously skipped).
class AutosaveTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.r=RecoveryCatalog(self.tmp.name,'synthetic-password'); self.id=self.r.create('가상 작품','숏드라마'); self.w=self.r.open(self.id); self.t=0; self.a=Autosave(self.w,lambda:self.t)
    def tearDown(self): self.w.close(); self.tmp.cleanup()
    def title(self):
        w=self.r.open(self.id)
        try: return w.db.execute('select title from work').fetchone()[0]
        finally: w.close()
    def test_debounce(self):
        self.w.rename('가상 수정'); self.a.changed(); self.t=2; self.assertFalse(self.a.tick()); self.a.changed(); self.t=4; self.assertFalse(self.a.tick()); self.assertEqual(self.title(),'가상 작품'); self.t=5; self.assertTrue(self.a.tick()); self.assertEqual(self.title(),'가상 수정'); self.assertFalse(self.a.dirty)
    def test_manual(self):
        self.w.rename('가상 수동'); self.a.changed(); self.assertTrue(self.a.flush()); self.assertFalse(self.a.flush()); self.assertEqual(self.title(),'가상 수동')
    def test_failed_retry(self):
        self.w.rename('가상 재시도'); self.a.changed(); self.t=3
        with patch.object(self.w,'save',side_effect=OSError('synthetic')):
            with self.assertRaises(OSError): self.a.tick()
        self.assertTrue(self.a.dirty); self.assertTrue(self.a.failed); self.assertFalse(self.a.tick()); self.assertEqual(self.title(),'가상 작품'); self.assertTrue(self.a.flush()); self.assertEqual(self.title(),'가상 재시도')
    def test_stale(self):
        self.w.rename('가상 충돌'); self.a.changed(); other=self.r.open(self.id)
        try: other.rename('가상 다른 수정'); other.save()
        finally: other.close()
        with self.assertRaises(RuntimeError): self.a.flush()
        self.assertTrue(self.a.dirty); self.assertEqual(self.title(),'가상 다른 수정'); self.assertEqual(self.w.db.execute('select title from work').fetchone()[0],'가상 충돌')
    def test_no_plaintext(self):
        self.w.rename('가상 암호화 확인'); self.a.changed(); self.a.flush(); self.assertNotIn('가상 암호화 확인'.encode(),self.r.path(self.id).read_bytes())
