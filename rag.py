"""
HR RAG 핵심 모듈.
ChromaDB에서 관련 문서를 검색하고 Ollama LLM으로 답변 생성.
"""

import os
from dotenv import load_dotenv

from langchain_ollama import OllamaEmbeddings, OllamaLLM
from langchain_chroma import Chroma
from langchain.prompts import PromptTemplate
from langchain.chains import RetrievalQA

load_dotenv()

OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
LLM_MODEL = os.getenv("LLM_MODEL", "exaone3.5:2.4b")
EMBED_MODEL = os.getenv("EMBED_MODEL", "bge-m3")
CHROMA_PERSIST_DIR = os.getenv("CHROMA_PERSIST_DIR", "./chroma_db")
CHROMA_COLLECTION_NAME = os.getenv("CHROMA_COLLECTION_NAME", "hr_documents")
RETRIEVAL_K = int(os.getenv("RETRIEVAL_K", "3"))

HR_PROMPT = PromptTemplate(
    input_variables=["context", "question"],
    template="""당신은 사내 HR 담당자를 돕는 AI 어시스턴트입니다.
아래 제공된 HR 문서 내용을 바탕으로 질문에 답변하세요.
문서에 없는 내용은 "제공된 문서에서 해당 정보를 찾을 수 없습니다."라고 답하세요.

[HR 문서 내용]
{context}

[질문]
{question}

[답변]""",
)


def build_rag_chain():
    embeddings = OllamaEmbeddings(
        model=EMBED_MODEL,
        base_url=OLLAMA_BASE_URL,
    )

    vectorstore = Chroma(
        collection_name=CHROMA_COLLECTION_NAME,
        embedding_function=embeddings,
        persist_directory=CHROMA_PERSIST_DIR,
    )

    retriever = vectorstore.as_retriever(
        search_type="similarity",
        search_kwargs={"k": RETRIEVAL_K},
    )

    llm = OllamaLLM(
        model=LLM_MODEL,
        base_url=OLLAMA_BASE_URL,
        temperature=0.1,
    )

    chain = RetrievalQA.from_chain_type(
        llm=llm,
        chain_type="stuff",
        retriever=retriever,
        return_source_documents=True,
        chain_type_kwargs={"prompt": HR_PROMPT},
    )

    return chain


def query(chain, question: str) -> dict:
    result = chain.invoke({"query": question})
    return {
        "answer": result["result"],
        "sources": [
            {
                "source": doc.metadata.get("source", "알 수 없음"),
                "page": doc.metadata.get("page", "-"),
                "content": doc.page_content[:200],
            }
            for doc in result["source_documents"]
        ],
    }
