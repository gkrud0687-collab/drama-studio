"""v2.13 이름 모음집 PDF·DOCX 출력. 가상 데이터만."""
import io, os, unittest, zipfile
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
import nameview as nv
ROWS = [{'id': 'a', 'name': '가상 하늘', 'meaning': '맑은 하늘', 'status': '미사용'}, {'id': 'b', 'name': '가상 숲', 'status': '미사용'}]


class NamesPdf(unittest.TestCase):
    def test_pdf_docx(self):
        from PySide6.QtWidgets import QApplication
        QApplication.instance() or QApplication([])
        pdf = nv.export_bytes(ROWS, ['name', 'meaning'], 'pdf'); self.assertTrue(pdf.startswith(b'%PDF'))
        d = nv.export_bytes(ROWS, ['name', 'meaning'], 'docx'); z = zipfile.ZipFile(io.BytesIO(d))
        self.assertIn('가상 하늘', z.read('word/document.xml').decode())
        with self.assertRaises(ValueError): nv.export_bytes(ROWS, ['name'], 'exe')


if __name__ == '__main__': unittest.main()
