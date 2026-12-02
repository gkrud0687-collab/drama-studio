"""Synthetic-only cooperative crash-releasing lock; not an OS sandbox."""
import os, stat, errno
from contextlib import contextmanager
from protection import ProtectedCatalog, BusyVault
from core import checked_id
from works import LOCK

class RecoveryCatalog(ProtectedCatalog):
    @contextmanager
    def write_guard(self, id):
        checked_id(id)
        with LOCK:
            if self.root.resolve()!=self.root: raise ValueError('linked root')
            legacy=self.root/(id+'.write-lock')
            if legacy.exists() or legacy.is_symlink(): raise BusyVault('legacy lock requires separate review')
            path=self.root/(id+'.guard')
            if path.is_symlink(): raise ValueError('linked guard')
            fd=os.open(path,os.O_CREAT|os.O_RDWR|getattr(os,'O_NOFOLLOW',0),0o600)
            acquired=False
            try:
                if not stat.S_ISREG(os.fstat(fd).st_mode) or os.fstat(fd).st_nlink!=1: raise ValueError('invalid guard')
                if os.name=='posix':
                    import fcntl
                    try: fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
                    except BlockingIOError: raise BusyVault('active writer') from None
                else:
                    # Fail closed until native Windows implementation is tested.
                    raise RuntimeError('platform lock not validated')
                acquired=True
                if legacy.exists() or legacy.is_symlink(): raise BusyVault('legacy lock requires review')
                yield
            finally:
                try:
                    if acquired: fcntl.flock(fd,fcntl.LOCK_UN)
                finally: os.close(fd)
