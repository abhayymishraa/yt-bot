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
	@echo "${BOLD}🤖 YouTube Bot - CLIP-BASED Autonomous Creator${NC}"
	@echo "=============================================="
	@echo ""
	@echo "${BOLD}⚡ MOST EFFICIENT MODE (Clips Only - No Movie Downloads):${NC}"
	@echo "  ${GREEN}make run-clip-autonomous${NC}     Find viral clips directly and upload them!"
	@echo "  ${GREEN}make clip-autonomous    ${NC}     Interactive clip-based mode"
	@echo "  ${GREEN}make stop-clip-autonomous${NC}    Stop clip-based system"
	@echo ""
	@echo "${BOLD}🎬 ALTERNATIVE MODES:${NC}"
	@echo "  ${GREEN}make run-fully-autonomous${NC}    Auto-downloads full movies + processes"
	@echo "  ${GREEN}make autonomous         ${NC}     Basic autonomous (manual movie adding)"
	@echo "  ${GREEN}make run-auto-download  ${NC}     Auto-download movies only"
	@echo ""
	@echo "${BOLD}📊 MONITORING & STATS:${NC}"
	@echo "  ${GREEN}make status             ${NC}     Show system status"
	@echo "  ${GREEN}make view-clip-stats    ${NC}     See clip discovery statistics" 
	@echo "  ${GREEN}make view-clips         ${NC}     List downloaded clips"
	@echo "  ${GREEN}make monitor-clips      ${NC}     Watch clip processing logs"
	@echo ""
	@echo "${BOLD}🛠️  ALL AVAILABLE COMMANDS:${NC}"
	@echo "=================================="
	@awk 'BEGIN {FS = ":.*?## "} /^[a-zA-Z_-]+:.*?## / {printf "  ${GREEN}%-25s${NC} %s\n", $$1, $$2}' $(MAKEFILE_LIST)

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

.PHONY: run-autonomous
run-autonomous: ## Run autonomous service (finds scenes automatically)
	@echo "${GREEN}🤖 Starting Autonomous YouTube Shorts Service...${NC}"
	@echo "${YELLOW}This service will continuously find and process clips automatically!${NC}"
	@echo "${YELLOW}Press Ctrl+C to stop${NC}"
	$(PYTHON) scripts/start_autonomous.py --start

.PHONY: autonomous
autonomous: ## Start the BEST autonomous mode (clip-based - most efficient!)
	@echo "${GREEN}⚡ CHOOSING BEST AUTONOMOUS MODE${NC}"
	@echo "${GREEN}=================================${NC}"
	@echo ""
	@echo "${BOLD}We recommend CLIP-BASED mode (faster & more efficient):${NC}"
	@echo "⚡ Finds viral clips directly"
	@echo "🤖 AI analyzes viral potential"
	@echo "📤 Uploads optimized clips"
	@echo "🚀 No full movie downloads needed!"
	@echo ""
	@echo "${BOLD}Options:${NC}"
	@echo "1) ${GREEN}Clip-Based${NC} (Recommended - fastest)"
	@echo "2) ${YELLOW}Full Movies${NC} (Downloads entire movies first)"
	@echo ""
	@read -p "Choose mode: (1) Clip-Based [RECOMMENDED] or (2) Full Movies? " -n 1 -r; \
	if [[ $$REPLY =~ ^[2]$$ ]]; then \
		echo ""; \
		echo "${YELLOW}Starting full movie autonomous mode...${NC}"; \
		$(MAKE) run-fully-autonomous; \
	else \
		echo ""; \
		echo "${GREEN}🚀 Starting CLIP-BASED autonomous mode (recommended)...${NC}"; \
		$(MAKE) run-clip-autonomous; \
	fi

.PHONY: run-autonomous-bg
run-autonomous-bg: ## Run autonomous service in background
	@echo "${GREEN}🤖 Starting Autonomous Service in background...${NC}"
	nohup $(PYTHON) -c "import asyncio; from src.services.autonomous_service import run_autonomous_service; asyncio.run(run_autonomous_service())" > logs/autonomous.log 2>&1 &
	@echo "${GREEN}✅ Autonomous service started in background${NC}"
	@echo "Monitor with: ${YELLOW}make monitor-autonomous${NC}"

