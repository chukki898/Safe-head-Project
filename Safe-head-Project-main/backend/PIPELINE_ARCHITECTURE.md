# SafeHead Modular Backend Pipeline Architecture

## 📋 Overview

The SafeHead backend has been refactored into a **modular, parallelized pipeline** architecture where each component runs as a standalone service but can be orchestrated together for seamless operation.

## 🏗️ Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                    start_pipeline.py                            │
│                  (Master Orchestrator)                          │
└────────┬──────────────────┬──────────────────┬─────────────────┘
         │                  │                  │
         ▼                  ▼                  ▼
┌────────────────┐  ┌──────────────────┐  ┌──────────────────┐
│   app.py       │  │ violations_api.py│  │image_processing.py│
│   Port: 5000   │  │   Port: 5001     │  │  (Background)    │
└────────────────┘  └──────────────────┘  └──────────────────┘
         │                  │                  │
         ▼                  ▼                  ▼
┌────────────────┐  ┌──────────────────┐  ┌──────────────────┐
│  cropped_      │─▶│   violations/    │─▶│  Database +     │
│  images/       │  │                  │  │  SMS Alerts     │
└────────────────┘  └──────────────────┘  └──────────────────┘
```

## 🔧 Services

### 1. **app.py** - Vehicle Detection & Cropping
**Port:** 5000  
**Responsibilities:**
- Process video feed (uploaded file or live stream)
- Detect vehicles using YOLO object detection model
- Crop detected vehicles with 50px padding
- Save cropped images to `backend/cropped_images/`
- **Removed:** Helmet detection (now handled by violations_api.py)

**Key Changes:**
- ✅ Removed helmet model initialization
- ✅ Removed helmet detection pipeline
- ✅ Removed violation directory management
- ✅ Simplified to focus only on vehicle detection
- ✅ Fixed confidence threshold to 31%

**API Endpoints:**
- `GET /video_feed` - Main video stream
- `POST /start_stream` - Start video streaming
- `POST /stop_stream` - Stop streaming
- `GET /cropped_images/<filename>` - Serve cropped images
- `GET /status` - Service status

### 2. **violations_api.py** - Helmet Detection & Database API
**Port:** 5001  
**Responsibilities:**
- Serve cropped images from `backend/cropped_images/` to dashboard
- Monitor `backend/cropped_images/` directory sequentially
- Run helmet detection model on each cropped image
- Annotate images with bounding boxes and labels
- Save violations to `backend/violations/` with no_helmet count
- Manage database API for violations, owners, and challans
- Auto-generate challans when violations are created

**Key Additions:**
- ✅ Added HelmetDetectionPipeline class
- ✅ Loads helmet model (best-helmet-2.pt)
- ✅ Background thread monitors cropped_images/
- ✅ Processes images every 2 seconds
- ✅ Keeps no helmet count in annotated images

**API Endpoints:**
- `GET /api/cropped_images` - List all cropped images
- `GET /api/cropped_images/<filename>` - Serve cropped image
- `GET /api/violations/images` - List all violation images
- `GET /api/violations/images/<filename>` - Serve violation image
- `GET /api/helmet_pipeline/status` - Pipeline status
- `POST /api/violations` - Create violation record
- `GET /api/violations` - Get all violations
- `POST /api/owners` - Add vehicle owner
- `GET /api/challans` - Get challans
- `GET /api/challans/stats` - Challan statistics

### 3. **image_processing.py** - OCR & Violation Logging
**Background Service (No Port)**  
**Responsibilities:**
- Monitor `backend/violations/` directory continuously
- Extract images sequentially and run OCR (Gemini API)
- Validate Indian number plate format (e.g., MH12AB1234)
- Upload validated violations to Cloudinary
- Save violation details to database via violations_api
- Match plate with vehicle owner database
- Send SMS notifications with violation details
- Move processed images to `backend/processed_violations/`

**Key Features:**
- ✅ Extracts no_helmet_count from filename
- ✅ Validates plate format before saving
- ✅ Prevents duplicate plate processing
- ✅ Auto-generates challans via API
- ✅ Sends SMS with plate, fine amount, and image link

**SMS Message Format:**
```
SafeHead Traffic Violation Alert

Plate: MH12AB1234
Violation: No Helmet (2 person(s))
Fine: ₹1500
Image: [cloudinary_url]

Please pay your challan to avoid penalties.
```

## 🚀 Running the Pipeline

### Method 1: All Services Together (Recommended)

```bash
cd backend
python start_pipeline.py
```

This will:
- Start all three services in parallel
- Display live logs from each service with colored tags
- Auto-restart any crashed service (max 5 times)
- Handle graceful shutdown on CTRL+C

### Method 2: Individual Services

```bash
# Terminal 1 - Vehicle Detection
cd backend
python app.py

# Terminal 2 - Helmet Detection & API
cd backend
python violations_api.py

# Terminal 3 - OCR Processing
cd backend
python image_processing.py
```

## 📁 Directory Structure

```
backend/
├── app.py                      # Vehicle detection service
├── violations_api.py           # Helmet detection & API service
├── image_processing.py         # OCR & violation logging service
├── start_pipeline.py           # Master orchestrator
├── models.py                   # Database models
├── best.pt                     # Vehicle detection model
├── best-helmet-2.pt            # Helmet detection model
├── cropped_images/             # Vehicle crops (input for violations_api)
├── violations/                 # Helmet violations (input for image_processing)
├── processed_violations/       # Processed violations (archived)
└── ocr_results/                # OCR results JSON files
```

## 🔄 Data Flow

```
1. Video Feed
   ↓
