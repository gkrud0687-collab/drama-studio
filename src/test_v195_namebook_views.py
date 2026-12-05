"""v1.95 이름 모음집 보강(3-10·12-10): 여러 낱말·정확히·초성 검색, 성별·역할·작품·장르·태그·즐겨찾기 필터, 정렬(빈 값 아래),
사전·카드·표 보기와 마지막 보기 기억, 표 항목 선택·순서, 상태 색 바꾸기, 빈 항목 숨김, 상세 패널 접기, 같은 이름 확인,
이전 이름 삭제 확인, CSV·TXT·XLSX 출력(메모 기본 제외). 가상 데이터만."""
import io, os, tempfile, unittest, zipfile
from pathlib import Path
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
import nameview as nv


def R(name, **k):
    base = {'id': name, 'name': name, 'source': 'candidate', 'status': '미사용', 'duplicate': False, 'favorite': False, 'tags': [], 'former_names': [], 'index': 'ㄱ'}
    for f in ('meaning', 'hanja', 'english', 'display', 'short', 'nickname', 'pseudonym', 'gender', 'role_major', 'role_minor', 'work', 'genre', 'memo', 'created', 'modified', 'first_used'):
        base.setdefault(f, '')
    base.update(k); return base


ROWS = [R('가상 하늘', meaning='맑은 하늘', gender='여', role_major='주연', tags=['밝음'], created='2026-01-02', favorite=True),
        R('가상 바다', meaning='넓은 바다', gender='남', role_major='조연', work='가상 작품', created='2026-01-01', memo='가상 비밀 메모'),
        R('가상 숲', gender='여', role_minor='주연', tags=['밝음', '조용'], first_used='2026-03-01'),
        R('Virtual Kim', english='Kim', role_major='단역')]


class Data(unittest.TestCase):
    def test_search(self):
        names = lambda rs: [r['name'] for r in rs]
        self.assertEqual(names(nv.search(ROWS, '가상 하늘')), ['가상 하늘'])                    # 여러 낱말 = 모두 포함
        self.assertEqual(names(nv.search(ROWS, '넓은')), ['가상 바다'])                          # 뜻
        self.assertEqual(names(nv.search(ROWS, 'ㄱㅅㅅ')), ['가상 숲'])                          # 초성
        self.assertEqual(names(nv.search(ROWS, '가상하늘', exact=True)), ['가상 하늘'])          # 공백 무시 정확히
        self.assertEqual(nv.search(ROWS, '가상', exact=True), [])
        self.assertEqual(names(nv.search(ROWS, '조용')), ['가상 숲'])                            # 태그
        self.assertEqual(len(nv.search(ROWS, '  ')), 4)

    def test_filter_sort(self):
        names = lambda rs: [r['name'] for r in rs]
        self.assertEqual(names(nv.filter_rows(ROWS, gender='여')), ['가상 하늘', '가상 숲'])
        self.assertEqual(names(nv.filter_rows(ROWS, role='주연')), ['가상 하늘', '가상 숲'])     # 대·소 역할
        self.assertEqual(names(nv.filter_rows(ROWS, tag='밝음', favorite=True)), ['가상 하늘'])
        self.assertEqual(names(nv.filter_rows(ROWS, work='가상 작품')), ['가상 바다'])
        self.assertEqual(names(nv.sort_rows(ROWS, 'created')), ['가상 바다', '가상 하늘', '가상 숲', 'Virtual Kim'])
        self.assertEqual(names(nv.sort_rows(ROWS, 'created', desc=True))[:2], ['가상 하늘', '가상 바다'])   # 빈 값은 내림차순에도 아래
        self.assertEqual(names(nv.sort_rows(ROWS, 'created', desc=True))[2:], ['가상 숲', 'Virtual Kim'])
        self.assertEqual(nv.options(ROWS, 'tags'), ['밝음', '조용'])
        self.assertEqual(nv.clean_cols(['work', 'zzz', 'work', 'image']), ['name', 'work'])
        self.assertEqual(nv.clean_cols([]), nv.TABLE_DEFAULT)

    def test_export(self):
        csvb = nv.export_bytes(ROWS, nv.EXPORT_DEFAULT, 'csv'); text = csvb.decode('utf-8-sig')
        self.assertTrue(csvb.startswith(b'\xef\xbb\xbf')); self.assertIn('이름,뜻,한자', text); self.assertIn('밝음, 조용', text)
        self.assertNotIn('가상 비밀 메모', text)                                                  # 메모 기본 제외
        self.assertIn('가상 비밀 메모', nv.export_bytes(ROWS, ['name', 'memo'], 'csv').decode('utf-8-sig'))
        txt = nv.export_bytes(ROWS, ['name', 'meaning'], 'txt').decode(); self.assertIn('가상 하늘\n  뜻: 맑은 하늘', txt)
        z = zipfile.ZipFile(io.BytesIO(nv.export_bytes(ROWS, ['name', 'gender'], 'xlsx'))); self.assertIn('가상 숲', z.read('xl/worksheets/sheet1.xml').decode())
        with self.assertRaises(ValueError): nv.export_bytes(ROWS, ['name'], 'exe')

    def test_device_keys(self):
        import json
        from device_settings import DeviceSettings
        d = tempfile.mkdtemp()
        Path(d, 'device.json').write_text(json.dumps({'names_view': 'x', 'names_cols': ['work', 'bad'], 'names_colors': {'사용 중': '#abcdef', '가상': '#000000', '보관': 'red'}, 'names_sort': 'created'}), encoding='utf-8')
        s = DeviceSettings(d)
        self.assertEqual((s.get('names_view'), s.get('names_cols'), s.get('names_colors'), s.get('names_sort')), ('dict', ['name', 'work'], {'사용 중': '#ABCDEF'}, 'created'))


