.PHONY: install test lint fmt check clean help

install:
	uv sync

test:
	uv run python -m pytest project/tests/ -v -m "not live"

test-live:
	uv run python -m pytest project/tests/ -v -m live

lint:
	uv run ruff check project/

fmt:
	uv run ruff format project/

check: lint test

clean:
	rm -rf .venv uv.lock ~/.cache/klaw/

help:
	@echo "make install    - uv sync으로 의존성 설치"
	@echo "make test       - 단위 테스트 실행 (live 제외)"
	@echo "make test-live  - 라이브 통합 테스트 실행"
	@echo "make lint       - ruff 린트"
	@echo "make fmt        - ruff 포맷"
	@echo "make check      - lint + test"
	@echo "make clean      - 빌드 아티팩트 제거"
