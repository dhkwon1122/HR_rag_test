"""
HR RAG 대화형 CLI 인터페이스.
실행: python chat.py
"""

import sys
from pathlib import Path
from rag import build_rag_chain, query


def print_result(result: dict):
    print("\n" + "=" * 60)
    print("[답변]")
    print(result["answer"])
    print("\n[참고 문서]")
    for i, src in enumerate(result["sources"], 1):
        print(f"  {i}. {Path(src['source']).name} (페이지: {src['page']})")
        print(f"     {src['content'].strip()[:100]}...")
    print("=" * 60 + "\n")


def main():
    chroma_dir = Path("./chroma_db")
    if not chroma_dir.exists():
        print("[오류] 아직 문서가 인덱싱되지 않았습니다.")
        print("먼저 아래 명령어를 실행하세요:")
        print("  python ingest.py ./data")
        sys.exit(1)

    print("HR RAG 시스템 초기화 중...")
    chain = build_rag_chain()
    print("준비 완료! 질문을 입력하세요. (종료: 'exit' 또는 Ctrl+C)\n")

    while True:
        try:
            question = input("질문: ").strip()
        except (KeyboardInterrupt, EOFError):
            print("\n종료합니다.")
            break

        if not question:
            continue
        if question.lower() in ("exit", "quit", "종료"):
            print("종료합니다.")
            break

        print("검색 및 답변 생성 중...")
        result = query(chain, question)
        print_result(result)


if __name__ == "__main__":
    main()
