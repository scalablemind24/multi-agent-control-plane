.PHONY: run test install

install:
	pip install -r requirements.txt

run:
	uvicorn src.api.main:app --reload --port 8000

test:
	pytest tests/ -v
