.PHONY: setup dev backend frontend test clean

setup:
	pip install -r backend/requirements.txt && cd frontend && npm install

dev:
	@echo "Starting backend and frontend concurrently..."
	@trap 'kill 0' SIGINT; \
	uvicorn backend.main:app --reload --port 8000 & \
	cd frontend && npm run dev & \
	wait

backend:
	uvicorn backend.main:app --reload --port 8000

frontend:
	cd frontend && npm run dev

test:
	cd backend && pytest

clean:
	find . -type d -name __pycache__ -exec rm -rf {} + 2>/dev/null; \
	find . -type d -name .pytest_cache -exec rm -rf {} + 2>/dev/null; \
	find . -type d -name dist -exec rm -rf {} + 2>/dev/null; \
	echo "Cleaned __pycache__, .pytest_cache, dist"
