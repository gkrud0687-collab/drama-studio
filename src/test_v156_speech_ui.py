"""v1.56 시기별 프로필·말투·호칭·대사 화면. 가상 데이터만 사용."""
import os, tempfile, unittest, zipfile
from pathlib import Path
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
try:
    import PySide6  # noqa
    HAVE_QT = True
except ImportError:
    HAVE_QT = False


@unittest.skipUnless(HAVE_QT, 'PySide6 not installed')
class SpeechUi(unittest.TestCase):
    def test_periods_speech_lines(self):
        os.environ['DRAMA_STUDIO_SETTINGS_DIR'] = sdir = tempfile.mkdtemp()
        out = os.environ.get('DRAMA_SHOT_DIR') or tempfile.mkdtemp()
        import app_main, ui_speech, ui_storage
        from app_store import FolderPassword, StudioCatalog
        from device_settings import DeviceSettings
        from PySide6.QtWidgets import QMessageBox, QDialog
        app = app_main.make_app(['x'])
        saved = {(QMessageBox, 'question'): QMessageBox.question, (QMessageBox, 'information'): QMessageBox.information,
                 (QMessageBox, 'warning'): QMessageBox.warning, (ui_storage, 'ask_save_path'): ui_storage.ask_save_path}
        for cls in (ui_speech.PeriodDialog, ui_speech.AddressDialog, ui_speech.SwapDialog): saved[(cls, 'exec')] = cls.exec
        msgs = []
        QMessageBox.question = staticmethod(lambda *a, **k: QMessageBox.Yes)
        QMessageBox.information = staticmethod(lambda *a, **k: msgs.append(a[2]) or QMessageBox.Ok)
        QMessageBox.warning = staticmethod(lambda *a, **k: msgs.append(a[2]) or QMessageBox.Ok)
        try:
            data = tempfile.mkdtemp(); FolderPassword.initialise(data, 'pw-synthetic'); r = StudioCatalog(data, 'pw-synthetic')
            wid = r.create('가상 말투 작품', '웹드라마'); w = r.open(wid)
            a = w.add_character('가상 가람'); b = w.add_character('가상 가온')
            e1 = w.add_episode('1회'); e2 = w.add_episode('2회')
            s1 = w.add_scene(e1, 'S#1. 가상 골목'); s2 = w.add_scene(e2, 'S#2. 가상 사무실')
            w.sync_scene(s1, [{'kind': 'action', 'body': '가상 지문'}, {'kind': 'dialogue', 'body': '가상 첫 대사', 'speaker': a}, {'kind': 'dialogue', 'body': '가상 대답', 'speaker': b}])
            w.sync_scene(s2, [{'kind': 'dialogue', 'body': '가상 회의 대사', 'speaker': a}, {'kind': 'dialogue', 'body': '가상 보고', 'speaker': b}])
            w.update_scene(s2, meta={'story_date': '2026-07-01'})
            w.update_profile(a, {'A:생일': '1996-06-01', 'C:직업': '가상 작가'})
            w.save(); w.close()
            settings = DeviceSettings(); settings.set('data_folder', data); settings.set('char_display', 'list'); settings.set('char_group', 'none'); settings.set('last_work', wid)
            mw = app_main.MainWindow(r, settings); mw.resize(1600, 1000); mw.show(); app.processEvents()
            mw.go('characters'); pg = mw.characters; app.processEvents()
            pg.list.setCurrentRow(0); self.assertEqual(pg.cid, a)
            # 시기 추가 → 상단 선택 → 시기 값 저장 (공통은 그대로)
            def per_exec(d):
                d.name.setText('가상 어린 시절'); d.start.setCurrentIndex(d.start.findData(e1)); d.end.setCurrentIndex(d.end.findData(e1)); return QDialog.Accepted
            ui_speech.PeriodDialog.exec = per_exec
            pg.tabs.setCurrentWidget(pg.periods_tab); pg.periods_tab.add()
            pid = mw.work.periods(a)[0]['id']; self.assertEqual(pg.period, pid); self.assertEqual(pg.period_box.count(), 2)
            self.assertFalse(pg.name.isEnabled()); self.assertTrue(pg.fields['C:직업'].isEnabled())
            pg.fields['C:직업'].setText('가상 학생'); pg.apply()
            self.assertEqual(mw.work.profile_at(a, pid)['C:직업'], '가상 학생'); self.assertEqual(mw.work.profile(a)['C:직업'], '가상 작가')
            self.assertTrue(pg.fields['C:직업'].font().bold())
            app.processEvents(); mw.grab().save(os.path.join(out, 'character_period.png'))
            pg.period_box.setCurrentIndex(0); self.assertEqual(pg.fields['C:직업'].text(), '가상 작가'); self.assertTrue(pg.name.isEnabled())
            # 말투 · 호칭
            pg.tabs.setCurrentWidget(pg.speech); sp = pg.speech
            sp.sit.setText('화날 때'); sp.tone.setText('가상 짧게 끊는 말'); sp.add_tone(); self.assertEqual(sp.tones.rowCount(), 1)
            def addr_exec(d):
                d.dir.setCurrentIndex(0); d.other.setCurrentIndex(d.other.findData(b)); d.term.setText('가상 선배'); return QDialog.Accepted
            ui_speech.AddressDialog.exec = addr_exec; sp.add_addr()
            def addr_exec2(d):
                d.dir.setCurrentIndex(0); d.other.setCurrentIndex(d.other.findData(b)); d.term.setText('가상 팀장님')
                d.scope.setCurrentIndex(d.scope.findData('episode')); d.ep_a.setCurrentIndex(d.ep_a.findData(e2)); return QDialog.Accepted
            ui_speech.AddressDialog.exec = addr_exec2; sp.add_addr()
            self.assertEqual(sp.addr.rowCount(), 2); self.assertEqual(sp.addr.item(0, 4).text(), '')
            def addr_bad(d):
                d.term.setText('가상 겹침'); d.other.setCurrentIndex(d.other.findData(b))
                d.scope.setCurrentIndex(d.scope.findData('episode')); d.ep_a.setCurrentIndex(d.ep_a.findData(e2)); return QDialog.Accepted
            ui_speech.AddressDialog.exec = addr_bad; sp.add_addr()
            self.assertIn('겹침', [sp.addr.item(i, 4).text() for i in range(sp.addr.rowCount())])
            app.processEvents(); mw.grab().save(os.path.join(out, 'character_speech.png'))
            sp.addr.setCurrentCell(2, 0); sp.del_addr(); self.assertEqual(sp.addr.rowCount(), 2)
            exp = Path(tempfile.mkdtemp())
            ui_storage.ask_save_path = lambda *a_, **k: exp / '호칭표.xlsx'; sp.export('xlsx')
            self.assertIn('가상 팀장님', zipfile.ZipFile(exp / '호칭표.xlsx').read('xl/worksheets/sheet1.xml').decode())
            ui_storage.ask_save_path = lambda *a_, **k: exp / '호칭표.pdf'; sp.export('pdf')
            self.assertTrue((exp / '호칭표.pdf').read_bytes().startswith(b'%PDF')); self.assertEqual(sorted(p.name for p in exp.iterdir()), ['호칭표.pdf', '호칭표.xlsx'])
            # 대사: 검색·문맥·보관·교체·실행 취소
            pg.tabs.setCurrentWidget(pg.lines); ln = pg.lines
            self.assertEqual(ln.list.count(), 2); ln.q.setText('회의'); self.assertEqual(ln.list.count(), 1); ln.q.clear()
            ln.list.setCurrentRow(0); self.assertIn('가상 대답', ln.ctx.toPlainText())
            ln.keep('대표'); ln.kind.setCurrentText('대체'); ln.new_line.setText('가상 고친 대사'); ln.add_own(); self.assertEqual(ln.kept.rowCount(), 2)
            app.processEvents(); mw.grab().save(os.path.join(out, 'character_lines.png'))
            mw.open_scene(s1); mw.go('characters'); pg.tabs.setCurrentWidget(ln); ln.list.setCurrentRow(0)
            ui_speech.SwapDialog.exec = lambda d: QDialog.Rejected; ln.kept.setCurrentCell(1, 1); ln.swap()
            self.assertEqual(mw.work.blocks(s1)[1][4], '가상 첫 대사')                       # 취소하면 원고 그대로
            ui_speech.SwapDialog.exec = lambda d: QDialog.Accepted; ln.kept.setCurrentCell(1, 1); ln.swap()
            self.assertEqual(mw.work.blocks(s1)[1][4], '가상 고친 대사'); self.assertIn('가상 고친 대사', mw.editor.editor.toPlainText())   # 열린 원고 화면도 다시 읽음
            self.assertTrue(ln.undo_btn.isEnabled()); ln.undo(); self.assertEqual(mw.work.blocks(s1)[1][4], '가상 첫 대사')
            # 참고 패널 '호칭' 탭: 2회 씬은 회차 범위 호칭, 날짜 기준 나이
            mw.open_scene(s2); mw.refresh_reference(); t = mw.ref_address.toPlainText()
            self.assertIn('가상 팀장님', t); self.assertIn('만 30세', t); self.assertIn('가상 짧게 끊는 말', t)
            mw.ref_tabs.setCurrentWidget(mw.ref_address); app.processEvents(); mw.grab().save(os.path.join(out, 'reference_address.png'))
            mw.open_scene(s1); mw.refresh_reference(); self.assertIn('가상 선배', mw.ref_address.toPlainText()); self.assertIn('가상 어린 시절', mw.ref_address.toPlainText())
            mw.flush_all(); mw.close(); settings.save()
            dev = (Path(sdir) / 'device.json').read_text(encoding='utf-8')
            for x in ('가상', '팀장', '선배'): self.assertNotIn(x, dev)
        finally:
            for (cls, name), fn in saved.items(): setattr(cls, name, fn)


if __name__ == '__main__':
    unittest.main()