.PHONY: run-auto-download
run-auto-download: ## Run auto movie download service
	@echo "${GREEN}📡 Starting Auto Movie Download Service...${NC}"
	@echo "${YELLOW}This will automatically download public domain movies!${NC}"
	@echo "${YELLOW}Press Ctrl+C to stop${NC}"
	$(PYTHON) -c "import asyncio; from src.services.auto_download_service import run_auto_download_service; asyncio.run(run_auto_download_service())"

.PHONY: run-auto-download-bg
run-auto-download-bg: ## Run auto download service in background
	@echo "${GREEN}📡 Starting Auto Download Service in background...${NC}"
	nohup $(PYTHON) -c "import asyncio; from src.services.auto_download_service import run_auto_download_service; asyncio.run(run_auto_download_service())" > logs/auto_download.log 2>&1 &
	@echo "${GREEN}✅ Auto download service started in background${NC}"
	@echo "Monitor with: ${YELLOW}make monitor-downloads${NC}"

.PHONY: run-fully-autonomous
run-fully-autonomous: ## Run COMPLETE autonomous system (download + process + upload)
	@echo "${GREEN}🌟 Starting FULLY AUTONOMOUS YouTube Shorts Bot...${NC}"
	@echo "${BOLD}This system will:${NC}"
	@echo "📡 Auto-download movies from legitimate sources"
	@echo "🤖 Auto-analyze scenes with AI"
	@echo "⚙️ Auto-create clips from best scenes" 
	@echo "📤 Auto-upload to YouTube"
	@echo "🔄 Run 24/7 with ZERO manual work!"
	@echo ""
	@echo "${YELLOW}Press Ctrl+C to stop${NC}"
	$(PYTHON) -c "import asyncio; from src.services.fully_autonomous_service import run_fully_autonomous_service; asyncio.run(run_fully_autonomous_service())"

.PHONY: run-fully-autonomous-bg
run-fully-autonomous-bg: ## Run complete autonomous system in background
	@echo "${GREEN}🌟 Starting FULLY AUTONOMOUS System in background...${NC}"
	nohup $(PYTHON) -c "import asyncio; from src.services.fully_autonomous_service import run_fully_autonomous_service; asyncio.run(run_fully_autonomous_service())" > logs/fully_autonomous.log 2>&1 &
	@echo "${GREEN}✅ Fully autonomous system started in background${NC}"
	@echo "Monitor with: ${YELLOW}make monitor-full${NC}"

.PHONY: run-clip-discovery
run-clip-discovery: ## Run clip discovery service only
	@echo "${GREEN}🔍 Starting Clip Discovery Service...${NC}"
	@echo "${YELLOW}This will find viral clips from YouTube, Internet Archive, etc.${NC}"
	@echo "${YELLOW}Press Ctrl+C to stop${NC}"
	$(PYTHON) -c "import asyncio; from src.services.clip_discovery_service import run_clip_discovery_service; asyncio.run(run_clip_discovery_service())"

.PHONY: run-clip-autonomous
run-clip-autonomous: ## Run CLIP-BASED autonomous system (most efficient!)
	@echo "${GREEN}⚡ Starting CLIP-BASED Autonomous YouTube Bot...${NC}"
	@echo "${BOLD}This is the MOST EFFICIENT approach:${NC}"
	@echo "🔍 Auto-discovers viral clips directly"
	@echo "🤖 AI analyzes clips for viral potential"
	@echo "⚡ No full movie downloads needed!"
	@echo "📤 Auto-uploads best clips to YouTube"
	@echo "🚀 Faster and more targeted than movie processing"
	@echo ""
	@echo "${YELLOW}Press Ctrl+C to stop${NC}"
	$(PYTHON) -c "import asyncio; from src.services.clip_autonomous_service import run_clip_autonomous_service; asyncio.run(run_clip_autonomous_service())"

.PHONY: run-clip-autonomous-bg
run-clip-autonomous-bg: ## Run clip-based autonomous system in background
	@echo "${GREEN}⚡ Starting CLIP-BASED Autonomous System in background...${NC}"
	nohup $(PYTHON) -c "import asyncio; from src.services.clip_autonomous_service import run_clip_autonomous_service; asyncio.run(run_clip_autonomous_service())" > logs/clip_autonomous.log 2>&1 &
	@echo "${GREEN}✅ Clip-based autonomous system started in background${NC}"
	@echo "Monitor with: ${YELLOW}make monitor-clips${NC}"

