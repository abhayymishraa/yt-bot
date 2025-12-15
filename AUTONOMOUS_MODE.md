₹₹# 🤖 Autonomous YouTube Shorts Bot

This is a **fully autonomous** YouTube Shorts creation system that requires **NO MANUAL INTERVENTION**. Just start it once and it will continuously find famous scenes, analyze them with AI, create clips, and upload them automatically.

## 🚀 Quick Start (One Command!)

```bash
# Install dependencies and start autonomous mode
make setup && make autonomous
```

That's it! The bot will now run forever and create viral clips automatically.

## 🎯 What Does It Do?

The autonomous system:

1. **🎬 Movie Discovery**: Automatically scans `data/movies/` for new movie files
2. **🤖 AI Scene Analysis**: Uses Claude AI to analyze every scene for viral potential
3. **📊 Smart Scoring**: Rates scenes on:
   - Famous Score (0-100): How memorable/iconic the scene is
   - Viral Potential (0-100): How likely it is to go viral
4. **🎭 Automatic Processing**: Only processes scenes with high scores
5. **📤 Auto Upload**: Uploads finished clips to YouTube with AI-generated titles
6. **🔄 Continuous Loop**: Runs 24/7 without stopping
7. **🚫 No Duplicates**: Tracks processed scenes to never repeat content

## 🛠️ Setup Instructions

### 1. Install Dependencies
```bash
make install       # Install Python dependencies
```

### 2. Add Your Movies
```bash
# Add movie files to the movies directory
cp /path/to/your/movies/*.mp4 data/movies/
```

### 3. Configure API Keys
```bash
make config       # Creates .env file
# Edit .env with your API keys:
# - CLAUDE_API_KEY (for AI analysis)
# - YOUTUBE_API_KEY (for uploads)
```

### 4. Start Autonomous Mode
```bash
# Option 1: Interactive startup
make autonomous

# Option 2: Full environment
make autonomous-start

# Option 3: Just the service
make run-autonomous
```

## 📋 Available Commands

### 🚀 Start/Stop Commands
```bash
make autonomous           # Interactive startup (recommended)
make autonomous-start     # Start complete environment
make autonomous-stop      # Stop everything
make run-autonomous       # Run service in foreground
make run-autonomous-bg    # Run service in background
```

### 📊 Monitoring Commands
```bash
make status              # System status overview
make view-scenes         # See AI-analyzed scenes
make view-jobs           # Check processing queue
make monitor-autonomous  # Watch real-time logs
make view-movies         # List available movies
make view-clips          # List generated clips
```

### 🛠️ Utility Commands
```bash
make health             # Check if API is working
make db-backup          # Backup your data
make clean              # Clean temporary files
```

## 🎬 How Scene Analysis Works

The AI analyzes each 5-minute segment of every movie and scores it based on:

### Famous Score Factors:
- **Dramatic Moments**: Plot twists, climactic scenes
- **Quotable Dialogue**: Memorable lines and speeches  
- **Iconic Actions**: Fight scenes, romantic moments
- **Historical Significance**: Classic movie moments
- **Character Development**: Key character moments

### Viral Potential Factors:
- **Meme Potential**: How shareable/memeable the content is
- **Emotional Impact**: Scenes that evoke strong emotions
- **Visual Appeal**: Stunning cinematography or action
- **Modern Relevance**: Content that resonates today
- **Shock Value**: Surprising or unexpected moments

### Scoring Thresholds:
- **Famous Score ≥ 70**: Required for processing
- **Viral Potential ≥ 60**: Required for processing  
- **Combined Score**: Higher scores get priority processing

## 🗄️ Database Tracking

The system prevents duplicates using the `processed_scenes` table:

