# SafeHead Pipeline - Quick Start Guide

## 🚀 Quick Start (5 Minutes)

### Prerequisites
- Python 3.8+
- PostgreSQL database
- Cloudinary account
- Gemini API key

### Step 1: Install Dependencies

```bash
cd backend
pip install flask flask-cors flask-sqlalchemy python-dotenv opencv-python pillow ultralytics google-generativeai cloudinary requests psycopg2-binary
```

### Step 2: Configure Environment

Create a `.env` file in the `backend/` directory:

```env
# Database
DATABASE_URL=postgresql://username:password@localhost/safehead_violations

# Cloudinary
CLOUDINARY_CLOUD_NAME=your_cloud_name
CLOUDINARY_API_KEY=your_api_key
CLOUDINARY_API_SECRET=your_api_secret

# Gemini OCR
GEMINI_API_KEY=your_gemini_api_key

# SMS (Optional)
SMS_ENABLED=False
SMS_API_KEY=
SMS_API_URL=

# API Configuration
VIOLATIONS_API_URL=http://localhost:5001
VIOLATIONS_API_PORT=5001
```

### Step 3: Initialize Database

The database will be automatically created when you start violations_api.py, but you can also initialize it manually:

```bash
cd backend
python init_challan_system.py
```

### Step 4: Prepare Models

Ensure these model files exist in the `backend/` directory:
- `best.pt` - Vehicle detection model
- `best-helmet-2.pt` - Helmet detection model

### Step 5: Start the Pipeline

#### Option A: All Services Together (Recommended)

```bash
cd backend
python start_pipeline.py
```

You should see output like:

```
╔══════════════════════════════════════════════════════════╗
║             SafeHead Backend Pipeline v1.0              ║
╚══════════════════════════════════════════════════════════╝

[SYSTEM] 🚀 Starting SafeHead Backend Pipeline...
[Vehicle Detection] 🚀 Starting Video processing and vehicle cropping...
[Vehicle Detection] ✅ Started (PID: 1234)
[Vehicle Detection] 📡 Listening on port 5000
[Helmet Detection API] 🚀 Starting Helmet detection and database API...
[Helmet Detection API] ✅ Started (PID: 1235)
[Helmet Detection API] 📡 Listening on port 5001
[OCR Processing] 🚀 Starting OCR and violation logging with SMS...
[OCR Processing] ✅ Started (PID: 1236)
[SYSTEM] ✅ 3 services started successfully
```

#### Option B: Individual Services

```bash
# Terminal 1
cd backend
python app.py

# Terminal 2
cd backend
python violations_api.py

# Terminal 3
cd backend
python image_processing.py
```

## 🎯 Testing the Pipeline

### 1. Start Video Stream

```bash
curl -X POST http://localhost:5000/start_stream \
  -H "Content-Type: application/json" \
  -d '{"source_type": "camera", "source": 0}'
```

Or for a video file:

```bash
curl -X POST http://localhost:5000/start_stream \
  -H "Content-Type: application/json" \
  -d '{"source_type": "video", "source": "path/to/video.mp4"}'
```

### 2. Check Status

```bash
# Vehicle Detection Service
curl http://localhost:5000/status

# Helmet Detection Pipeline
curl http://localhost:5001/api/helmet_pipeline/status

# Database Stats
curl http://localhost:5001/api/violations/stats
```

### 3. View the Video Feed

Open in your browser:
- Video Feed: http://localhost:5000/video_feed
- Status Dashboard: http://localhost:5000/status

### 4. Monitor Directories

```bash
# Watch cropped images being created
watch -n 1 "ls -lh backend/cropped_images/"

# Watch violations being detected
watch -n 1 "ls -lh backend/violations/"

# Watch processed violations
watch -n 1 "ls -lh backend/processed_violations/"
```

### 5. Add a Test Vehicle Owner

```bash
curl -X POST http://localhost:5001/api/owners \
  -H "Content-Type: application/json" \
  -d '{
    "number_plate": "MH12AB1234",
    "owner_name": "John Doe",
    "phone_number": "+919876543210",
    "email": "john@example.com",
    "address": "123 Main St, Mumbai",
    "vehicle_type": "motorcycle"
  }'
```

### 6. Check for Violations

```bash
# List all violations
curl http://localhost:5001/api/violations

# List violation images
curl http://localhost:5001/api/violations/images

# Get specific violation
curl http://localhost:5001/api/violations/MH12AB1234
```

