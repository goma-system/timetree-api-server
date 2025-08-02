# Time Machine API Server

FastAPI 기반 Time Machine 스토리지 API 서버입니다.

## 설치 및 실행

```bash
# 의존성 설치
pip install -r requirements.txt

# 개발 서버 실행
python -m app.main
# 또는
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

## Docker 실행

```bash
# 이미지 빌드
docker build -t timemachine-api-server .

# 컨테이너 실행
docker run -p 8000:8000 timemachine-api-server
```

## 테스트

```bash
python -m pytest tests/
```

## 의존성

- FastAPI: REST API 프레임워크
- Firebase Admin: 인증
- Google Cloud Firestore: 데이터베이스
- Redis: 캐싱
- aiohttp: CLI executor와 통신