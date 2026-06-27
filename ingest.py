"""
HR 문서를 ChromaDB에 인덱싱하는 스크립트.
지원 형식: PDF, Excel(.xlsx), CSV, TXT
"""

import os
import sys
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


def load_document(file_path: str):
    path = Path(file_path)
    suffix = path.suffix.lower()

    if suffix == ".pdf":
        loader = PyPDFLoader(file_path)
    elif suffix in (".xlsx", ".xls"):
        loader = UnstructuredExcelLoader(file_path)
    elif suffix == ".csv":
        loader = CSVLoader(file_path, encoding="utf-8")
    elif suffix == ".txt":
        loader = TextLoader(file_path, encoding="utf-8")
    else:
        raise ValueError(f"지원하지 않는 파일 형식: {suffix}")

    return loader.load()


def ingest(data_dir: str, reset: bool = False):
    data_path = Path(data_dir)
    if not data_path.exists():
        print(f"[오류] 디렉토리가 존재하지 않음: {data_dir}")
        sys.exit(1)

    supported = {".pdf", ".xlsx", ".xls", ".csv", ".txt"}
    files = [f for f in data_path.rglob("*") if f.suffix.lower() in supported]

    if not files:
        print(f"[오류] {data_dir} 에서 처리할 파일을 찾지 못했습니다.")
        sys.exit(1)

    print(f"[1/4] 파일 로드 중... ({len(files)}개 파일)")
    docs = []
    for f in files:
        try:
            loaded = load_document(str(f))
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
    args = parser.parse_args()

    ingest(args.data_dir, reset=args.reset)
