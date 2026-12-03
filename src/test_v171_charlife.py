"""v1.71 인물 수정·복제·삭제·복원(03-9): 정보 수정 이력 검색·항목/전체 되돌리기, 휴지통 지운 날·보관 기간·기간 지남 안내(자동 삭제 없음),
일괄 복원, 영구 삭제(이름 입력·사전 백업·화자 글자 보존·연결만 끊음·관련 자료 정리), 복제 선택 항목. 가상 데이터만."""
import os, tempfile, unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
from app_store import StudioCatalog, FolderPassword


def make(r):
    id = r.create('가상 인물 작품', '웹드라마'); w = r.open(id)
    a = w.add_character('가상갑', ''); b = w.add_character('가상을', '')
    w.update_profile(a, {'A:나이': '20', 'A:역할': '주연'}); w.update_profile(a, {'A:나이': '21', 'C:직업': '가상 직업'})
    w.update_profile(a, {'G:대표 대사': '가상 대표 대사', 'J:작가 메모': '가상 메모'})
    e = w.add_episode('1회'); s = w.add_scene(e, 'S#1')
    w.sync_scene(s, [{'kind': 'dialogue', 'speaker': a, 'body': '가상 대사'}, {'kind': 'dialogue', 'speaker': a, 'label': '갑(V.O.)', 'body': '가상 둘'}])
    m = w.add_rel_map('가상 관계'); w.add_node(m, a); w.add_node(m, b); eid = w.add_edge(m, a, b); w.update_edge(eid, label='가상')
    w.add_alias(a, '가상별칭', active=True)
    w.save(); w.close(); return id, a, b, s, m


