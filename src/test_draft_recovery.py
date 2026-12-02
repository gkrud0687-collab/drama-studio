import os, tempfile, unittest
from recovery import RecoveryCatalog
from draft_recovery import DraftRecovery
from cryptography.exceptions import InvalidTag

# v1.42: Windows lock implemented; these tests now also run on Windows (previously skipped).

def make_link(test, link, target):
    """v1.42: Windows without Developer Mode/admin cannot create symlinks; skip rather than fail."""
    try: link.symlink_to(target)
    except OSError: test.skipTest('symlink creation not permitted on this OS account')

class DraftTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.repo=RecoveryCatalog(self.tmp.name,'synthetic-test-password'); self.id=self.repo.create('가상 작품','숏드라마'); self.w=self.repo.open(self.id)
        self.e=self.w.add_episode('가상 회차'); self.s=self.w.add_scene(self.e,'가상 씬'); self.w.save(); self.d=DraftRecovery(self.w)
    def tearDown(self): self.w.close(); self.tmp.cleanup()
    def checkpoint(self): self.d.checkpoint(self.s,'action','가상 미저장 원고\n  둘째 줄')
    def test_reopen_checkpoint(self):
        self.checkpoint(); other=self.repo.open(self.id)
        try:
            result=DraftRecovery(other).inspect(); self.assertTrue(result['same_revision']); self.assertEqual(result['buffer']['body'],'가상 미저장 원고\n  둘째 줄'); self.assertEqual(other.blocks(self.s),[])
        finally: other.close()
    def test_encrypted_and_tampered(self):
        self.checkpoint(); p=self.d._path(); raw=p.read_bytes(); self.assertNotIn('가상 미저장 원고'.encode(),raw); p.write_bytes(raw[:-1]+bytes([raw[-1]^1]))
        with self.assertRaises(InvalidTag): self.d.inspect()
    def test_stale_checkpoint_preserved(self):
        self.checkpoint(); p=self.d._path(); raw=p.read_bytes(); other=self.repo.open(self.id)
        try: other.rename('가상 변경'); other.save(); self.assertFalse(self.d.inspect()['same_revision']); self.assertRaises(RuntimeError,self.checkpoint); self.assertRaises(RuntimeError,DraftRecovery(other).checkpoint,self.s,'action','가상 새 버퍼'); self.assertEqual(p.read_bytes(),raw)
        finally: other.close()
    def test_link_blocked(self):
        target=self.repo.root/'synthetic'; target.write_bytes(b'synthetic'); make_link(self,self.d._path(),target)
        with self.assertRaises(ValueError): self.checkpoint()
        self.assertEqual(target.read_bytes(),b'synthetic')
    def test_missing_scene(self):
        from core import uid
        with self.assertRaises(ValueError): self.d.checkpoint(uid(),'action','가상')
        self.assertIsNone(self.d.inspect())
    def test_same_revision_other_editor_preserved(self):
        self.checkpoint(); p=self.d._path(); raw=p.read_bytes(); other=self.repo.open(self.id)
        try:
            with self.assertRaises(RuntimeError): DraftRecovery(other).checkpoint(self.s,'action','가상 다른 입력')
            self.assertEqual(p.read_bytes(),raw)
            self.d.checkpoint(self.s,'action','가상 후속 입력'); self.assertEqual(self.d.inspect()['buffer']['body'],'가상 후속 입력')
        finally: other.close()
