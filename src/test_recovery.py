import unittest, tempfile, multiprocessing, os
from recovery import RecoveryCatalog, BusyVault

def hold(root,id,event):
    r=RecoveryCatalog(root,'synthetic-password')
    with r.write_guard(id):
        event.set()
        import time
        time.sleep(60)

@unittest.skipUnless(os.name=='posix','POSIX prototype only')
class RecoveryTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.r=RecoveryCatalog(self.tmp.name,'synthetic-password'); self.id=self.r.create('가상 작품','숏드라마')
    def tearDown(self): self.tmp.cleanup()
    def test_crash_release(self):
        ctx=multiprocessing.get_context('spawn'); event=ctx.Event(); p=ctx.Process(target=hold,args=(self.tmp.name,self.id,event)); p.start()
        try:
            self.assertTrue(event.wait(10))
            with self.assertRaises(BusyVault):
                with self.r.write_guard(self.id): pass
        finally:
            p.kill(); p.join(10)
        self.assertFalse(p.is_alive())
        with self.r.write_guard(self.id): pass
        self.assertTrue((self.r.root/(self.id+'.guard')).exists())
        w=self.r.open(self.id)
        try: w.rename('가상 수정'); w.save()
        finally: w.close()
    def test_legacy_lock(self):
        p=self.r.root/(self.id+'.write-lock'); p.touch()
        with self.assertRaises(BusyVault):
            with self.r.write_guard(self.id): pass
        self.assertTrue(p.exists())
    def test_guard_link(self):
        p=self.r.root/'synthetic'; p.write_text('test'); (self.r.root/(self.id+'.guard')).symlink_to(p)
        with self.assertRaises(ValueError):
            with self.r.write_guard(self.id): pass
        self.assertEqual(p.read_text(),'test')
    def test_error_release(self):
        with self.assertRaises(OSError):
            with self.r.write_guard(self.id): raise OSError('synthetic')
        with self.r.write_guard(self.id): pass
