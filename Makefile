.PHONY: install test test-v test-cov lint clean docker-up docker-down run

# ── Установка зависимостей ───────────────────────────────────────────────────
install:
	pip install -r requirements.txt

# ── Тесты (без Docker, без реальной БД) ─────────────────────────────────────
test:
	pytest tests/

test-v:
	pytest tests/ -v

test-cov:
	pytest tests/ -v --tb=short --cov=bot --cov-report=term-missing

# Запуск одной группы тестов
test-scraper:
	pytest tests/test_scraper.py -v

test-gpt:
	pytest tests/test_gpt_analyzer.py -v

test-repo:
	pytest tests/test_repository.py -v

test-handlers:
	pytest tests/test_handlers.py -v

# ── Линтинг ──────────────────────────────────────────────────────────────────
lint:
	ruff check bot/ tests/

# ── Запуск бота локально (нужен .env с реальными токенами) ───────────────────
run:
	python -m bot.main

# ── Docker (только для запуска бота с реальной БД, не для тестов) ────────────
docker-up:
	docker-compose up -d

docker-down:
	docker-compose down

# ── Очистка ──────────────────────────────────────────────────────────────────
clean:
	find . -type d -name __pycache__ -exec rm -rf {} + 2>/dev/null || true
	find . -name "*.pyc" -delete
	rm -rf .pytest_cache .coverage htmlcov/
