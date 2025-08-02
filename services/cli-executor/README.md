# Time Machine CLI Executor

스토리지 작업을 실제로 수행하는 CLI executor 서비스입니다.

## 설치 및 실행

```bash
# 의존성 설치
pip install -r requirements.txt

# 서비스 실행
python main.py
# 또는
uvicorn main:app --host 0.0.0.0 --port 8001
```

## Docker 실행

```bash
# 이미지 빌드
docker build -t timemachine-cli-executor .

# 컨테이너 실행 (privileged 권한 필요)
docker run --privileged -p 8001:8001 timemachine-cli-executor
```

## 테스트

```bash
python -m pytest tests/
```

## 의존성

- FastAPI: REST API 프레임워크
- Pydantic: 데이터 검증