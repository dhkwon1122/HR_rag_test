"""
DRM 문서 로더 (Windows COM 자동화 방식).
인가된 애플리케이션(Excel/Word/Acrobat)이 복호화하므로 DRM 정책 준수.
Windows 전용, pywin32 필요.
"""

import time
import pythoncom
from pathlib import Path
from langchain_core.documents import Document


def load_excel_via_com(file_path: str) -> list[Document]:
    """xlwings로 Excel을 백그라운드에서 열어 시트 데이터 추출."""
    import xlwings as xw

    abs_path = str(Path(file_path).resolve())
    docs = []

    app = xw.App(visible=False, add_book=False)
    try:
        wb = app.books.open(abs_path)
        for sheet in wb.sheets:
            used = sheet.used_range
            if used is None:
                continue
            rows = used.value
            if not rows:
                continue
            # 2D 리스트를 텍스트로 변환
            lines = []
            for row in rows:
                if row is None:
                    continue
                cells = [str(c) if c is not None else "" for c in row]
                line = "\t".join(cells).strip()
                if line:
                    lines.append(line)

            if lines:
                docs.append(Document(
                    page_content="\n".join(lines),
                    metadata={"source": abs_path, "sheet": sheet.name, "page": sheet.name},
                ))
        wb.close()
    finally:
        app.quit()

    return docs


def load_word_via_com(file_path: str) -> list[Document]:
    """Word COM으로 DOCX를 백그라운드에서 열어 단락 단위 추출."""
    import win32com.client

    abs_path = str(Path(file_path).resolve())
    pythoncom.CoInitialize()
    word = None
    try:
        word = win32com.client.Dispatch("Word.Application")
        word.Visible = False
        word.DisplayAlerts = False

        doc = word.Documents.Open(
            abs_path,
            ReadOnly=True,
            AddToRecentFiles=False,
        )
        time.sleep(1)  # DRM 복호화 대기

        paragraphs = []
        for para in doc.Paragraphs:
            text = para.Range.Text.strip()
            # 빈 줄, 페이지 구분자 제거
            if text and text != "\x0c":
                paragraphs.append(text)

        doc.Close(SaveChanges=False)

        if paragraphs:
            # 페이지 단위 분할 (약 1500자 기준)
            page_docs = []
            chunk, page_num = [], 1
            char_count = 0
            for p in paragraphs:
                chunk.append(p)
                char_count += len(p)
                if char_count >= 1500:
                    page_docs.append(Document(
                        page_content="\n".join(chunk),
                        metadata={"source": abs_path, "page": page_num},
                    ))
                    chunk, char_count = [], 0
                    page_num += 1
            if chunk:
                page_docs.append(Document(
                    page_content="\n".join(chunk),
                    metadata={"source": abs_path, "page": page_num},
                ))
            return page_docs

    finally:
        if word:
            word.Quit()
        pythoncom.CoUninitialize()

    return []


def load_pdf_via_acrobat(file_path: str) -> list[Document]:
    """Adobe Acrobat COM으로 PDF를 열어 페이지별 텍스트 추출.
    Adobe Acrobat (유료) 필요. Reader는 COM 텍스트 추출 미지원.
    """
    import win32com.client

    abs_path = str(Path(file_path).resolve())
    pythoncom.CoInitialize()
    app = None
    try:
        app = win32com.client.Dispatch("AcroExch.App")
        app.Hide()

        pdf_doc = win32com.client.Dispatch("AcroExch.PDDoc")
        if not pdf_doc.Open(abs_path):
            raise RuntimeError(f"Acrobat이 파일을 열지 못했습니다: {abs_path}")
        time.sleep(1)

        jso = pdf_doc.GetJSObject()
        num_pages = pdf_doc.GetNumPages()
        docs = []

        for i in range(num_pages):
            page = pdf_doc.AcquirePage(i)
            word_finder = page.CreateWordFinder()
            words = []
            idx = 0
            while True:
                word = word_finder.GetNthWord(idx, 0)
                if word is None:
                    break
                words.append(word)
                idx += 1
            text = " ".join(words).strip()
            if text:
                docs.append(Document(
                    page_content=text,
                    metadata={"source": abs_path, "page": i + 1},
                ))

        pdf_doc.Close()
        return docs

    finally:
        if app:
            app.Exit()
        pythoncom.CoUninitialize()


def load_pdf_via_foxit(file_path: str) -> list[Document]:
    """Foxit PDF 뷰어 COM으로 PDF 텍스트 추출.
    국내 DRM(파수 등)이 Foxit 기반일 때 사용.
    """
    import win32com.client

    abs_path = str(Path(file_path).resolve())
    pythoncom.CoInitialize()
    try:
        foxit = win32com.client.Dispatch("FoxitReader.FoxitReaderApp")
        doc = foxit.OpenDocument(abs_path, "")
        time.sleep(1)

        docs = []
        for i in range(doc.GetPageCount()):
            page = doc.GetPage(i)
            text = page.GetText(0, -1).strip()
            if text:
                docs.append(Document(
                    page_content=text,
                    metadata={"source": abs_path, "page": i + 1},
                ))
        doc.Close()
        return docs

    finally:
        pythoncom.CoUninitialize()
