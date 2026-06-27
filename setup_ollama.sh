#!/bin/bash
# Ollama 설치 및 모델 다운로드 스크립트

echo "=== Ollama 설치 확인 ==="
if ! command -v ollama &> /dev/null; then
    echo "Ollama 설치 중..."
    curl -fsSL https://ollama.com/install.sh | sh
else
    echo "Ollama 이미 설치됨: $(ollama --version)"
fi

echo ""
echo "=== Ollama 서비스 시작 ==="
ollama serve &
sleep 3

echo ""
echo "=== LLM 모델 다운로드 ==="
echo "기본 모델: exaone3.5:2.4b (한국어 지원, 빠름)"
ollama pull exaone3.5:2.4b

echo ""
echo "=== 임베딩 모델 다운로드 ==="
echo "임베딩 모델: bge-m3 (한국어 지원)"
ollama pull bge-m3

echo ""
echo "=== 설치 완료 ==="
echo "설치된 모델 목록:"
ollama list