class Data(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(); FolderPassword.initialise(self.d, 'pw-synthetic'); self.r = StudioCatalog(self.d, 'pw-synthetic')
        self.id, self.a, self.b, self.s, self.m = make(self.r); self.w = self.r.open(self.id)

    def tearDown(self): self.w.close()

    def test_history(self):
        w, a = self.w, self.a
        ch = w.profile_changes(a); self.assertEqual([c['field'] for c in ch][:3], ['대표 대사', '작가 메모', '나이'])
        self.assertEqual([(c['old'], c['new']) for c in w.profile_changes(a, '나이')], [('20', '21'), ('', '20')])
        self.assertEqual(len(w.profile_changes(a, '가상 직업')), 1)
        e = w.profile_changes(a, '나이')[0]; w.restore_profile_field(a, e['id'], 'A:나이')
        p = w.profile(a); self.assertEqual((p['A:나이'], p['C:직업']), ('20', '가상 직업'))                       # 그 항목만
        self.assertEqual(w.profile_changes(a)[0]['new'], '20')                                                     # 되돌린 것도 이력
        w.restore_profile_all(a, e['id']); p = w.profile(a); self.assertEqual((p['A:나이'], p['C:직업']), ('20', ''))   # 그 수정 전 전체
        self.assertEqual(p['A:역할'], '주연')

    def test_trash_purge(self):
        w, a, b = self.w, self.a, self.b
        w.trash_character(a, confirmed=True); rows = w.char_trash_rows(30)
        self.assertEqual((rows[0]['cid'], rows[0]['lines'], rows[0]['expired']), (a, 2, False))
        later = datetime.now(timezone.utc) + timedelta(days=31)
        self.assertTrue(w.char_trash_rows(30, today=later)[0]['expired']); self.assertFalse(w.char_trash_rows(0, today=later)[0]['expired'])   # 무기한
        self.assertTrue(any(c['id'] == a for c in w.characters(include_deleted=True)))                           # 기간이 지나도 자동 삭제 없음
        w.restore_character(a); self.assertEqual(w.char_trash_rows(), []); w.trash_character(a, confirmed=True)
        for bad in (('가상을', b), ('틀린이름', a)):
            with self.assertRaises(ValueError): w.purge_character(bad[1], bad[0], confirmed=True)               # 휴지통 아님 / 이름 불일치
        with self.assertRaises(ValueError): w.purge_character(a, '가상갑')                                        # 확인 없음
        n = w.purge_character(a, '가상갑', confirmed=True); self.assertEqual(n, 2)
        bl = w.blocks(self.s); self.assertEqual([(x[2], x[3], x[4]) for x in bl], [(None, '가상갑', '가상 대사'), (None, '갑(V.O.)', '가상 둘')])   # 화자 글자·본문 보존
        self.assertNotIn(a, [c['id'] for c in w.characters(include_deleted=True)])
        self.assertEqual(w.edges(self.m), []); self.assertEqual([n['cid'] for n in w.nodes(self.m)], [b])
        self.assertEqual(w.db.execute('SELECT COUNT(*) FROM profile_history WHERE cid=?', (a,)).fetchone()[0], 0)
        w.save(); w.close(); self.w = self.r.open(self.id)                                                      # 저장·다시 열기 검사 통과
        self.assertEqual(self.w.blocks(self.s)[0][3], '가상갑')
        x = self.w.add_character('가상갑', ''); self.assertIsNone(self.w.blocks(self.s)[0][2])                  # 같은 이름 새 인물에 자동 연결 없음


try:
    import PySide6  # noqa
    HAVE_QT = True
except ImportError:
    HAVE_QT = False


@unittest.skipUnless(HAVE_QT, 'PySide6 not installed')
class Ui(unittest.TestCase):
    def test_page(self):
        os.environ['DRAMA_STUDIO_SETTINGS_DIR'] = sdir = tempfile.mkdtemp()
        out = os.environ.get('DRAMA_SHOT_DIR') or tempfile.mkdtemp()
        import app_main, ui_charlife
        from device_settings import DeviceSettings
        from PySide6.QtWidgets import QDialog, QMessageBox, QInputDialog
        app = app_main.make_app(['x'])
        d = tempfile.mkdtemp(); FolderPassword.initialise(d, 'pw-synthetic'); r = StudioCatalog(d, 'pw-synthetic')
        id, a, b, s, m = make(r)
        st = DeviceSettings(); st.set('data_folder', d); self.assertEqual(st.get('char_trash_days'), 30)
        saved = (ui_charlife.ProfileHistoryDialog.exec, ui_charlife.CharTrashDialog.exec, ui_charlife.DuplicateCharDialog.exec, QInputDialog.getText, QMessageBox.question, QMessageBox.warning)
        try:
            QMessageBox.question = staticmethod(lambda *x, **k: QMessageBox.Yes)
            mw = app_main.MainWindow(r, st); mw.resize(1500, 950); mw.show(); app.processEvents()
            mw.open_work(id); mw.go('characters'); cp = mw.characters; w = mw.work; cp.cid = a
            def hx(dlg):
                dlg.q.setText('나이'); self.assertEqual(dlg.table.rowCount(), 2); dlg.table.selectRow(0); dlg.restore_field()
                dlg.resize(720, 460); dlg.grab().save(os.path.join(out, 'char_profile_history.png')); return QDialog.Accepted
            ui_charlife.ProfileHistoryDialog.exec = hx; cp.profile_history(); self.assertEqual(w.profile(a)['A:나이'], '20')
            # 복제: 대표 대사만 함께
            def dx(dlg):
                self.assertEqual(dlg.name.text(), '가상갑 - 복제본'); dlg.boxes['G:대표 대사'].setChecked(True); return QDialog.Accepted
            ui_charlife.DuplicateCharDialog.exec = dx; cp.dup()
            new = next(c['id'] for c in w.characters() if c['name'] == '가상갑 - 복제본'); p = w.profile(new)
            self.assertEqual((p['G:대표 대사'], p['J:작가 메모'], p['A:나이']), ('가상 대표 대사', '', '20'))
            self.assertEqual(w.edges(m)[0]['a'], a)                                                               # 관계는 복제 안 함
            # 휴지통 관리: 복원·영구 삭제(이름 입력, 사전 백업)
            w.trash_character(a, confirmed=True); w.trash_character(new, confirmed=True); cp.refresh()
            before = len(r.backups(id))
            def tx(dlg):
                self.assertEqual(dlg.table.rowCount(), 2)
                dlg.days.setCurrentIndex(dlg.days.findData(7)); self.assertEqual(st.get('char_trash_days'), 7)
                row = [i for i, x in enumerate(dlg.rows) if x['cid'] == new][0]; dlg.table.selectRow(row); dlg.restore()
                self.assertEqual(dlg.table.rowCount(), 1)
                dlg.resize(720, 460); dlg.grab().save(os.path.join(out, 'char_trash.png'))
                QInputDialog.getText = staticmethod(lambda *x, **k: ('틀림', True)); dlg.table.selectRow(0); dlg.purge(); self.assertEqual(dlg.table.rowCount(), 1)
                QInputDialog.getText = staticmethod(lambda *x, **k: ('가상갑', True)); dlg.table.selectRow(0); dlg.purge(); self.assertEqual(dlg.table.rowCount(), 0)
                return QDialog.Accepted
            ui_charlife.CharTrashDialog.exec = tx
            QMessageBox.warning = staticmethod(lambda *x, **k: QMessageBox.Ok)
            cp.trash_manager()
            self.assertGreater(len(r.backups(id)), before)                                                       # 영구 삭제 전 백업
            self.assertNotIn(a, [c['id'] for c in w.characters(include_deleted=True)]); self.assertEqual(w.blocks(s)[0][3], '가상갑')
            mw.flush_all(); mw.close(); st.save()
            self.assertNotIn('가상', (Path(sdir) / 'device.json').read_text(encoding='utf-8'))
        finally:
            ui_charlife.ProfileHistoryDialog.exec, ui_charlife.CharTrashDialog.exec, ui_charlife.DuplicateCharDialog.exec, QInputDialog.getText, QMessageBox.question, QMessageBox.warning = saved


if __name__ == '__main__':
    unittest.main()