```sql
-- Example database structure
CREATE TABLE processed_scenes (
    scene_hash VARCHAR(64),      -- Unique scene identifier
    famous_score FLOAT,          -- AI analysis score
    viral_potential FLOAT,       -- Viral potential score  
    scene_description TEXT,      -- AI-generated description
    was_processed BOOLEAN,       -- Was it actually processed?
    skip_reason VARCHAR(255)     -- Why was it skipped?
);
```

## 📈 Performance & Scaling

### Processing Speeds:
- **AI Analysis**: ~2-3 minutes per 5-minute segment
- **Video Processing**: ~1 minute per clip
- **Upload**: ~2 minutes per clip
- **Full Movie**: ~2-4 hours depending on length

### Automatic Throttling:
- **10-second delay** between AI analyses
- **60-second delay** between video processing
- **2-minute delay** between uploads
- **5-minute cycle** for discovering new movies

### Resource Management:
- **Max 5 clips** per movie per cycle
- **Max 3 clips** processed simultaneously
- **Max 2 uploads** running at once
- **Automatic cleanup** of temp files

## 🔧 Configuration Options

Edit these in your autonomous service if needed:

```python
# In src/services/autonomous_service.py
self.scan_interval = 300         # 5 minutes between scans
self.max_clips_per_movie = 5     # Max clips per movie
self.min_famous_score = 70       # Minimum famous score
self.min_viral_potential = 60    # Minimum viral score
self.processing_delay = 60       # Delay between processing
```

## 📁 Directory Structure

```
data/
├── movies/           # Add your .mp4/.avi/.mkv files here
├── clips/           # Generated clips appear here
├── temp/            # Temporary processing files
└── uploads/         # Completed uploads

logs/
└── autonomous.log   # Service logs
```

## 🚨 Important Notes

### ⚠️ Legal Compliance:
- **Only use public domain movies**
- **Respect copyright laws**
- **Check movie licensing before processing**

### 💡 Tips for Best Results:
- Use **high-quality movie files** (720p+)
- Add **diverse movie genres** for variety
- Monitor **logs regularly** for issues
- Keep **API quotas** in mind
- **Backup database** before major changes

### 🔧 Troubleshooting:
```bash
# If service stops working:
make status                    # Check what's running
make view-logs                 # Check for errors
make db-init                   # Reinitialize database
make clean && make setup       # Fresh restart
```

## 🎉 Example Workflow

Here's what happens when you start the autonomous mode:

```
1. 🔍 Scans data/movies/ for new files
   Found: classic_movie.mp4

2. 🎭 AI analyzes scenes:
   Scene 1 (0:00-5:00): Famous=45, Viral=30 → ❌ Skip
   Scene 2 (5:00-10:00): Famous=85, Viral=75 → ✅ Process
   Scene 3 (10:00-15:00): Famous=72, Viral=68 → ✅ Process

3. ⚙️ Creates clips:
   clip_123_timestamp.mp4 (dramatic confrontation scene)
   clip_124_timestamp.mp4 (romantic kiss scene)

4. 📤 Uploads to YouTube:
   "Epic Confrontation from Classic Movie" → youtube.com/watch?v=...
   "Romantic Movie Moment That Will Melt Your Heart" → youtube.com/watch?v=...

5. 🔄 Repeats for next movie...
```

## 🏆 Success Metrics

The system tracks:
- **Movies Processed**: Total movies analyzed
- **Scenes Analyzed**: Total scenes scored by AI
- **Clips Created**: High-scoring scenes turned into clips
- **Upload Success Rate**: Percentage of successful uploads
- **Average Scores**: Quality metrics for content

View these with:
```bash
make stats    # API endpoint for statistics
make view-scenes  # See analyzed scenes
make view-jobs    # Check processing status
```

---

## 🎬 Ready to Start?

```bash
# 1. Setup everything
make setup

# 2. Add movies to data/movies/

# 3. Configure .env with your API keys

# 4. Start the autonomous bot!
make autonomous
```

The bot will now run forever, creating viral clips automatically! 🚀🤖

---

**No more manual work needed - just let the AI do everything!** 🎯