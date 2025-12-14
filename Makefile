# YouTube Bot - Comprehensive Makefile
# =================================

# Default variables
PYTHON := python3
PIP := pip3
VENV := venv
DOCKER_COMPOSE := docker-compose
PORT := 8000
ENV_FILE := .env

# Colors for better output
GREEN := \033[0;32m
YELLOW := \033[1;33m
RED := \033[0;31m
NC := \033[0m # No Color
BOLD := \033[1m

# Default target
.DEFAULT_GOAL := help

# =============================================================================
# HELP & INFORMATION
# =============================================================================

.PHONY: help
help: ## Show this help message
	@echo "${BOLD}YouTube Bot - Available Commands${NC}"
	@echo "=================================="
	@awk 'BEGIN {FS = ":.*?## "} /^[a-zA-Z_-]+:.*?## / {printf "  ${GREEN}%-20s${NC} %s\n", $$1, $$2}' $(MAKEFILE_LIST)

.PHONY: info
info: ## Show project information
	@echo "${BOLD}YouTube Bot Project Information${NC}"
	@echo "==============================="
	@echo "Project Directory: $(PWD)"
	@echo "Python Version: $$($(PYTHON) --version)"
	@echo "Pip Version: $$($(PIP) --version)"
	@echo "Docker Version: $$(docker --version 2>/dev/null || echo 'Docker not installed')"
	@echo "Docker Compose Version: $$($(DOCKER_COMPOSE) --version 2>/dev/null || echo 'Docker Compose not installed')"
	@echo ""
	@echo "${BOLD}Project Structure:${NC}"
	@tree -L 2 -I '__pycache__|*.pyc|venv|.git' || ls -la

# =============================================================================
# SETUP & INSTALLATION
# =============================================================================

.PHONY: install
install: ## Install dependencies and setup environment
	@echo "${GREEN}Setting up YouTube Bot environment...${NC}"
	$(PYTHON) -m venv $(VENV)
	./$(VENV)/bin/pip install --upgrade pip
	./$(VENV)/bin/pip install -r requirements.txt
	@echo "${GREEN}✓ Dependencies installed${NC}"

.PHONY: install-dev
install-dev: install ## Install development dependencies
	@echo "${GREEN}Installing development dependencies...${NC}"
	./$(VENV)/bin/pip install pytest pytest-asyncio black flake8 mypy
	@echo "${GREEN}✓ Development dependencies installed${NC}"

.PHONY: setup
setup: install init ## Complete project setup
	@echo "${GREEN}✓ Project setup completed!${NC}"

.PHONY: init
init: ## Initialize the system (create directories, DB, etc.)
	@echo "${GREEN}Initializing YouTube Bot system...${NC}"
	$(PYTHON) scripts/init_system.py
	@echo "${GREEN}✓ System initialized${NC}"

.PHONY: config
config: ## Create configuration files from templates
	@echo "${GREEN}Setting up configuration files...${NC}"
	@if [ ! -f "$(ENV_FILE)" ]; then \
		cp config.env.example $(ENV_FILE); \
		echo "${GREEN}✓ Created $(ENV_FILE) from template${NC}"; \
		echo "${YELLOW}⚠ Please edit $(ENV_FILE) with your actual configuration${NC}"; \
	else \
		echo "${YELLOW}⚠ $(ENV_FILE) already exists${NC}"; \
	fi

# =============================================================================
# DEVELOPMENT COMMANDS
# =============================================================================

.PHONY: run
run: ## Run the FastAPI server locally
	@echo "${GREEN}Starting YouTube Bot server...${NC}"
	$(PYTHON) -m src.main

.PHONY: run-dev
run-dev: ## Run the server in development mode with auto-reload
	@echo "${GREEN}Starting YouTube Bot in development mode...${NC}"
	./$(VENV)/bin/uvicorn src.main:app --host 0.0.0.0 --port $(PORT) --reload

.PHONY: run-worker
run-worker: ## Run Celery worker
	@echo "${GREEN}Starting Celery worker...${NC}"
	./$(VENV)/bin/celery -A src.core.celery_app worker --loglevel=info --concurrency=2

.PHONY: run-scheduler
run-scheduler: ## Run Celery beat scheduler
	@echo "${GREEN}Starting Celery beat scheduler...${NC}"
	./$(VENV)/bin/celery -A src.core.celery_app beat --loglevel=info

.PHONY: run-flower
run-flower: ## Run Flower (Celery monitoring)
	@echo "${GREEN}Starting Flower monitoring...${NC}"
	./$(VENV)/bin/celery -A src.core.celery_app flower --port=5555

# =============================================================================
# DOCKER COMMANDS
# =============================================================================

.PHONY: docker-build
docker-build: ## Build Docker images
	@echo "${GREEN}Building Docker images...${NC}"
	$(DOCKER_COMPOSE) build

.PHONY: docker-up
docker-up: ## Start all services with Docker Compose
	@echo "${GREEN}Starting all services with Docker...${NC}"
	$(DOCKER_COMPOSE) up -d
	@echo "${GREEN}✓ Services started. Access at: http://localhost:$(PORT)${NC}"

.PHONY: docker-down
docker-down: ## Stop all Docker services
	@echo "${GREEN}Stopping Docker services...${NC}"
	$(DOCKER_COMPOSE) down

.PHONY: docker-logs
docker-logs: ## View Docker logs
	$(DOCKER_COMPOSE) logs -f

.PHONY: docker-restart
docker-restart: docker-down docker-up ## Restart all Docker services

.PHONY: docker-shell
docker-shell: ## Open shell in app container
	$(DOCKER_COMPOSE) exec app /bin/bash

# =============================================================================
# DATABASE COMMANDS
# =============================================================================

.PHONY: db-init
db-init: ## Initialize database tables
	@echo "${GREEN}Initializing database...${NC}"
	$(PYTHON) -c "from src.core.database import create_tables; create_tables()"
	@echo "${GREEN}✓ Database initialized${NC}"

.PHONY: db-reset
db-reset: ## Reset database (WARNING: deletes all data)
	@echo "${RED}⚠ WARNING: This will delete all data!${NC}"
	@read -p "Are you sure? (y/N) " -n 1 -r; \
	if [[ $$REPLY =~ ^[Yy]$$ ]]; then \
		echo ""; \
		echo "${GREEN}Resetting database...${NC}"; \
		rm -f data/youtube_bot.db; \
		$(MAKE) db-init; \
		echo "${GREEN}✓ Database reset completed${NC}"; \
	else \
		echo ""; \
		echo "Database reset cancelled"; \
	fi

.PHONY: db-backup
db-backup: ## Backup database
	@echo "${GREEN}Creating database backup...${NC}"
	mkdir -p backups
	cp data/youtube_bot.db "backups/youtube_bot_backup_$$(date +%Y%m%d_%H%M%S).db"
	@echo "${GREEN}✓ Database backed up${NC}"

# =============================================================================
# TESTING & VALIDATION
# =============================================================================

.PHONY: test
test: ## Run all tests
	@echo "${GREEN}Running tests...${NC}"
	./$(VENV)/bin/pytest tests/ -v

.PHONY: test-fast
test-fast: ## Run tests without slow integration tests
	@echo "${GREEN}Running fast tests...${NC}"
	./$(VENV)/bin/pytest tests/ -v -m "not slow"

.PHONY: validate
validate: ## Validate installation and configuration
	@echo "${GREEN}Validating installation...${NC}"
	$(PYTHON) scripts/validate_installation.py

.PHONY: health
health: ## Check application health
	@echo "${GREEN}Checking application health...${NC}"
	@curl -s http://localhost:$(PORT)/health | python3 -m json.tool || echo "${RED}❌ Health check failed${NC}"

# =============================================================================
# CODE QUALITY
# =============================================================================

.PHONY: lint
lint: ## Run code linting
	@echo "${GREEN}Running linters...${NC}"
	./$(VENV)/bin/flake8 src/ --max-line-length=100
	./$(VENV)/bin/mypy src/ --ignore-missing-imports

.PHONY: format
format: ## Format code with black
	@echo "${GREEN}Formatting code...${NC}"
	./$(VENV)/bin/black src/ scripts/

.PHONY: check
check: lint test ## Run all code quality checks

# =============================================================================
# FILE OPERATIONS
# =============================================================================

.PHONY: view-files
view-files: ## View project file structure
	@echo "${BOLD}Project File Structure${NC}"
	@echo "====================="
	@tree -I '__pycache__|*.pyc|venv|.git|node_modules' || find . -type f -name "*.py" | head -20

.PHONY: view-logs
view-logs: ## View application logs
	@echo "${BOLD}Recent Application Logs${NC}"
	@echo "======================"
	@tail -n 50 logs/*.log 2>/dev/null || echo "No log files found"

.PHONY: view-config
view-config: ## View current configuration
	@echo "${BOLD}Current Configuration${NC}"
	@echo "===================="
	@if [ -f "$(ENV_FILE)" ]; then \
		cat $(ENV_FILE) | grep -v "SECRET\|PASSWORD\|KEY" | grep -v "^#" | grep -v "^$$"; \
	else \
		echo "No $(ENV_FILE) file found"; \
	fi

.PHONY: view-movies
view-movies: ## List available movies
	@echo "${BOLD}Available Movies${NC}"
	@echo "==============="
	@find data/movies/ -type f -name "*.mp4" -o -name "*.avi" -o -name "*.mkv" 2>/dev/null | head -20 || echo "No movie files found"

.PHONY: view-clips
view-clips: ## List generated clips
	@echo "${BOLD}Generated Clips${NC}"
	@echo "=============="
	@find data/clips/ -type f -name "*.mp4" 2>/dev/null | head -20 || echo "No clip files found"

# =============================================================================
# MONITORING & STATUS
# =============================================================================

.PHONY: status
status: ## Show system status
	@echo "${BOLD}YouTube Bot System Status${NC}"
	@echo "========================"
	@echo ""
	@echo "${BOLD}Services:${NC}"
	@echo "FastAPI Server: $$(curl -s http://localhost:$(PORT)/health >/dev/null 2>&1 && echo '${GREEN}✓ Running${NC}' || echo '${RED}✗ Stopped${NC}')"
	@echo "Redis: $$(redis-cli ping 2>/dev/null | grep -q PONG && echo '${GREEN}✓ Running${NC}' || echo '${RED}✗ Stopped${NC}')"
	@echo ""
	@echo "${BOLD}Docker Services:${NC}"
	@$(DOCKER_COMPOSE) ps 2>/dev/null || echo "Docker Compose not running"
	@echo ""
	@echo "${BOLD}Directories:${NC}"
	@echo "Movies: $$(ls data/movies/ 2>/dev/null | wc -l | tr -d ' ') files"
	@echo "Clips: $$(ls data/clips/ 2>/dev/null | wc -l | tr -d ' ') files"
	@echo "Uploads: $$(ls data/uploads/ 2>/dev/null | wc -l | tr -d ' ') files"

.PHONY: monitor
monitor: ## Monitor logs in real-time
	@echo "${GREEN}Monitoring logs (Press Ctrl+C to stop)...${NC}"
	tail -f logs/*.log 2>/dev/null || echo "No log files to monitor"

.PHONY: stats
stats: ## Show application statistics
	@echo "${GREEN}Fetching application statistics...${NC}"
	@curl -s http://localhost:$(PORT)/api/v1/stats | python3 -m json.tool || echo "${RED}❌ Could not fetch stats${NC}"

# =============================================================================
# UTILITY COMMANDS
# =============================================================================

.PHONY: shell
shell: ## Open Python shell with app context
	@echo "${GREEN}Opening Python shell...${NC}"
	$(PYTHON) -c "import sys; sys.path.append('.'); from src.core.database import SessionLocal, engine; print('YouTube Bot Shell - Database and services loaded')"

.PHONY: demo
demo: ## Run application demo
	@echo "${GREEN}Running application demo...${NC}"
	$(PYTHON) scripts/demo.py

.PHONY: ai-demo
ai-demo: ## Run AI integration demo
	@echo "${GREEN}Running AI integration demo...${NC}"
	$(PYTHON) scripts/ai_demo.py

.PHONY: content-demo
content-demo: ## Run content discovery demo
	@echo "${GREEN}Running content discovery demo...${NC}"
	$(PYTHON) scripts/content_discovery_demo.py

# =============================================================================
# CLEANUP COMMANDS
# =============================================================================

.PHONY: clean
clean: ## Clean temporary files and caches
	@echo "${GREEN}Cleaning temporary files...${NC}"
	find . -type f -name "*.pyc" -delete
	find . -type d -name "__pycache__" -exec rm -rf {} + 2>/dev/null || true
	rm -rf .pytest_cache/
	rm -rf data/temp/*
	@echo "${GREEN}✓ Cleanup completed${NC}"

.PHONY: clean-all
clean-all: clean docker-down ## Clean everything including Docker
	@echo "${GREEN}Performing deep cleanup...${NC}"
	$(DOCKER_COMPOSE) down -v --remove-orphans
	docker system prune -f
	rm -rf $(VENV)/
	@echo "${GREEN}✓ Deep cleanup completed${NC}"

.PHONY: reset
reset: clean-all setup ## Reset entire project
	@echo "${GREEN}Resetting entire project...${NC}"
	@echo "${GREEN}✓ Project reset completed${NC}"

# =============================================================================
# DEVELOPMENT WORKFLOWS
# =============================================================================

.PHONY: dev-start
dev-start: ## Start complete development environment
	@echo "${GREEN}Starting development environment...${NC}"
	$(MAKE) docker-up
	@echo "${GREEN}Waiting for services to start...${NC}"
	sleep 5
	$(MAKE) status
	@echo "${GREEN}✓ Development environment ready!${NC}"
	@echo "Access the application at: ${YELLOW}http://localhost:$(PORT)${NC}"
	@echo "API documentation at: ${YELLOW}http://localhost:$(PORT)/docs${NC}"

.PHONY: dev-stop
dev-stop: ## Stop development environment
	@echo "${GREEN}Stopping development environment...${NC}"
	$(MAKE) docker-down

.PHONY: quick-test
quick-test: ## Quick test for development
	@echo "${GREEN}Running quick tests...${NC}"
	$(MAKE) validate
	$(MAKE) health
	@echo "${GREEN}✓ Quick tests completed${NC}"

# =============================================================================
# PRODUCTION COMMANDS
# =============================================================================

.PHONY: prod-deploy
prod-deploy: ## Deploy to production (with checks)
	@echo "${GREEN}Preparing for production deployment...${NC}"
	$(MAKE) check
	$(MAKE) docker-build
	@echo "${GREEN}✓ Production deployment ready${NC}"
	@echo "${YELLOW}⚠ Remember to update production environment variables${NC}"

.PHONY: backup
backup: db-backup ## Create complete backup
	@echo "${GREEN}Creating complete backup...${NC}"
	mkdir -p backups
	tar -czf "backups/complete_backup_$$(date +%Y%m%d_%H%M%S).tar.gz" \
		data/ config/ logs/ $(ENV_FILE) 2>/dev/null || true
	@echo "${GREEN}✓ Complete backup created${NC}"

# =============================================================================
# SPECIAL TARGETS
# =============================================================================

.PHONY: install-system-deps
install-system-deps: ## Install system dependencies (Ubuntu/Debian)
	@echo "${GREEN}Installing system dependencies...${NC}"
	sudo apt-get update
	sudo apt-get install -y python3 python3-pip python3-venv ffmpeg redis-server tree curl
	@echo "${GREEN}✓ System dependencies installed${NC}"

.PHONY: open
open: ## Open application in browser
	@echo "${GREEN}Opening application in browser...${NC}"
	@command -v open >/dev/null 2>&1 && open http://localhost:$(PORT) || \
	 command -v xdg-open >/dev/null 2>&1 && xdg-open http://localhost:$(PORT) || \
	 echo "Please open http://localhost:$(PORT) in your browser"

.PHONY: docs
docs: ## Open API documentation
	@echo "${GREEN}Opening API documentation...${NC}"
	@command -v open >/dev/null 2>&1 && open http://localhost:$(PORT)/docs || \
	 command -v xdg-open >/dev/null 2>&1 && xdg-open http://localhost:$(PORT)/docs || \
	 echo "Please open http://localhost:$(PORT)/docs in your browser"

# Make sure intermediate files are not deleted
.PRECIOUS: $(ENV_FILE)