.PHONY: clip-autonomous
clip-autonomous: ## Start clip-based autonomous mode (interactive)
	@echo "${GREEN}⚡ STARTING CLIP-BASED AUTONOMOUS YOUTUBE BOT${NC}"
	@echo "${GREEN}=============================================${NC}"
	@echo ""
	@echo "${BOLD}This approach:${NC}"
	@echo "⚡ Finds viral clips directly (no movie downloads)"
	@echo "🤖 AI analyzes for maximum viral potential"
	@echo "📤 Uploads optimized clips automatically"
	@echo "🚀 Much faster than processing full movies!"
	@echo ""
	@echo "${YELLOW}Most efficient autonomous mode!${NC}"
	@echo ""
	@read -p "Start clip-based autonomous mode? (y/N) " -n 1 -r; \
	if [[ $$REPLY =~ ^[Yy]$$ ]]; then \
		echo ""; \
		echo "${GREEN}🚀 Starting clip-based autonomous system...${NC}"; \
		$(MAKE) run-clip-autonomous; \
	else \
		echo ""; \
		echo "Use '${YELLOW}make run-clip-autonomous${NC}' to start later"; \
	fi

.PHONY: stop-autonomous
stop-autonomous: ## Stop background autonomous service
	@echo "${GREEN}Stopping autonomous service...${NC}"
	@pkill -f "autonomous_service" || echo "No autonomous service found"
	@echo "${GREEN}✅ Autonomous service stopped${NC}"

.PHONY: stop-auto-download
stop-auto-download: ## Stop background auto download service
	@echo "${GREEN}Stopping auto download service...${NC}"
	@pkill -f "auto_download_service" || echo "No auto download service found"
	@echo "${GREEN}✅ Auto download service stopped${NC}"

.PHONY: stop-fully-autonomous
stop-fully-autonomous: ## Stop complete autonomous system
	@echo "${GREEN}Stopping fully autonomous system...${NC}"
	@pkill -f "fully_autonomous_service" || echo "No fully autonomous service found"
	@pkill -f "autonomous_service" || echo "No autonomous service found"
	@pkill -f "auto_download_service" || echo "No auto download service found"
	@echo "${GREEN}✅ Fully autonomous system stopped${NC}"

.PHONY: stop-clip-autonomous
stop-clip-autonomous: ## Stop clip-based autonomous system
	@echo "${GREEN}Stopping clip-based autonomous system...${NC}"
	@pkill -f "clip_autonomous_service" || echo "No clip autonomous service found"
	@pkill -f "clip_discovery_service" || echo "No clip discovery service found"
	@echo "${GREEN}✅ Clip-based autonomous system stopped${NC}"

.PHONY: monitor-autonomous
monitor-autonomous: ## Monitor autonomous service logs
	@echo "${GREEN}Monitoring autonomous service logs (Press Ctrl+C to stop)...${NC}"
	tail -f logs/autonomous.log 2>/dev/null || echo "No autonomous log file found. Start service first."

.PHONY: monitor-downloads
monitor-downloads: ## Monitor auto download service logs
	@echo "${GREEN}Monitoring download service logs (Press Ctrl+C to stop)...${NC}"
	tail -f logs/auto_download.log 2>/dev/null || echo "No download log file found. Start service first."

.PHONY: monitor-full
monitor-full: ## Monitor fully autonomous system logs
	@echo "${GREEN}Monitoring fully autonomous system logs (Press Ctrl+C to stop)...${NC}"
	tail -f logs/fully_autonomous.log logs/autonomous.log logs/auto_download.log 2>/dev/null || echo "No log files found. Start services first."

.PHONY: monitor-clips
monitor-clips: ## Monitor clip-based autonomous system logs
	@echo "${GREEN}Monitoring clip-based system logs (Press Ctrl+C to stop)...${NC}"
	tail -f logs/clip_autonomous.log 2>/dev/null || echo "No clip log files found. Start clip service first."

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

.PHONY: view-scenes
view-scenes: ## View analyzed scenes from database
	@echo "${BOLD}Analyzed Scenes${NC}"
	@echo "=============="
	@$(PYTHON) -c "from src.core.database import SessionLocal, ProcessedScene, Movie; db = SessionLocal(); scenes = db.query(ProcessedScene).join(Movie).limit(10).all(); [print(f'🎬 {s.movie.title}: {s.famous_score}/100 famous, {s.viral_potential}/100 viral\\n   📝 {s.scene_description}\\n   ⏱️  {s.start_time/60:.1f}-{s.end_time/60:.1f} min\\n') for s in scenes] if scenes else print('No analyzed scenes found'); db.close()" 2>/dev/null || echo "Database not available"