### 7. Check Challans

```bash
# List all challans
curl http://localhost:5001/api/challans

# Get challan statistics
curl http://localhost:5001/api/challans/stats
```

## 📊 Expected Flow

1. **app.py** detects a vehicle and saves crop to `cropped_images/`
   ```
   cropped_images/vehicle_1234567890_ID1_400x600_conf0.95.jpg
   ```

2. **violations_api.py** detects helmet violation and saves to `violations/`
   ```
   violations/violation_vehicle_1234567890_ID1_400x600_conf0.95_nohelmets2.jpg
   ```

3. **image_processing.py** reads the plate and saves to database
   ```
   Database: MH12AB1234, No Helmet (2), ₹1500
   Cloudinary: https://res.cloudinary.com/.../violation_123.jpg
   SMS: Sent to +919876543210
   ```

4. Check the processed violation
   ```
   processed_violations/violation_vehicle_1234567890_ID1_400x600_conf0.95_nohelmets2.jpg
   ocr_results/violation_vehicle_1234567890_ID1_400x600_conf0.95_nohelmets2_ocr_result.json
   ```

## 🛑 Stopping the Pipeline

### If using start_pipeline.py:

Press `CTRL+C`. The orchestrator will gracefully stop all services.

### If running individual services:

Press `CTRL+C` in each terminal.

## 🔍 Troubleshooting

### Port Already in Use

```bash
# Find and kill process on port 5000
lsof -ti:5000 | xargs kill -9

# Find and kill process on port 5001
lsof -ti:5001 | xargs kill -9
```

### Database Connection Error

1. Ensure PostgreSQL is running:
   ```bash
   sudo service postgresql status
   ```

2. Create database if it doesn't exist:
   ```bash
   psql -U postgres
   CREATE DATABASE safehead_violations;
   \q
   ```

3. Update DATABASE_URL in .env with correct credentials

### Models Not Found

Ensure model files are in the correct location:
```bash
ls -lh backend/best.pt
ls -lh backend/best-helmet-2.pt
```

If missing, download or train the models.

### OCR Not Working

1. Verify Gemini API key:
   ```bash
   echo $GEMINI_API_KEY
   ```

2. Test API key:
   ```bash
   curl -X POST "https://generativelanguage.googleapis.com/v1beta/models/gemini-2.0-flash:generateContent?key=YOUR_API_KEY" \
     -H "Content-Type: application/json" \
     -d '{"contents":[{"parts":[{"text":"Hello"}]}]}'
   ```

### No Cropped Images Generated

1. Check if video stream is running:
   ```bash
   curl http://localhost:5000/status
   ```

2. Verify detection is enabled:
   ```json
   {
     "detection_enabled": true,
     "is_streaming": true
   }
   ```

3. Check minimum crop size settings (290x450 by default)

### No Violations Detected

1. Verify helmet model is loaded:
   ```bash
   curl http://localhost:5001/api/helmet_pipeline/status
   ```

2. Check if there are cropped images:
   ```bash
   ls backend/cropped_images/ | wc -l
   ```

3. Review violations_api logs for helmet detection results

## 📚 Next Steps

1. **Configure SMS**: Update .env with SMS provider credentials
2. **Add Vehicle Owners**: Use the API to add owner data
3. **Customize Settings**: Adjust confidence thresholds and detection parameters
4. **Monitor Performance**: Set up logging and monitoring
5. **Production Deployment**: Use Docker Compose or Kubernetes

## 🎨 Dashboard Integration

The pipeline is designed to work with a React/Next.js frontend. Use these API endpoints:

- **Recent Violations**: `GET /api/violations/images`
- **Cropped Images**: `GET /api/cropped_images`
- **Statistics**: `GET /api/violations/stats`
- **Challans**: `GET /api/challans`

## 💡 Tips

- **Performance**: The pipeline processes images every 1-2 seconds. Adjust poll intervals in service files if needed.
- **Storage**: Regularly clean up processed_violations/ directory to save space.
- **Scaling**: Run multiple instances of image_processing.py for parallel OCR processing.
- **Monitoring**: Check service logs regularly for errors and performance issues.

## 📞 Support

For issues or questions:
1. Check PIPELINE_ARCHITECTURE.md for detailed documentation
2. Review service logs for error messages
3. Verify environment variables and dependencies

---

**Happy Helmet Detection! 🎉**

