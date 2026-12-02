"""v1.47 비정상 종료 복구본·찾기·바꾸기 (synthetic data only)."""
import os, tempfile, unittest
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
from app_store import StudioCatalog
from draft_recovery import DraftRecovery
try:
    import PySide6  # noqa
    HAVE_QT = True
except ImportError:
    HAVE_QT = False


def make(t):
    r = StudioCatalog(t, 'pw-synthetic'); wid = r.create('가상 복구 작품', '숏드라마'); w = r.open(wid)
    c = w.add_character('가상인물 가'); e = w.add_episode('1회'); s = w.add_scene(e, 'S#1. 가상'); s2 = w.add_scene(e, 'S#2. 가상')
    w.sync_scene(s, [{'id': None, 'kind': 'dialogue', 'body': '가상 사과를 먹자. 사과는 맛있다. Apple apple', 'speaker': c, 'label': ''},
                     {'id': None, 'kind': 'action', 'body': '사과나무 아래', 'speaker': None, 'label': ''}])
    w.sync_scene(s2, [{'id': None, 'kind': 'action', 'body': '다른 사과', 'speaker': None, 'label': ''}])
    w.save()
    return r, wid, w, c, e, s, s2


class DraftV2(unittest.TestCase):
    def test_scene_draft_roundtrip_ownership_and_clear(self):
        with tempfile.TemporaryDirectory() as t:
            r, wid, w, c, e, s, _ = make(t)
            d = DraftRecovery(w); rows = [{'id': None, 'kind': 'action', 'body': '저장 안 된 가상 문장', 'speaker': None, 'label': ''}]
            d.checkpoint_scene(s, rows, 'S#1'); d.checkpoint_scene(s, rows, 'S#1')   # own draft may be rewritten
            raw = (r.root / (wid + '.draft')).read_bytes(); self.assertNotIn('저장 안 된'.encode(), raw)
            w.close()   # simulated crash: no save, no clear
            w = r.open(wid); d2 = DraftRecovery(w)
            found = d2.inspect(); self.assertEqual(found['buffer']['rows'][0]['body'], '저장 안 된 가상 문장'); self.assertTrue(found['same_revision'])
            with self.assertRaises(RuntimeError): d2.checkpoint_scene(s, rows)   # never overwrite another session's draft
            self.assertFalse(d2.clear_own()); self.assertTrue((r.root / (wid + '.draft')).exists())
            with self.assertRaises(ValueError): d2.checkpoint_scene(s, [{'kind': 'bad', 'body': ''}])
            d2.discard(confirmed=True); d2.checkpoint_scene(s, rows); self.assertTrue(d2.clear_own())
            self.assertFalse((r.root / (wid + '.draft')).exists()); w.close()


class FindReplace(unittest.TestCase):
    def test_find_scope_options_replace_undo(self):
        with tempfile.TemporaryDirectory() as t:
            r, wid, w, c, e, s, s2 = make(t)
            self.assertEqual(len(w.find_text('사과', 'work')), 4)
            self.assertEqual(len(w.find_text('사과', 'scene', scene=s)), 3)
            self.assertEqual(len(w.find_text('사과', 'episode', episode=e)), 4)
            self.assertEqual(len(w.find_text('apple', 'work')), 2); self.assertEqual(len(w.find_text('apple', 'work', case=True)), 1)
            whole = w.find_text('사과는', 'work', whole_word=True); self.assertEqual(len(whole), 1)
            self.assertEqual(len(w.find_text('사과나', 'work', whole_word=True)), 0)
            with self.assertRaises(ValueError): w.find_text('', 'work')
            with self.assertRaises(ValueError): w.find_text('x', 'galaxy')
            ms = w.find_text('사과', 'work'); chosen = [m for m in ms if m['scene'] == s][:2]
            names = [n for _, n in w.db.execute('SELECT id,name FROM character')]
            undo = w.replace_matches(chosen, '배')
            self.assertEqual(w.blocks(s)[0][4], '가상 배를 먹자. 배는 맛있다. Apple apple')
            self.assertEqual(w.blocks(s2)[0][4], '다른 사과', 'unapproved matches untouched')
            self.assertEqual([n for _, n in w.db.execute('SELECT id,name FROM character')], names, 'names never changed')
            self.assertEqual(w.blocks(s)[0][2], c)
            with self.assertRaises(ValueError): w.replace_matches(chosen, '귤')   # stale preview refused, nothing changed
            self.assertEqual(w.blocks(s)[0][4], '가상 배를 먹자. 배는 맛있다. Apple apple')
            w.undo_replace(undo); self.assertEqual(w.blocks(s)[0][4], '가상 사과를 먹자. 사과는 맛있다. Apple apple')
            undo = w.replace_matches(w.find_text('사과', 'scene', scene=s), '배'); w.update_body(w.blocks(s)[0][0], '편집됨')
            with self.assertRaises(ValueError): w.undo_replace(undo)
            w.close()


