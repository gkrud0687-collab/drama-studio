import os, unittest
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')


class PasswordDialogTests(unittest.TestCase):
    def test_enter_and_set(self):
        import app_main
        from ui_dialogs import PasswordDialog
        app_main.make_app(['x'])
        d = PasswordDialog('enter', None, remember_ok=False)
        self.assertTrue(d.remember.isHidden())
        d.pw.setText('abc'); self.assertEqual(d.values(), ('abc', False))
        d.eye.setChecked(True); self.assertEqual(d.pw.echoMode().name, 'Normal')
        s = PasswordDialog('set', None)
        s.pw.setText('12345678'); s.pw2.setText('1234567x'); s._accept()
        self.assertFalse(s.err.isHidden()); self.assertNotEqual(s.result(), 1)
        s.pw2.setText('12345678'); s._accept(); self.assertEqual(s.result(), 1)

    def test_remember_unavailable_off_windows(self):
        import sys, pwremember
        self.assertEqual(pwremember.available(), sys.platform == 'win32')
        if sys.platform != 'win32':
            self.assertFalse(pwremember.save('/tmp/x', 'pw')); self.assertIsNone(pwremember.load('/tmp/x'))
        pwremember.forget()


if __name__ == '__main__':
    unittest.main()
