"""v1.62 작품 생성(2-2): 빠른/상세 4단계 생성, 제목 미정, 같은 작품명 확인, 목표 회차 미리 만들기, 사용자 정의 항목,
생성 취소 확인, 생성 후 이동 화면, 실패 시 불완전한 작품 정리. 가상 데이터만."""
import os, tempfile, unittest
from pathlib import Path
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
from app_store import StudioCatalog, FolderPassword
import newwork


class Data(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(); FolderPassword.initialise(self.d, 'pw-synthetic'); self.r = StudioCatalog(self.d, 'pw-synthetic')

    def test_create_and_custom(self):
        a = newwork.create_work(self.r, '  ', '웹드라마'); w = self.r.open(a)
        self.assertEqual(w.info()['title'], newwork.UNTITLED); w.close()                                   # 제목 미정 허용
        b = newwork.create_work(self.r, '가상 작품', '일반 방송 드라마', {'logline': '가상 로그라인', 'target_episodes': 3, 'episode_runtime': 60},
                                [('가상 항목', ''), ('가상 메모', '내용')], 3)
        w = self.r.open(b)
        try:
            i = w.info(); self.assertEqual((i['logline'], i['total_runtime']), ('가상 로그라인', 180))      # 회차×시간 자동 계산
            self.assertEqual([e['title'] for e in w.episodes()], ['1회', '2회', '3회'])
            self.assertEqual(w.custom_fields(), [('가상 항목', ''), ('가상 메모', '내용')])
            self.assertEqual(w.history(), [])                                                              # 생성은 변경 이력 아님
            w.set_custom_fields([('가상 메모', '바뀜')]); self.assertEqual(w.custom_fields(), [('가상 메모', '바뀜')])
            for bad in ([('', 'x')], [('같음', ''), ('같음', '')], [('x',)], [('가' * 41, '')], [(1, 'x')]):
                with self.assertRaises(ValueError): w.set_custom_fields(bad)
            self.assertEqual(w.custom_fields(), [('가상 메모', '바뀜')])                                    # 실패 시 그대로
            w.save()
        finally: w.close()
        self.assertEqual(sorted(x for x, _ in newwork.same_titles(self.r, ' 가상  작품 ')), [b])           # 띄어쓰기 무시
        self.assertEqual(newwork.same_titles(self.r, '다른 가상'), [])
        raw = (Path(self.d) / f'{b}.vault').read_bytes(); self.assertNotIn('가상 메모'.encode(), raw)        # 암호화
        with self.assertRaises(ValueError): newwork.create_work(self.r, 'x', '없는 유형')
        with self.assertRaises(ValueError): newwork.create_work(self.r, 'x', '웹드라마', episodes=newwork.MAX_PRECREATE + 1)

    def test_failure_leaves_nothing(self):
        before = sorted(p.name for p in Path(self.d).iterdir())
        with self.assertRaises(ValueError): newwork.create_work(self.r, '가상 실패', '웹드라마', {'target_episodes': -3})
        with self.assertRaises(ValueError): newwork.create_work(self.r, '가상 실패', '웹드라마', None, [('', '')])
        self.assertEqual(sorted(p.name for p in Path(self.d).iterdir()), before)                           # 불완전한 작품 없음

    def test_no_network(self):
        for f in ('newwork.py', 'ui_newwork.py'):
            src = (Path(__file__).parent / f).read_text(encoding='utf-8')
            for bad in ('socket', 'urllib', 'http', 'subprocess', 'QNetwork'): self.assertNotIn(bad, src)


try:
    import PySide6  # noqa
    HAVE_QT = True
except ImportError:
    HAVE_QT = False


@unittest.skipUnless(HAVE_QT, 'PySide6 not installed')
class Ui(unittest.TestCase):
    def test_dialog(self):
        os.environ['DRAMA_STUDIO_SETTINGS_DIR'] = sdir = tempfile.mkdtemp()
        out = os.environ.get('DRAMA_SHOT_DIR') or tempfile.mkdtemp()
        import app_main, ui_newwork, ui_workinfo
        from device_settings import DeviceSettings
        from PySide6.QtWidgets import QMessageBox, QDialog
        app = app_main.make_app(['x'])
        saved = (QMessageBox.question, QMessageBox.warning, QMessageBox.information, ui_newwork.NewWorkDialog.exec, ui_workinfo.WorkInfoDialog.exec)
        asked = []; answer = [QMessageBox.Yes]; warned = []
        QMessageBox.question = staticmethod(lambda *a, **k: asked.append(a[2]) or answer[0])
        QMessageBox.warning = staticmethod(lambda *a, **k: warned.append(a[2]) or QMessageBox.Ok)
        QMessageBox.information = staticmethod(lambda *a, **k: QMessageBox.Ok)
        try:
            d = tempfile.mkdtemp(); FolderPassword.initialise(d, 'pw-synthetic'); r = StudioCatalog(d, 'pw-synthetic')
            first = r.create('가상 작품', '웹드라마')
            st = DeviceSettings(); st.set('data_folder', d)
            mw = app_main.MainWindow(r, st); mw.resize(1400, 900); mw.show(); app.processEvents()
            # 빠른 생성: 두 항목만 보임
            dlg = ui_newwork.NewWorkDialog(mw, r); dlg.show(); app.processEvents()
            self.assertFalse(dlg.w['subtitle'].isVisible()); self.assertTrue(dlg.w['title'].isVisible()); self.assertFalse(dlg.next_btn.isVisible())
            dlg.create(); self.assertIn('작품명을 입력', warned[-1]); self.assertIsNone(dlg.created)           # 필수 항목
            dlg.w['title'].setText('가상 작품'); answer[0] = QMessageBox.No; dlg.create()
            self.assertIn('같은 이름의 작품이 1개', asked[-1]); self.assertIsNone(dlg.created)                  # 같은 이름 경고 → 취소
            n = len(asked); dlg.reject(); self.assertEqual(len(asked), n + 1); self.assertTrue(dlg.isVisible())  # 입력 있으면 닫기 확인
            dlg.close() if False else None
            # 상세 생성 4단계
            dlg.detail.setChecked(True); app.processEvents()
            self.assertTrue(dlg.next_btn.isVisible()); self.assertIn('1/4', dlg.step.text())
            dlg.next_btn.click(); self.assertIn('2/4', dlg.step.text()); dlg.w['logline'].setPlainText('가상 로그라인')
            dlg.next_btn.click(); dlg.w['target_episodes'].setValue(4); dlg.w['episode_runtime'].setValue(50); dlg.pre.setChecked(True)
            self.assertEqual(dlg.w['total_runtime'].value(), 200)
            dlg.next_btn.click(); self.assertIn('4/4', dlg.step.text()); self.assertFalse(dlg.next_btn.isEnabled())
            dlg.custom.add('가상 항목', '가상 내용')
            dlg.grab().save(os.path.join(out, 'new_work_detail.png'))
            dlg.w['title'].setText('가상 새 작품'); dlg.after_box.setCurrentIndex(dlg.after_box.findData('characters')); dlg.create()
            self.assertTrue(dlg.created); new = dlg.created; self.assertEqual(dlg.after, 'characters')
            w = r.open(new)
            try:
                self.assertEqual((w.info()['logline'], w.info()['total_runtime'], len(w.episodes())), ('가상 로그라인', 200, 4))
                self.assertEqual(w.custom_fields(), [('가상 항목', '가상 내용')])
            finally: w.close()
            dlg.deleteLater()
            # 홈에서 만들기 → 고른 화면으로 이동
            def ex(self_):
                self_.w['title'].setText('가상 셋째'); self_.after_box.setCurrentIndex(self_.after_box.findData('planning')); self_.create(); return QDialog.Accepted if self_.created else 0
            ui_newwork.NewWorkDialog.exec = ex
            mw.home.new_work(); self.assertEqual(mw.work.info()['title'], '가상 셋째'); self.assertIs(mw.stack.currentWidget(), mw.pages['planning'])
            def ex2(self_):
                self_.untitled.setChecked(True); self_.create(); return QDialog.Accepted
            ui_newwork.NewWorkDialog.exec = ex2
            mw.home.new_work(); self.assertEqual(mw.work.info()['title'], newwork.UNTITLED); self.assertIs(mw.stack.currentWidget(), mw.pages['episodes'])
            # 빈 입력은 확인 없이 닫힘
            dlg = ui_newwork.NewWorkDialog(mw, r); n = len(asked); dlg.reject(); self.assertEqual(len(asked), n); dlg.deleteLater()
            # 상세 정보 창: 사용자 정의 항목 수정
            def ex3(self_):
                self_.custom.add('가상 추가', ''); self_.apply(); return QDialog.Accepted
            ui_workinfo.WorkInfoDialog.exec = ex3
            mw.go('home'); mw.home.refresh()
            for i in range(mw.home.works.count()):
                if mw.home.works.item(i).data(app_main.Qt.UserRole) == first: mw.home.works.setCurrentRow(i)
            mw.home.edit_info()
            w = r.open(first); self.assertEqual(w.custom_fields(), [('가상 추가', '')]); w.close()
            mw.flush_all(); mw.close(); st.save()
            self.assertNotIn('가상', (Path(sdir) / 'device.json').read_text(encoding='utf-8'))
        finally:
            QMessageBox.question, QMessageBox.warning, QMessageBox.information, ui_newwork.NewWorkDialog.exec, ui_workinfo.WorkInfoDialog.exec = saved


if __name__ == '__main__':
    unittest.main()
