"""
HR RAG FastAPI 서버.
실행: uvicorn api:app --host 0.0.0.0 --port 8000
"""

import os
import asyncio
from pathlib import Path
from typing import AsyncGenerator

from fastapi import FastAPI, HTTPException, UploadFile, File
from fastapi.responses import StreamingResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from dotenv import load_dotenv

from rag import build_rag_chain, query
from ingest import ingest

load_dotenv()

app = FastAPI(title="HR RAG API", version="1.0.0")

# 전역 RAG 체인 (최초 요청 시 초기화)
_chain = None


def get_chain():
    global _chain
    if _chain is None:
        chroma_dir = Path(os.getenv("CHROMA_PERSIST_DIR", "./chroma_db"))
        if not chroma_dir.exists():
            raise HTTPException(
                status_code=503,
                detail="문서가 아직 인덱싱되지 않았습니다. /ingest 엔드포인트로 먼저 문서를 업로드하세요.",
            )
        _chain = build_rag_chain()
    return _chain


class QueryRequest(BaseModel):
    question: str


class SourceDoc(BaseModel):
    source: str
    page: str | int
    content: str


class QueryResponse(BaseModel):
    answer: str
    sources: list[SourceDoc]


@app.get("/", response_class=HTMLResponse)
async def root():
    html_path = Path("static/index.html")
    if html_path.exists():
        return html_path.read_text(encoding="utf-8")
    return HTMLResponse("<h3>static/index.html 파일이 없습니다.</h3>")


@app.get("/health")
async def health():
    chroma_dir = Path(os.getenv("CHROMA_PERSIST_DIR", "./chroma_db"))
    return {
        "status": "ok",
        "indexed": chroma_dir.exists(),
        "llm_model": os.getenv("LLM_MODEL", "exaone3.5:2.4b"),
        "embed_model": os.getenv("EMBED_MODEL", "bge-m3"),
    }


@app.post("/query", response_model=QueryResponse)
async def query_endpoint(req: QueryRequest):
    if not req.question.strip():
        raise HTTPException(status_code=400, detail="질문을 입력해주세요.")

    chain = get_chain()
    # CPU 바운드 작업을 별도 스레드에서 실행
    loop = asyncio.get_event_loop()
    result = await loop.run_in_executor(None, query, chain, req.question)

    return QueryResponse(
        answer=result["answer"],
        sources=[SourceDoc(**s) for s in result["sources"]],
    )


@app.post("/query/stream")
async def query_stream(req: QueryRequest):
    """스트리밍 응답 (CPU 느린 환경에서 UX 개선)"""
    if not req.question.strip():
        raise HTTPException(status_code=400, detail="질문을 입력해주세요.")

    chain = get_chain()

    async def event_stream() -> AsyncGenerator[str, None]:
        loop = asyncio.get_event_loop()
        result = await loop.run_in_executor(None, query, chain, req.question)

        answer = result["answer"]
        # 토큰 단위 흉내 (실제 스트리밍처럼 보이게)
        for char in answer:
            yield f"data: {char}\n\n"
            await asyncio.sleep(0.01)

        sources_text = "\n".join(
            f"[{s['source']} p.{s['page']}]" for s in result["sources"]
        )
        yield f"event: sources\ndata: {sources_text}\n\n"
        yield "event: done\ndata: \n\n"

    return StreamingResponse(event_stream(), media_type="text/event-stream")


@app.post("/ingest")
async def ingest_endpoint(
    files: list[UploadFile] = File(...),
    reset: bool = False,
):
    """문서 업로드 및 인덱싱"""
    global _chain

    upload_dir = Path("./uploaded_docs")
    upload_dir.mkdir(exist_ok=True)

    saved = []
    for file in files:
        dest = upload_dir / file.filename
        dest.write_bytes(await file.read())
        saved.append(str(dest))

    try:
        ingest(str(upload_dir), reset=reset)
        _chain = None  # 체인 재초기화 강제
        return {"status": "ok", "indexed_files": [f.filename for f in files]}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


app.mount("/static", StaticFiles(directory="static"), name="static")