@unittest.skipUnless(HAVE_QT, 'PySide6 not installed')
class UiFlows(unittest.TestCase):
    def test_recovery_dialog_and_find_dialog(self):
        os.environ['DRAMA_STUDIO_SETTINGS_DIR'] = tempfile.mkdtemp()
        out = os.environ.get('DRAMA_SHOT_DIR') or tempfile.mkdtemp()
        import app_main, core, ui_recovery, ui_findreplace
        from app_store import FolderPassword
        from device_settings import DeviceSettings
        from PySide6.QtWidgets import QMessageBox, QDialog
        saved = {}
        orig = (ui_recovery.QMessageBox.question, ui_findreplace.QMessageBox.question, ui_recovery.RecoveryDialog.exec)
        ui_recovery.QMessageBox.question = ui_findreplace.QMessageBox.question = staticmethod(lambda *a, **k: QMessageBox.Yes)
        shots = []
        def fake_exec(dlg):
            dlg.show(); app.processEvents(); dlg.grab().save(os.path.join(out, 'recovery_dialog.png')); shots.append(dlg)
            dlg.restore(); return QDialog.Accepted
        ui_recovery.RecoveryDialog.exec = fake_exec
        try:
            app = app_main.make_app(['x'])
            data = tempfile.mkdtemp(); FolderPassword.initialise(data, 'pw-synthetic')
            r, wid, w, c, e, s, s2 = make(data); w.close()
            # previous session crashed with an unsaved buffer
            w = r.open(wid); DraftRecovery(w).checkpoint_scene(s, [{'id': None, 'kind': 'action', 'body': '복구될 가상 문장', 'speaker': None, 'label': ''}], 'S#1. 가상'); w.close()
            settings = DeviceSettings(); settings.set('data_folder', data)
            mw = app_main.MainWindow(r, settings); mw.resize(1600, 1000); mw.show(); app.processEvents()
            mw.open_work(wid); app.processEvents()
            self.assertEqual(len(shots), 1); self.assertEqual(shots[0].choice, 'restore')
            self.assertEqual([b[4] for b in mw.work.blocks(s)], ['복구될 가상 문장'])
            self.assertTrue(mw.flush_all()); self.assertFalse((r.root / (wid + '.draft')).exists(), 'restored draft cleared after save')
            # live checkpoint is written while dirty and cleared after save
            mw.open_scene(s2); ed = mw.editor.editor; ed.selectAll(); ed.insertPlainText('새 사과 지문 사과'); mw.editor.flush()
            mw.write_draft(); self.assertTrue((r.root / (wid + '.draft')).exists())
            self.assertTrue(mw.flush_all()); self.assertFalse((r.root / (wid + '.draft')).exists())
            # find / replace dialog
            d = ui_findreplace.FindReplaceDialog(mw); d.q.setText('사과'); d.r.setText('귤'); d.scope.setCurrentIndex(2); d.find()
            self.assertEqual(d.table.rowCount(), 2)
            n = d.table.rowCount(); d.show(); app.processEvents(); d.grab().save(os.path.join(out, 'find_replace.png'))
            backups_before = len(r.backups(wid)) if hasattr(r, 'backups') else 0
            d.table.item(0, 0).setCheckState(ui_findreplace.Qt.Unchecked); d.apply()
            self.assertEqual(len(d.last_undo), 1); self.assertGreater(len(r.backups(wid)), backups_before, 'pre-replace manual backup')
            self.assertEqual(len(mw.work.find_text('사과', 'work')), 1); d.undo(); self.assertEqual(len(mw.work.find_text('사과', 'work')), n)
            self.assertTrue(mw.flush_all()); mw.close()
        finally:
            ui_recovery.QMessageBox.question, ui_findreplace.QMessageBox.question, ui_recovery.RecoveryDialog.exec = orig
            core.STRICT = False


if __name__ == '__main__':
    unittest.main()
