"""v1.48 작품 기획·타임라인·메모·할 일 화면 (synthetic data only)."""
import os, tempfile, unittest
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
try:
    import PySide6  # noqa
    HAVE_QT = True
except ImportError:
    HAVE_QT = False


@unittest.skipUnless(HAVE_QT, 'PySide6 not installed')
class PlanningUi(unittest.TestCase):
    def test_pages(self):
        os.environ['DRAMA_STUDIO_SETTINGS_DIR'] = tempfile.mkdtemp()
        out = os.environ.get('DRAMA_SHOT_DIR') or tempfile.mkdtemp()
        import app_main, core, ui_planning
        from app_store import FolderPassword, StudioCatalog
        from device_settings import DeviceSettings
        from PySide6.QtWidgets import QMessageBox
        from PySide6.QtCore import Qt
        orig = (ui_planning.QMessageBox.question, ui_planning.QInputDialog.getText, ui_planning.QInputDialog.getItem)
        answers = []
        ui_planning.QMessageBox.question = staticmethod(lambda *a, **k: QMessageBox.Yes)
        ui_planning.QInputDialog.getText = staticmethod(lambda *a, **k: (answers.pop(0), True))
        ui_planning.QInputDialog.getItem = staticmethod(lambda *a, **k: (answers.pop(0), True))
        try:
            app = app_main.make_app(['x'])
            data = tempfile.mkdtemp(); FolderPassword.initialise(data, 'pw-synthetic')
            r = StudioCatalog(data, 'pw-synthetic'); wid = r.create('가상 기획 작품', '숏드라마'); w = r.open(wid)
            c = w.add_character('가상인물 가'); e = w.add_episode('1회'); s = w.add_scene(e, 'S#1. 가상 옥상')
            w.update_episode(e, meta={'summary': '가상 1회 줄거리'})
            w.set_planning_doc('기획 의도', '가상 기획 의도 문장')
            p1 = w.add_material('장소', '가상 옥상', '바람 부는 곳', data={'alias': '옥상', 'io': '외부', 'links': [{'kind': 'scene', 'id': s}]})
            w.add_material('복선', '가상 열쇠', '첫 등장', data={'status': '미회수'})
            w.add_material('사건', '가상 사건 B', data={'order': 2, 'date': '그해 겨울쯤'}); w.add_material('사건', '가상 사건 A', data={'order': 1})
            w.add_material('아이디어', '가상 아이디어', '보드 카드'); w.add_material('복선', '비밀 복선', '숨김', secret=True)
            w.save(); w.close()
            settings = DeviceSettings(); settings.set('data_folder', data)
            mw = app_main.MainWindow(r, settings); mw.resize(1600, 1000); mw.show(); app.processEvents()
            mw.open_work(wid, go_editor=False); mw.go('planning'); app.processEvents()
            pg = mw.planning
            self.assertIs(mw.stack.currentWidget(), pg)
            self.assertEqual(pg.view.currentData(), 'mixed', 'D mixed view is default')
            # documents
            docs = pg.toc.topLevelItem(0)
            pg.toc.setCurrentItem(docs.child(3)); self.assertEqual(pg.doc_title.text(), '기획 의도'); self.assertEqual(pg.doc.toPlainText(), '가상 기획 의도 문장')
            pg.doc.setPlainText('고친 기획 의도'); pg.save_doc(); self.assertEqual(mw.work.planning_doc('기획 의도'), '고친 기획 의도')
            self.assertEqual(len(mw.work.planning_doc_history('기획 의도')), 1)
            pg.toc.setCurrentItem(docs.child(0)); pg.doc.setPlainText('가상 로그라인'); pg.save_doc(); self.assertEqual(mw.work.info()['logline'], '가상 로그라인')
            pg.toc.setCurrentItem(docs.child(docs.childCount() - 1)); self.assertIn('가상 1회 줄거리', pg.doc.toPlainText()); self.assertTrue(pg.doc.isReadOnly())
            # material category, edit, link navigation
            pg.select_material(p1); app.processEvents()
            self.assertEqual(pg.current, ('cat', '장소')); self.assertEqual(pg.editor.id, p1); self.assertEqual(pg.editor.alias.text(), '옥상')
            mw.grab().save(os.path.join(out, 'planning_mixed.png'))
            pg.editor.body.setPlainText('바람이 세게 부는 곳'); pg.editor.fav.setChecked(True); pg.editor.apply()
            m = mw.work.material(p1); self.assertTrue(m['favorite']); self.assertEqual(m['data']['alias'], '옥상'); self.assertEqual(len(mw.work.material_history(p1)), 1)
            answers[:] = ['인물', '가상인물 가']; pg.editor.add_link(); pg.editor.apply()
            self.assertIn({'kind': 'character', 'id': c}, mw.work.material(p1)['data']['links'])
            self.assertEqual([x['id'] for x in mw.work.backlinks('character', c)], [p1])
            pg.navigate({'kind': 'scene', 'id': s}); self.assertIs(mw.stack.currentWidget(), mw.editor)
            mw.go('planning'); pg.select_material(p1)
            pg.card_mode.setCurrentIndex(1); self.assertEqual(settings.get('material_view'), 'list'); self.assertEqual(pg.cards.count(), 1)
            pg.search.setText('없는검색어'); self.assertEqual(pg.cards.count(), 0); pg.search.setText('')
            # add + trash + restore
            answers[:] = ['새 가상 장소']; pg.add_material(); self.assertEqual(len(mw.work.materials('장소')), 2)
            new = pg.editor.id; pg.editor.trash(); self.assertEqual(len(mw.work.materials('장소')), 1); self.assertEqual(len(mw.work.materials(trash=True)), 1)
            mw.work.trash_material(new, confirmed=True, deleted=False)
            # A editorial: secret excluded by default
            pg.view.setCurrentIndex(1); app.processEvents(); txt = pg.editorial.toPlainText()
            self.assertIn('고친 기획 의도', txt); self.assertNotIn('비밀 복선', txt)
            mw.grab().save(os.path.join(out, 'planning_editorial.png'))
            pg.ed_secret.setChecked(True); self.assertIn('비밀 복선', pg.editorial.toPlainText())
            # C board
            pg.view.setCurrentIndex(2); app.processEvents(); self.assertEqual(len(pg.board.cards), 1)
            card = next(iter(pg.board.cards.values())); card.setPos(300, 40); card.setSelected(True); pg.board.save_pos(card.m['id']); pg.board.resize_sel(1.2)
            b = mw.work.material(card.m['id'])['data']['board']; self.assertEqual((b['x'], b['y']), (300, 40)); self.assertEqual(b['w'], 240)
            n_before = len(mw.work.materials())
            pg.board.refresh(); self.assertEqual(len(mw.work.materials()), n_before, 'board never duplicates material')
            mw.grab().save(os.path.join(out, 'planning_board.png'))
            pg.view.setCurrentIndex(0); self.assertEqual(settings.get('planning_view'), 'mixed')
            # timeline
            mw.go('timeline'); tl = mw.timeline
            self.assertEqual([tl.table.item(i, 3).text() for i in range(tl.table.rowCount())], ['가상 사건 A', '가상 사건 B'])
            self.assertEqual(tl.table.item(1, 1).text(), '그해 겨울쯤')
            tl.table.selectRow(0); tl.shift(1); self.assertEqual([m['title'] for m in mw.work.timeline()], ['가상 사건 B', '가상 사건 A'])
            answers[:] = ['가상 사건 C']; tl.add(); self.assertEqual(mw.work.timeline()[-1]['title'], '가상 사건 C')
            mw.grab().save(os.path.join(out, 'timeline.png'))
            tl.table.selectRow(0); tl.edit(); self.assertIs(mw.stack.currentWidget(), pg); self.assertEqual(mw.work.material(pg.editor.id)['title'], '가상 사건 B')
            # notes & todo
            mw.go('notes'); nt = mw.notes
            nt.new_memo(); nt.memo_title.setText('가상 메모'); nt.memo_body.setPlainText('포스트잇'); nt.save_memo()
            self.assertEqual([m['title'] for m in mw.work.materials('자유 메모')], ['가상 메모'])
            nt.todo_text.setText('가상 할 일'); nt.todo_due.setText('금요일'); nt.add_todo(); self.assertEqual(nt.todos.count(), 1)
            nt.todos.item(0).setCheckState(Qt.Checked); self.assertTrue(mw.work.todos()[0]['done'])
            nt.show_done.setChecked(False); self.assertEqual(nt.todos.count(), 0); nt.show_done.setChecked(True)
            mw.grab().save(os.path.join(out, 'notes_todo.png'))
            self.assertNotIn('가상 메모', mw.work.editorial_text(), 'free memo excluded from planning document')
            nt.todos.setCurrentRow(0); nt.trash_todo(); self.assertEqual(mw.work.todos(), [])
            nt.trash_memo(); self.assertEqual(mw.work.materials('자유 메모'), [])
            self.assertNotIn('가상', settings.path.read_text(encoding='utf-8'), 'no work text in device settings')
            self.assertTrue(mw.flush_all()); mw.close()
        finally:
            ui_planning.QMessageBox.question, ui_planning.QInputDialog.getText, ui_planning.QInputDialog.getItem = orig
            core.STRICT = False


if __name__ == '__main__':
    unittest.main()