2. app.py detects vehicles → saves to cropped_images/
   ↓
3. violations_api.py detects helmets → saves violations to violations/
   ↓
4. image_processing.py reads plates → saves to database
   ↓
5. Database generates challan → sends SMS to owner
```

## ⚙️ Configuration

### Environment Variables (.env)

```env
# Database
DATABASE_URL=postgresql://username:password@localhost/safehead_violations

# Cloudinary (Image Storage)
CLOUDINARY_CLOUD_NAME=your_cloud_name
CLOUDINARY_API_KEY=your_api_key
CLOUDINARY_API_SECRET=your_api_secret

# Gemini OCR
GEMINI_API_KEY=your_gemini_api_key

# SMS Notifications
SMS_ENABLED=True
SMS_API_KEY=your_sms_api_key
SMS_API_URL=https://your-sms-provider.com/api/send

# API Ports
VIOLATIONS_API_PORT=5001
```

## 🛠️ Key Features

### 1. Modular Design
- Each service is independent and can run standalone
- Services communicate via filesystem and HTTP APIs
- Easy to maintain, test, and scale

### 2. Parallel Processing
- All services run simultaneously
- Non-blocking pipeline for real-time processing
- Efficient resource utilization

### 3. Fault Tolerance
- Auto-restart on crash (max 5 attempts per service)
- Graceful error handling
- Processed files are archived to prevent reprocessing

### 4. Live Monitoring
- Color-coded logs for each service
- Real-time status updates
- Timestamp on every log entry

### 5. Progressive Fines
- 1st violation: ₹500
- 2nd violation: ₹1500 (₹500 + ₹1000)
- 3rd violation: ₹3000 (₹500 + ₹1000 + ₹1500)

## 📊 Monitoring & Status

### Check Individual Service Status

```bash
# Vehicle Detection Service
curl http://localhost:5000/status

# Helmet Detection Pipeline
curl http://localhost:5001/api/helmet_pipeline/status

# Violations Database Stats
curl http://localhost:5001/api/violations/stats

# Challan Stats
curl http://localhost:5001/api/challans/stats
```

## 🔍 Debugging

### View Logs by Service

```bash
# If using start_pipeline.py, logs are displayed with service tags:
# [Vehicle Detection] - Green
# [Helmet Detection API] - Cyan
# [OCR Processing] - Yellow
# [SYSTEM] - Bold
```

### Check Directories

```bash
# Count cropped images
ls backend/cropped_images/ | wc -l

# Count violations
ls backend/violations/ | wc -l

# Count processed violations
ls backend/processed_violations/ | wc -l
```

## 🧪 Testing the Pipeline

### 1. Upload a video or start camera stream
```bash
curl -X POST http://localhost:5000/start_stream \
  -H "Content-Type: application/json" \
  -d '{"source_type": "camera", "source": 0}'
```

### 2. Monitor cropped images
```bash
curl http://localhost:5001/api/cropped_images
```

### 3. Check violations detected
```bash
curl http://localhost:5001/api/violations/images
```

### 4. Verify database entries
```bash
curl http://localhost:5001/api/violations
```

## 🚨 Troubleshooting

### Service Won't Start
1. Check if port is already in use: `netstat -an | grep 5000`
2. Verify Python dependencies: `pip install -r requirements.txt`
3. Check model files exist: `ls backend/*.pt`

### No Violations Detected
1. Check helmet model path in violations_api.py
2. Verify confidence threshold (31%)
3. Check cropped_images directory has files

### OCR Not Working
1. Verify GEMINI_API_KEY in .env
2. Check if Gemini API quota is exceeded
3. Review logs for OCR errors

### SMS Not Sending
1. Verify SMS_ENABLED=True in .env
2. Check SMS_API_KEY and SMS_API_URL
3. Ensure vehicle owner has valid phone number

## 📝 API Changes Summary

### Removed from app.py:
- ❌ `POST /set_confidence` - Confidence now fixed at 31%
- ❌ `POST /set_detection_mode` - Mode management removed
- ❌ `POST /set_vehicle_classes` - Vehicle classes fixed
- ❌ `POST /toggle_helmet_detection` - Helmet detection moved to violations_api
- ❌ `POST /set_roi` - ROI management removed
- ❌ `GET /helmet_feed` - Helmet feed removed
- ❌ `GET /violation/*` - Violation endpoints moved to violations_api
- ❌ `GET /helmet_results` - Helmet results moved to violations_api

### Added to violations_api.py:
- ✅ `GET /api/cropped_images` - List cropped images
- ✅ `GET /api/cropped_images/<filename>` - Serve cropped image
- ✅ `GET /api/violations/images` - List violation images
- ✅ `GET /api/violations/images/<filename>` - Serve violation image
- ✅ `GET /api/helmet_pipeline/status` - Pipeline status

## 📄 License

SafeHead Backend Pipeline v1.0  
© 2025 Adhnan Group

---

**Note:** This architecture is designed for production deployment. All services are containerizable and can be orchestrated using Docker Compose or Kubernetes for scalability.

