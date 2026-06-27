# HR RAG 시스템 (온프레미스)

HR 문서 기반 질의응답 시스템. Ollama + ChromaDB로 완전 로컬 동작.

## 스택

| 구성 요소 | 도구 |
|-----------|------|
| LLM | exaone3.5:2.4b (Ollama) |
| 임베딩 | bge-m3 (Ollama) |
| 벡터 DB | ChromaDB |
| 프레임워크 | LangChain |
| Web API | FastAPI + Uvicorn |

## 설치 및 실행

### 1. Ollama + 모델 설치

```bash
chmod +x setup_ollama.sh
./setup_ollama.sh
```

### 2. Python 패키지 설치

```bash
pip install -r requirements.txt
```

### 3. 환경변수 설정

```bash
cp .env.example .env
# .env 파일에서 필요한 값 수정
```

### 4. HR 문서 인덱싱

```bash
# 샘플 데이터로 테스트
python ingest.py ./data

# 실제 데이터 인덱싱
python ingest.py /path/to/hr_documents

# 기존 DB 초기화 후 재인덱싱
python ingest.py ./data --reset
```

### 5-A. CLI 대화

```bash
python chat.py
```

### 5-B. 웹 인터페이스 (FastAPI)

```bash
uvicorn api:app --host 0.0.0.0 --port 8000
```

브라우저에서 `http://localhost:8000` 접속.
사내 다른 PC에서 접근 시: `http://<데스크톱IP>:8000`

**API 엔드포인트**

| 엔드포인트 | 설명 |
|-----------|------|
| `GET /` | 웹 채팅 UI |
| `GET /health` | 서버/인덱싱 상태 확인 |
| `POST /query` | 질문 → 답변 (JSON) |
| `POST /query/stream` | 질문 → 스트리밍 답변 (SSE) |
| `POST /ingest` | 파일 업로드 및 인덱싱 |

## 지원 파일 형식

- PDF (`.pdf`)
- Excel (`.xlsx`, `.xls`)
- CSV (`.csv`)
- 텍스트 (`.txt`)

## LLM 모델 변경

`.env` 파일에서 수정:

```
# 빠른 응답 (기본)
LLM_MODEL=exaone3.5:2.4b

# 더 나은 품질 (느림, RAM ~5GB 필요)
LLM_MODEL=exaone3.5:7.8b
```

모델 변경 후 Ollama에서 pull 필요:
```bash
ollama pull exaone3.5:7.8b
```
