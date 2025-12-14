# Makefile Quick Reference Guide

This guide shows you how to use the comprehensive Makefile for the YouTube Bot project.

## 🚀 Quick Start

```bash
# First time setup
make setup              # Install everything and initialize

# Start development environment
make dev-start          # Start all services with Docker

# Check if everything is working
make status             # Show system status
make health             # Check application health
```

## 📋 Common Commands

### Development
```bash
make run                # Run server locally
make run-dev            # Run with auto-reload
make dev-start          # Start complete dev environment
make dev-stop           # Stop dev environment
```

### Docker Operations
```bash
make docker-up          # Start all services
make docker-down        # Stop all services
make docker-logs        # View logs
make docker-shell       # Open shell in container
```

### File & Data Operations
```bash
make view-files         # See project structure
make view-movies        # List available movies
make view-clips         # List generated clips
make view-logs          # Show recent logs
make view-config        # Show configuration
```

### Database
```bash
make db-init           # Initialize database
make db-reset          # Reset database (WARNING: deletes data)
make db-backup         # Backup database
```

### Testing & Quality
```bash
make test              # Run all tests
make validate          # Validate installation
make lint              # Check code quality
make format            # Format code
```

### Monitoring
```bash
make status            # System status overview
make monitor           # Real-time log monitoring
make stats             # Application statistics
```

### Utilities
```bash
make demo              # Run demo
make ai-demo           # AI integration demo
make clean             # Clean temporary files
make backup            # Create complete backup
```

## 🎯 Common Workflows

### First Time Setup
```bash
make setup             # Complete setup
make config            # Edit .env file with your settings
make docker-up         # Start services
make open              # Open in browser
```

### Daily Development
```bash
make dev-start         # Start everything
make run-dev           # Run with hot reload (in another terminal)
make status            # Check if everything is running
# ... do your development work ...
make dev-stop          # Stop when done
```

### Adding Movies & Content
```bash
# Add movie files to data/movies/
make view-movies       # Verify movies are detected
make demo              # Test content discovery
make stats             # Check processing stats
```

### Debugging Issues
```bash
make status            # Check what's running
make view-logs         # Check recent logs  
make monitor           # Watch logs in real-time
make health            # Test API health
make validate          # Validate configuration
```

### Cleaning Up
```bash
make clean             # Clean temp files
make clean-all         # Clean everything including Docker
make reset             # Reset entire project
```

## 🔧 Customization

### Environment Variables
Edit `.env` file after running `make config`:
- Database URL
- Redis URL  
- YouTube API keys
- Claude AI keys
- Storage paths

### Ports & Services
Default ports:
- FastAPI: 8000
- Redis: 6379
- Flower (Celery monitor): 5555

To change the port:
```bash
make run PORT=9000
```

### Docker vs Local
- `make docker-up` - Run everything in Docker
- `make run-dev` - Run FastAPI locally (still need Redis from Docker)
- `make run-worker` - Run Celery worker locally

## 🆘 Help & Information

```bash
make help              # Show all available commands
make info              # Show project information
```

## 🚨 Important Notes

1. **Database Reset**: `make db-reset` will delete ALL data
2. **Clean All**: `make clean-all` removes Docker volumes and virtual environment
3. **Backups**: Use `make backup` before major operations
4. **First Run**: Always run `make setup` first
5. **Dependencies**: Install system deps with `make install-system-deps` on Ubuntu/Debian

## 📖 Examples

### Complete Development Session
```bash
# Start fresh
make clean
make setup
make config
# Edit .env file with your API keys
make dev-start

# Open application
make open              # Opens http://localhost:8000
make docs             # Opens http://localhost:8000/docs

# Add some movies to data/movies/ directory
make view-movies      # Verify they're detected
make demo             # Test the system

# Monitor while working  
make monitor          # In another terminal

# When done
make backup           # Save your work
make dev-stop         # Stop services
```

### Production Deployment
```bash
make check            # Run all quality checks
make backup           # Backup current state  
make prod-deploy      # Prepare for production
# Deploy to your production environment
```

### Troubleshooting
```bash
make status           # What's running?
make health           # Is API responding?
make view-logs        # What do logs say?
make validate         # Is configuration valid?

# If all else fails
make reset            # Start completely fresh
```

---

## 🎉 Pro Tips

1. Use `make help` to discover new commands
2. Combine commands: `make clean setup dev-start`
3. Use `make status` regularly to check system health
4. Keep `make backup` handy before major changes
5. Use `make monitor` in a separate terminal while developing