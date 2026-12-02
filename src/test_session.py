import os, tempfile, unittest
from unittest.mock import patch
from recovery import RecoveryCatalog
from autosave import Autosave
from session import EditingSession

# v1.42: Windows lock implemented; these tests now also run on Windows (previously skipped).
class SessionTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.repo = RecoveryCatalog(self.tmp.name, 'synthetic-password')
        self.id = self.repo.create('가상 원본', '숏드라마')
        self.work = self.repo.open(self.id)
        self.a = Autosave(self.work)
        self.s = EditingSession(self.a)
    def tearDown(self):
        if not self.s.closed: self.work.close()
        self.tmp.cleanup()
    def change(self):
        self.work.rename('가상 수정'); self.a.changed()
    def stored(self):
        w = self.repo.open(self.id)
        try: return w.db.execute('select title from work').fetchone()[0]
        finally: w.close()
    def test_cancel(self):
        self.change(); self.assertFalse(self.s.request_close()); self.assertTrue(self.a.dirty); self.assertFalse(self.s.closed)
    def test_save(self):
        self.change(); self.assertTrue(self.s.request_close('save')); self.assertEqual(self.stored(), '가상 수정')
    def test_discard(self):
        self.change(); self.assertTrue(self.s.request_close('discard')); self.assertEqual(self.stored(), '가상 원본')
    def test_failure(self):
        self.change()
        with patch.object(self.work, 'save', side_effect=OSError('synthetic')):
            with self.assertRaises(OSError): self.s.request_close('save')
        self.assertFalse(self.s.closed); self.assertTrue(self.a.dirty); self.assertEqual(self.stored(), '가상 원본')
        self.assertTrue(self.s.request_close('save')); self.assertEqual(self.stored(), '가상 수정')
    def test_clean_and_repeat(self):
        self.assertTrue(self.s.request_close()); self.assertTrue(self.s.request_close())
