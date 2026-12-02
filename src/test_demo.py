import unittest, os
from demo_controller import Demo
@unittest.skipUnless(os.name=='posix','Linux prototype only')
class DemoTests(unittest.TestCase):
    def setUp(self):
        self.t=0; self.d=Demo(clock=lambda:self.t)
    def tearDown(self): self.d.close('discard')
    def test_candidates_and_identity(self):
        candidates=self.d.candidates('ㄱㅅ'); self.assertEqual(len(candidates),2)
        id=self.d.append('dialogue','가상 대사',candidates[0][0]); self.assertEqual(self.d.work.blocks(self.d.scene)[0][2],candidates[0][0])
    def test_edit_autosave(self):
        id=self.d.append('action','가상 지문'); self.d.edit(id,'가상 수정\n  다음 줄')
        self.t=2.9; self.assertFalse(self.d.autosave.tick()); self.t=3; self.assertTrue(self.d.autosave.tick())
        w=self.d.repo.open(self.d.id)
        try: self.assertEqual(w.blocks(self.d.scene)[0][4],'가상 수정\n  다음 줄')
        finally: w.close()
    def test_cancel_cleanup(self):
        self.d.append('action','가상'); self.assertFalse(self.d.close()); self.assertTrue(os.path.isdir(self.d.tmp.name)); self.assertTrue(self.d.close('discard')); self.assertFalse(os.path.exists(self.d.tmp.name))
    def test_invalid_speaker(self):
        with self.assertRaises(ValueError): self.d.append('dialogue','가상')
        self.assertFalse(self.d.autosave.dirty)