try:
    import PySide6  # noqa
    HAVE_QT = True
except ImportError:
    HAVE_QT = False


@unittest.skipUnless(HAVE_QT, 'PySide6 not installed')
class Ui(unittest.TestCase):
    def test_page(self):
        os.environ['DRAMA_STUDIO_SETTINGS_DIR'] = tempfile.mkdtemp()
        import app_main, ui_names
        from app_store import StudioCatalog, FolderPassword
        from device_settings import DeviceSettings
        from namebook import NameBook
        from PySide6.QtWidgets import QMessageBox, QInputDialog, QDialog, QColorDialog
        from PySide6.QtGui import QColor
        app = app_main.make_app(['x'])
        d = tempfile.mkdtemp(); FolderPassword.initialise(d, 'pw-synthetic'); r = StudioCatalog(d, 'pw-synthetic')
        wid = r.create('가상 이름 작품', '웹드라마'); w = r.open(wid); w.add_character('가상 인물'); w.save(); w.close()
        b = NameBook(r); b.add('가상 하늘', gender='여', tags=['밝음'], favorite=True, former_names=['옛 하늘']); b.add('가상 바다', gender='남', memo='가상 메모'); b.save()
        st = DeviceSettings(); st.set('data_folder', d)
        mw = app_main.MainWindow(r, st); mw.resize(1400, 900); mw.show(); mw.go('names'); app.processEvents()
        np = mw.names; saved = (QMessageBox.exec, QMessageBox.clickedButton, QInputDialog.getText, QInputDialog.getItem, QColorDialog.getColor, QMessageBox.question)
        try:
            self.assertEqual(np.list.count(), 3)
            np.filters['gender'].setCurrentIndex(np.filters['gender'].findData('여')); self.assertEqual([x['name'] for x in np.shown], ['가상 하늘'])
            np.filters['gender'].setCurrentIndex(0); np.fav_only.setChecked(True); self.assertEqual(len(np.shown), 1); np.fav_only.setChecked(False)
            np.filters['work'].setCurrentIndex(np.filters['work'].findData('가상 이름 작품')); self.assertEqual([x['name'] for x in np.shown], ['가상 인물']); np.filters['work'].setCurrentIndex(0)
            # 보기 전환 + 기억
            np.view.setCurrentIndex(np.view.findData('table')); self.assertEqual(st.get('names_view'), 'table'); self.assertIs(np.stack.currentWidget(), np.table)
            self.assertEqual(np.table.rowCount(), 3); self.assertEqual(np.table.horizontalHeaderItem(0).text(), '이름')
            np.view.setCurrentIndex(np.view.findData('card')); self.assertEqual(np.cards.count(), 3)
            shot = os.environ.get('DRAMA_SHOT_DIR')
            if shot: np.grab().save(os.path.join(shot, 'v195_names_card.png'))
            saved_exec = ui_names.ColumnsDialog.exec
            ui_names.ColumnsDialog.exec = lambda self: (self.list.item(1).setCheckState(__import__('PySide6.QtCore', fromlist=['Qt']).Qt.Unchecked), QDialog.Accepted)[1]
            np.view.setCurrentIndex(np.view.findData('table')); self.assertTrue(np.choose_cols()); self.assertEqual(st.get('names_cols'), ['name', 'work', 'role_major', 'gender', 'meaning', 'tags'])
            if shot: np.grab().save(os.path.join(shot, 'v195_names_table.png'))
            # 색 바꾸기
            QInputDialog.getItem = lambda *a, **k: ('미사용', True); QColorDialog.getColor = lambda *a, **k: QColor('#123456')
            self.assertTrue(np.choose_colors()); self.assertEqual(st.get('names_colors'), {'미사용': '#123456'})
            # 상세 패널 접기·빈 항목 숨김(참조만)
            np.toggle_panel(); self.assertFalse(np.panel.isVisible()); self.assertFalse(st.get('names_panel')); np.toggle_panel(); self.assertTrue(np.panel.isVisible())
            np.view.setCurrentIndex(np.view.findData('dict'))
            ref = next(x for x in np.shown if x['source'] == 'character'); np.hide_empty.setChecked(True); np.select(ref)
            self.assertFalse(np.form.isRowVisible(np.inputs['memo'])); self.assertTrue(np.form.isRowVisible(np.inputs['name']))
            cand = next(x for x in np.shown if x['name'] == '가상 바다'); np.select(cand); self.assertTrue(np.form.isRowVisible(np.inputs['meaning']))
            # 같은 이름 확인: 취소 → 추가 안 됨, 그대로 추가 → 추가
            want = {'t': '취소'}
            QMessageBox.exec = lambda self: 0; QMessageBox.clickedButton = lambda self: next(x for x in self.buttons() if x.text() == want['t'])
            QInputDialog.getText = lambda *a, **k: ('가상 하늘', True)
            np.add(); self.assertEqual(len(NameBook(r).entries), 2)
            want['t'] = '그대로 추가'; np.add(); self.assertEqual(len(NameBook(r).entries), 3)
            self.assertTrue(any(x['duplicate'] for x in np.shown if x['name'] == '가상 하늘'))
            # 이전 이름 삭제 확인: 아니요면 그대로
            sky = next(x for x in np.shown if x['name'] == '가상 하늘' and x['former_names']); np.select(sky); np.inputs['former_names'].setText('')
            QMessageBox.question = lambda *a, **k: QMessageBox.No; np.apply()
            self.assertEqual(NameBook(r).entries[sky['id']]['former_names'], ['옛 하늘'])
            # 출력: 지금 목록만, 메모 기본 제외, 같은 이름 파일은 새 이름
            out = Path(tempfile.mkdtemp()) / '이름.csv'
            p1 = np.export(str(out), nv.EXPORT_DEFAULT, 'csv'); p2 = np.export(str(out), nv.EXPORT_DEFAULT, 'csv')
            self.assertNotEqual(p1, p2); text = Path(p1).read_text(encoding='utf-8-sig'); self.assertIn('가상 바다', text); self.assertNotIn('가상 메모', text)
            ui_names.ColumnsDialog.exec = saved_exec
        finally:
            QMessageBox.exec, QMessageBox.clickedButton, QInputDialog.getText, QInputDialog.getItem, QColorDialog.getColor, QMessageBox.question = saved
            mw.close()


if __name__ == '__main__':
    unittest.main()
