"""
HR 문서를 ChromaDB에 인덱싱하는 스크립트.
지원 형식: PDF, Excel(.xlsx), CSV, TXT
DRM 문서: --drm 플래그로 COM 자동화 방식 사용 (Windows 전용)
"""

import os
import sys
import platform
import argparse
from pathlib import Path
from dotenv import load_dotenv

from langchain_community.document_loaders import (
    PyPDFLoader,
    CSVLoader,
    TextLoader,
    UnstructuredExcelLoader,
)
from langchain.text_splitter import RecursiveCharacterTextSplitter
from langchain_ollama import OllamaEmbeddings
from langchain_chroma import Chroma

load_dotenv()

OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
EMBED_MODEL = os.getenv("EMBED_MODEL", "bge-m3")
CHROMA_PERSIST_DIR = os.getenv("CHROMA_PERSIST_DIR", "./chroma_db")
CHROMA_COLLECTION_NAME = os.getenv("CHROMA_COLLECTION_NAME", "hr_documents")
CHUNK_SIZE = int(os.getenv("CHUNK_SIZE", "500"))
CHUNK_OVERLAP = int(os.getenv("CHUNK_OVERLAP", "50"))
PDF_BACKEND = os.getenv("PDF_BACKEND", "pypdf")  # pypdf | acrobat | foxit


def load_document(file_path: str, use_drm: bool = False):
    path = Path(file_path)
    suffix = path.suffix.lower()

    if use_drm and platform.system() != "Windows":
        raise RuntimeError("DRM 모드는 Windows 전용입니다.")

    if suffix in (".xlsx", ".xls"):
        if use_drm:
            from drm_loaders import load_excel_via_com
            return load_excel_via_com(file_path)
        loader = UnstructuredExcelLoader(file_path)
        return loader.load()

    if suffix == ".docx":
        if use_drm:
            from drm_loaders import load_word_via_com
            return load_word_via_com(file_path)
        # DRM 없는 일반 docx
        from langchain_community.document_loaders import Docx2txtLoader
        return Docx2txtLoader(file_path).load()

    if suffix == ".pdf":
        if use_drm:
            if PDF_BACKEND == "foxit":
                from drm_loaders import load_pdf_via_foxit
                return load_pdf_via_foxit(file_path)
            from drm_loaders import load_pdf_via_acrobat
            return load_pdf_via_acrobat(file_path)
        return PyPDFLoader(file_path).load()

    if suffix == ".csv":
        return CSVLoader(file_path, encoding="utf-8").load()

    if suffix == ".txt":
        return TextLoader(file_path, encoding="utf-8").load()

    raise ValueError(f"지원하지 않는 파일 형식: {suffix}")


def ingest(data_dir: str, reset: bool = False, use_drm: bool = False):
    data_path = Path(data_dir)
    if not data_path.exists():
        print(f"[오류] 디렉토리가 존재하지 않음: {data_dir}")
        sys.exit(1)

    supported = {".pdf", ".xlsx", ".xls", ".docx", ".csv", ".txt"}
    files = [f for f in data_path.rglob("*") if f.suffix.lower() in supported]

    if not files:
        print(f"[오류] {data_dir} 에서 처리할 파일을 찾지 못했습니다.")
        sys.exit(1)

    drm_label = " [DRM COM 모드]" if use_drm else ""
    print(f"[1/4] 파일 로드 중...{drm_label} ({len(files)}개 파일)")
    docs = []
    for f in files:
        try:
            loaded = load_document(str(f), use_drm=use_drm)
            docs.extend(loaded)
            print(f"  ✓ {f.name} ({len(loaded)} 페이지/행)")
        except Exception as e:
            print(f"  ✗ {f.name} 로드 실패: {e}")

    if not docs:
        print("[오류] 로드된 문서가 없습니다.")
        sys.exit(1)

    print(f"\n[2/4] 청크 분할 중... (크기: {CHUNK_SIZE}, 오버랩: {CHUNK_OVERLAP})")
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=CHUNK_SIZE,
        chunk_overlap=CHUNK_OVERLAP,
        separators=["\n\n", "\n", ".", " ", ""],
    )
    chunks = splitter.split_documents(docs)
    print(f"  → {len(docs)}개 문서 → {len(chunks)}개 청크")

    print(f"\n[3/4] 임베딩 모델 초기화 중... ({EMBED_MODEL})")
    embeddings = OllamaEmbeddings(
        model=EMBED_MODEL,
        base_url=OLLAMA_BASE_URL,
    )

    print(f"\n[4/4] ChromaDB에 저장 중... ({CHROMA_PERSIST_DIR})")
    if reset and Path(CHROMA_PERSIST_DIR).exists():
        import shutil
        shutil.rmtree(CHROMA_PERSIST_DIR)
        print("  기존 DB 초기화 완료")

    vectorstore = Chroma.from_documents(
        documents=chunks,
        embedding=embeddings,
        collection_name=CHROMA_COLLECTION_NAME,
        persist_directory=CHROMA_PERSIST_DIR,
    )

    print(f"\n완료! {len(chunks)}개 청크가 저장되었습니다.")
    return vectorstore


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="HR 문서 인덱싱")
    parser.add_argument("data_dir", help="HR 문서가 있는 디렉토리 경로")
    parser.add_argument("--reset", action="store_true", help="기존 DB를 초기화하고 재인덱싱")
    parser.add_argument("--drm", action="store_true", help="DRM 문서 COM 모드 (Windows 전용)")
    args = parser.parse_args()

    ingest(args.data_dir, reset=args.reset, use_drm=args.drm)