.PHONY: view-jobs
view-jobs: ## View current processing jobs
	@echo "${BOLD}Processing Jobs${NC}"
	@echo "=============="
	@$(PYTHON) -c "from src.core.database import SessionLocal, Job, Clip, Movie; db = SessionLocal(); jobs = db.query(Job).join(Clip, Job.clip_id == Clip.id, isouter=True).join(Movie, Clip.movie_id == Movie.id, isouter=True).limit(10).all(); [print(f\"{'⏳' if j.status=='pending' else '⚙️' if j.status=='in_progress' else '✅' if j.status=='completed' else '❌'} {j.job_type}: {j.clip.movie.title if j.clip and j.clip.movie else 'Unknown'} ({j.status})\") for j in jobs] if jobs else print('No jobs found'); db.close()" 2>/dev/null || echo "Database not available"

.PHONY: view-downloads
view-downloads: ## View auto-download statistics
	@echo "${BOLD}Auto-Download Statistics${NC}"
	@echo "======================"
	@$(PYTHON) -c "import asyncio; from src.services.auto_download_service import auto_download_service; stats = asyncio.run(auto_download_service.get_download_stats()); print(f'Total Movies: {stats[\"total_movies\"]}\\nTotal Size: {stats[\"total_size_gb\"]}GB\\nDownloaded Today: {stats[\"downloaded_today\"]}\\nCurrently Downloading: {stats[\"currently_downloading\"]}\\nFailed Downloads: {stats[\"failed_downloads\"]}')" 2>/dev/null || echo "Download service not available"

.PHONY: view-clip-stats
view-clip-stats: ## View clip discovery statistics
	@echo "${BOLD}Clip Discovery Statistics${NC}"
	@echo "========================"
	@$(PYTHON) -c "import asyncio; from src.services.clip_discovery_service import clip_discovery_service; stats = asyncio.run(clip_discovery_service.get_discovery_stats()); print(f'Total Clips Downloaded: {stats[\"total_clips_downloaded\"]}\\nTotal Size: {stats[\"total_size_mb\"]}MB\\nClips Today: {stats[\"clips_today\"]}\\nCurrently Downloading: {stats[\"currently_downloading\"]}\\nFailed Downloads: {stats[\"failed_downloads\"]}')" 2>/dev/null || echo "Clip discovery service not available"

.PHONY: view-downloaded-movies
view-downloaded-movies: ## List automatically downloaded movies
	@echo "${BOLD}Auto-Downloaded Movies${NC}"
	@echo "===================="
	@find data/movies/ -type f \\( -name "*.mp4" -o -name "*.avi" -o -name "*.mkv" \\) -printf "%T@ %Tc %p\\n" 2>/dev/null | sort -n | tail -20 | cut -d' ' -f2- || echo "No downloaded movies found"

.PHONY: autonomous-status
autonomous-status: ## Show detailed autonomous system status  
	@echo "${BOLD}🌟 FULLY AUTONOMOUS SYSTEM STATUS${NC}"
	@echo "================================="
	@echo ""
	@echo "${BOLD}🔄 Service Status:${NC}"
	@echo "Auto Download: $$(pgrep -f 'auto_download_service' >/dev/null && echo '${GREEN}✓ Running${NC}' || echo '${RED}✗ Stopped${NC}')"
	@echo "Auto Processing: $$(pgrep -f 'autonomous_service' >/dev/null && echo '${GREEN}✓ Running${NC}' || echo '${RED}✗ Stopped${NC}')"
	@echo "Fully Autonomous: $$(pgrep -f 'fully_autonomous_service' >/dev/null && echo '${GREEN}✓ Running${NC}' || echo '${RED}✗ Stopped${NC}')"
	@echo ""
	@echo "${BOLD}📊 Download Stats:${NC}"
	@$(MAKE) view-downloads 2>/dev/null | grep -E "(Total|Downloaded)" || echo "Download service not running"
	@echo ""
	@echo "${BOLD}🎬 Processing Stats:${NC}"
	@echo "Movies: $$(ls data/movies/ 2>/dev/null | wc -l | tr -d ' ') files"
	@echo "Clips Created: $$(ls data/clips/*.mp4 2>/dev/null | wc -l | tr -d ' ') files"
	@echo "Recent Analysis: $$($(PYTHON) -c 'from src.core.database import SessionLocal, ProcessedScene; db=SessionLocal(); print(db.query(ProcessedScene).count()); db.close()' 2>/dev/null || echo 0) scenes"
	@echo ""
	@echo "${BOLD}🎯 Automation Level: 100% - Zero manual work required!${NC}"

