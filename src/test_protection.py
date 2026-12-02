import unittest,tempfile,multiprocessing
from unittest.mock import patch
from protection import ProtectedCatalog, BusyVault

def competing_writer(root,id,queue):
    r=ProtectedCatalog(root,'synthetic-password')
    try:
        with r.write_guard(id): queue.put('unexpected')
    except BusyVault: queue.put('blocked')

class ProtectionTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.r=ProtectedCatalog(self.tmp.name,'synthetic-password'); self.id=self.r.create('가상 작품','숏드라마'); self.w=self.r.open(self.id)
        self.e=self.w.add_episode('가상 회차'); self.s=self.w.add_scene(self.e,'가상 장소'); self.b=self.w.append(self.s,'action','가상 지문'); self.w.save()
    def tearDown(self): self.w.close(); self.tmp.cleanup()
    def test_process_lock(self):
        ctx=multiprocessing.get_context('spawn'); q=ctx.Queue()
        with self.r.write_guard(self.id):
            p=ctx.Process(target=competing_writer,args=(self.tmp.name,self.id,q)); p.start(); p.join(15)
            if p.is_alive(): p.terminate(); p.join(); self.fail('timeout')
            self.assertEqual(p.exitcode,0); self.assertEqual(q.get(timeout=3),'blocked')
        q.close(); q.join_thread()
    def test_stale_revision(self):
        other=self.r.open(self.id)
        try:
            self.w.update_body(self.b,'가상 수정'); self.w.save()
            with self.assertRaises(RuntimeError): other.save()
        finally: other.close()
    def test_lock_cleanup_on_error(self):
        with self.assertRaises(OSError):
            with patch('works.atomic_write',side_effect=OSError('synthetic failure')): self.w.save()
        self.assertFalse((self.r.root/(self.id+'.write-lock')).exists()); self.w.save()
    def test_restore_blocked(self):
        with self.r.write_guard(self.id):
            with self.assertRaises(BusyVault): self.r.restore_snapshot(self.id,self.r.backups(self.id)[0])
    def test_existing_lock_not_removed(self):
        p=self.r.root/(self.id+'.write-lock'); p.touch()
        with self.assertRaises(BusyVault): self.w.save()
        self.assertTrue(p.exists())
    def test_inactive_destination(self):
        e=self.w.add_episode('가상 폐기'); self.w.trash_section('episode',e,confirmed=True)
        with self.assertRaises(ValueError): self.w.move_scene(self.s,e,confirmed=True)
        with self.assertRaises(ValueError): self.w.duplicate_scene(self.s,e)
        self.assertEqual(self.w.active_scenes(self.e),[(self.s,'가상 장소')])
    def test_trashed_body_protected(self):
        self.w.trash_section('scene',self.s,confirmed=True)
        with self.assertRaises(ValueError): self.w.update_body(self.b,'가상 변경')
        self.assertEqual(self.w.blocks(self.s)[0][4],'가상 지문')
if __name__=='__main__': unittest.main()
