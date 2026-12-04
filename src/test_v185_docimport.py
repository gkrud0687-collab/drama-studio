"""v1.85 일반 문서 가져오기(TXT·DOCX): 고른 파일 하나만 읽기, 글자 규칙으로만 회차·씬·대사 구분, 정확히 같은 이름만 화자 연결(자동 등록 없음),
지금 작품 뒤에 새 회차로 추가(기존 원고·원본 파일 불변), HWP·PDF 거부, 크기·압축 폭탄 제한. 가상 데이터만."""
import hashlib, os, tempfile, unittest, zipfile
from pathlib import Path
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
from app_store import StudioCatalog, FolderPassword
import docimport

TXT = """1회
S#1. 가상 카페 - 낮
가상 지문이다.
가상 가람: 가상 대사 하나
(웃으며)
가상 나래: 가상 대사 둘

S#2. 가상 거리
지문만 있는 가상 씬.
2회
씬 3 가상 옥상
가상 가람 : 다시 가상 대사
"""


def make_docx(path):
    from docx import Document
    d = Document()
    for line in TXT.strip().split('\n'): d.add_paragraph(line)
    d.save(path)


class Data(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())

    def test_txt_encodings_and_parse(self):
        p = self.dir / '가상원고.txt'; p.write_bytes(TXT.encode('cp949'))
        lines, kind = docimport.read_lines(p); self.assertIn('CP949', kind)
        p.write_text(TXT, encoding='utf-8-sig'); lines, kind = docimport.read_lines(p); self.assertIn('UTF-8', kind)
        eps, st = docimport.parse(lines, None, [('a' * 32, '가상 가람')])
        self.assertEqual([(e['title'], [s['heading'] for s in e['scenes']]) for e in eps], [('1회', ['S#1. 가상 카페 - 낮', 'S#2. 가상 거리']), ('2회', ['씬 3 가상 옥상'])])
        r = eps[0]['scenes'][0]['rows']
        self.assertEqual([x['kind'] for x in r], ['action', 'dialogue', 'parenthetical', 'dialogue'])
        self.assertEqual((r[1]['speaker'], r[3]['speaker'], r[3]['label']), ('a' * 32, None, '가상 나래'))
        self.assertEqual((st['episodes'], st['scenes'], st['dialogue'], st['linked'], st['unregistered']), (2, 3, 3, 2, ['가상 나래']))
        # 규칙을 끄면 그대로 따름
        eps, st = docimport.parse(lines, {'episode': False, 'scene': ['sharp'], 'dialogue': 'none'}, [], '가상 제목')
        self.assertEqual([e['title'] for e in eps], ['가상 제목']); self.assertEqual(st['dialogue'], 0)
        self.assertEqual([s['heading'] for s in eps[0]['scenes']], ['도입', 'S#1. 가상 카페 - 낮', 'S#2. 가상 거리'])   # 회차 줄은 지문으로
        # 동명이인은 연결하지 않음
        eps, st = docimport.parse(lines, None, [('a' * 32, '가상 가람'), ('b' * 32, '가상 가람')]); self.assertEqual(st['linked'], 0)

    def test_docx_and_rejects(self):
        p = self.dir / '가상.docx'; make_docx(p)
        lines, kind = docimport.read_lines(p); self.assertEqual(kind, 'DOCX')
        self.assertEqual(docimport.parse(lines)[1]['scenes'], 3)
        for ext in ('.hwp', '.hwpx', '.pdf', '.doc', '.xyz'):
            q = self.dir / ('가상' + ext); q.write_bytes(b'x')
            with self.assertRaises(docimport.ImportError_): docimport.read_lines(q)
        with self.assertRaises(docimport.ImportError_): docimport.read_lines(self.dir / '없음.txt')
        bad = self.dir / '깨짐.docx'; bad.write_bytes(b'not a zip')
        with self.assertRaises(docimport.ImportError_): docimport.read_lines(bad)
        bomb = self.dir / '폭탄.docx'
        with zipfile.ZipFile(bomb, 'w', zipfile.ZIP_DEFLATED) as z:
            z.writestr('word/document.xml', '<x/>'); z.writestr('big.bin', b'\0' * (docimport.MAX_UNZIPPED + 10))
        with self.assertRaises(docimport.ImportError_): docimport.read_lines(bomb)
        big = self.dir / '큼.txt'; big.write_bytes(b'a' * (docimport.MAX_BYTES + 1))
        with self.assertRaises(docimport.ImportError_): docimport.read_lines(big)
        sym = self.dir / '링크.txt'
        try: sym.symlink_to(self.dir / '가상.docx')
        except OSError: return
        with self.assertRaises(docimport.ImportError_): docimport.read_lines(sym)

    def test_no_network_no_ai(self):
        src = Path(docimport.__file__).read_text(encoding='utf-8')
        for bad in ('socket', 'urllib', 'requests', 'http', 'subprocess', 'os.system', 'openai', 'anthropic'):
            self.assertNotIn(bad, src)

    def test_apply_appends(self):
        d = tempfile.mkdtemp(); FolderPassword.initialise(d, 'pw-synthetic'); r = StudioCatalog(d, 'pw-synthetic')
        wid = r.create('가상 가져오기', '웹드라마'); w = r.open(wid)
        try:
            a = w.add_character('가상 가람'); e0 = w.add_episode('기존 1회'); s0 = w.add_scene(e0, 'S#0'); w.sync_scene(s0, [{'kind': 'action', 'body': '가상 기존'}])
            eps, st = docimport.parse(TXT.split('\n'), None, [(c['id'], c['name']) for c in w.characters()])
            new = docimport.apply(w, eps)
            self.assertEqual([e['title'] for e in w.episodes()], ['기존 1회', '1회', '2회'])
            self.assertEqual([b[4] for b in w.blocks(s0)], ['가상 기존'])
            first = w.scenes(new[0])[0]['id']; bl = w.blocks(first)
            self.assertEqual([(b[1], b[2]) for b in bl][1:4], [('dialogue', a), ('parenthetical', None), ('dialogue', None)]); self.assertEqual(bl[3][3], '가상 나래')
            self.assertEqual([c['name'] for c in w.characters()], ['가상 가람'])                # 미등록 화자 자동 등록 없음
        finally: w.close()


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
        import app_main, ui_docimport
        from device_settings import DeviceSettings
        from PySide6.QtWidgets import QDialog, QFileDialog, QMessageBox
        app = app_main.make_app(['x'])
        d = tempfile.mkdtemp(); FolderPassword.initialise(d, 'pw-synthetic'); r = StudioCatalog(d, 'pw-synthetic')
        wid = r.create('가상 문서 가져오기', '웹드라마'); w = r.open(wid); w.add_character('가상 가람'); e = w.add_episode('기존 회차'); w.add_scene(e, 'S#0'); w.save(); w.close()
        src = Path(tempfile.mkdtemp()) / '가상 원고.docx'; make_docx(src); digest = hashlib.sha256(src.read_bytes()).hexdigest()
        st = DeviceSettings(); st.set('data_folder', d)
        mw = app_main.MainWindow(r, st); mw.resize(1500, 950); mw.show(); app.processEvents()
        saved = (ui_docimport.DocImportDialog.exec, QFileDialog.getOpenFileName, QMessageBox.warning)
        warned = []
        try:
            mw.open_work(wid, go_editor=False); mw.go('episodes'); app.processEvents()
            QMessageBox.warning = lambda *a, **k: warned.append(a[2])
            def cancel(dlg):
                QFileDialog.getOpenFileName = lambda *a, **k: (str(src.with_suffix('.hwp')), '')
                src.with_suffix('.hwp').write_bytes(b'x'); dlg.choose(); self.assertIn('HWP', warned[-1]); self.assertFalse(dlg.ok.isEnabled())
                return QDialog.Rejected
            ui_docimport.DocImportDialog.exec = cancel
            self.assertFalse(mw.episodes.import_doc()); self.assertEqual(len(mw.work.episodes()), 1)
            def ok(dlg):
                QFileDialog.getOpenFileName = lambda *a, **k: (str(src), '')
                dlg.choose(); self.assertIn('DOCX', dlg.file_lbl.text()); self.assertIn('씬 3', dlg.summary.text()); self.assertIn('가상 나래', dlg.unreg.text())
                self.assertEqual(dlg.tree.topLevelItemCount(), 2); self.assertEqual(dlg.rows.count(), 4); self.assertIn('[대사] 가상 가람: 가상 대사 하나', dlg.rows.item(1).text())
                dlg.ep_box.setChecked(False); self.assertEqual(dlg.tree.topLevelItemCount(), 1); dlg.ep_box.setChecked(True)
                dlg.resize(1000, 680); app.processEvents(); dlg.grab().save(os.path.join(out, 'docimport_preview.png'))
                dlg.do_import(); return QDialog.Accepted
            ui_docimport.DocImportDialog.exec = ok
            self.assertTrue(mw.episodes.import_doc()); app.processEvents()
            self.assertEqual([x['title'] for x in mw.work.episodes()], ['기존 회차', '1회', '2회'])
            self.assertEqual(hashlib.sha256(src.read_bytes()).hexdigest(), digest)                  # 원본 불변
            mw.grab().save(os.path.join(out, 'docimport_done.png'))
            mw.flush_all(); mw.close(); st.save()
            self.assertNotIn('가상', (Path(sdir) / 'device.json').read_text(encoding='utf-8'))
        finally:
            ui_docimport.DocImportDialog.exec, QFileDialog.getOpenFileName, QMessageBox.warning = saved


if __name__ == '__main__':
    unittest.main()