# =============================================================================
# MONITORING & STATUS
# =============================================================================

.PHONY: status
status: ## Show system status
	@echo "${BOLD}YouTube Bot System Status${NC}"
	@echo "========================"
	@echo ""
	@echo "${BOLD}Core Services:${NC}"
	@echo "FastAPI Server: $$(curl -s http://localhost:$(PORT)/health >/dev/null 2>&1 && echo '${GREEN}✓ Running${NC}' || echo '${RED}✗ Stopped${NC}')"
	@echo "Redis: $$(redis-cli ping 2>/dev/null | grep -q PONG && echo '${GREEN}✓ Running${NC}' || echo '${RED}✗ Stopped${NC}')"
	@echo ""
	@echo "${BOLD}Clip-Based Services (Recommended):${NC}"
	@echo "Clip Discovery: $$(pgrep -f 'clip_discovery_service' >/dev/null && echo '${GREEN}✓ Running${NC}' || echo '${RED}✗ Stopped${NC}')"
	@echo "Clip Autonomous: $$(pgrep -f 'clip_autonomous_service' >/dev/null && echo '${GREEN}✓ Running${NC}' || echo '${RED}✗ Stopped${NC}')"
	@echo ""
	@echo "${BOLD}Movie-Based Services:${NC}"
	@echo "Auto Download: $$(pgrep -f 'auto_download_service' >/dev/null && echo '${GREEN}✓ Running${NC}' || echo '${RED}✗ Stopped${NC}')"
	@echo "Auto Processing: $$(pgrep -f 'autonomous_service' >/dev/null && echo '${GREEN}✓ Running${NC}' || echo '${RED}✗ Stopped${NC}')"
	@echo "Fully Autonomous: $$(pgrep -f 'fully_autonomous_service' >/dev/null && echo '${GREEN}✓ Running${NC}' || echo '${RED}✗ Stopped${NC}')"
	@echo ""
	@echo "${BOLD}Docker Services:${NC}"
	@$(DOCKER_COMPOSE) ps 2>/dev/null || echo "Docker Compose not running"
	@echo ""
	@echo "${BOLD}Content Statistics:${NC}"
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

.PHONY: autonomous-start
autonomous-start: ## Start complete autonomous environment
	@echo "${GREEN}🤖 Starting Autonomous YouTube Bot Environment...${NC}"
	@echo "=================================="
	@echo "This will start:"
	@echo "  1. Database and Redis services"
	@echo "  2. Background autonomous processing"
	@echo "  3. API server for monitoring"
	@echo ""
	$(MAKE) docker-up
	@echo "${GREEN}Waiting for services to start...${NC}"
	sleep 8
	$(MAKE) run-autonomous-bg
	@echo ""
	@echo "${GREEN}✅ Autonomous system is now running!${NC}"
	@echo ""
	@echo "${BOLD}What happens next:${NC}"
	@echo "🎬 The system will automatically scan for movies in data/movies/"
	@echo "🤖 AI will analyze scenes for viral potential"  
	@echo "⚙️  Clips will be created and uploaded automatically"
	@echo "📊 No manual intervention needed!"
	@echo ""
	@echo "${BOLD}Monitoring:${NC}"
	@echo "Status: ${YELLOW}make status${NC}"
	@echo "Logs: ${YELLOW}make monitor-autonomous${NC}"
	@echo "Scenes: ${YELLOW}make view-scenes${NC}"
	@echo "Jobs: ${YELLOW}make view-jobs${NC}"
	@echo ""
	@echo "${BOLD}To stop everything:${NC} ${YELLOW}make autonomous-stop${NC}"

.PHONY: autonomous-stop
autonomous-stop: ## Stop complete autonomous environment
	@echo "${GREEN}🛑 Stopping Autonomous Environment...${NC}"
	$(MAKE) stop-autonomous
	$(MAKE) docker-down
	@echo "${GREEN}✅ Autonomous system stopped${NC}"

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