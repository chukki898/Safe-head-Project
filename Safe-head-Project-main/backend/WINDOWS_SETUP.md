# SafeHead Pipeline - Windows Setup Guide

## Fixed: Windows Console Encoding Issues ✓

All Unicode emoji characters have been replaced with ASCII-safe alternatives for full Windows compatibility.

## Windows-Specific Setup Instructions

### Prerequisites
- Windows 10/11
- Python 3.8 or higher
- PostgreSQL database
- Cloudinary account
- Gemini API key

### Step 1: Install Python Dependencies

Open PowerShell or Command Prompt as Administrator:

```powershell
cd "D:\Main Project 6th Sem\AdhnanGroup\Adhnan Project\Safehead\backend"
pip install flask flask-cors flask-sqlalchemy python-dotenv opencv-python pillow ultralytics google-generativeai cloudinary requests psycopg2-binary
```

### Step 2: Configure Environment

Create a `.env` file in the `backend\` directory:

```env
DATABASE_URL=postgresql://username:password@localhost/safehead_violations
CLOUDINARY_CLOUD_NAME=your_cloud_name
CLOUDINARY_API_KEY=your_api_key
CLOUDINARY_API_SECRET=your_api_secret
GEMINI_API_KEY=your_gemini_api_key
SMS_ENABLED=False
SMS_API_KEY=
SMS_API_URL=
VIOLATIONS_API_URL=http://localhost:5001
VIOLATIONS_API_PORT=5001
```

### Step 3: Initialize Database

```powershell
cd "D:\Main Project 6th Sem\AdhnanGroup\Adhnan Project\Safehead\backend"
python init_challan_system.py
```

### Step 4: Verify Model Files

Ensure these files exist:
- `backend\best.pt` - Vehicle detection model
- `backend\best-helmet-2.pt` - Helmet detection model

### Step 5: Start the Pipeline

#### Option A: All Services Together (Recommended)

```powershell
cd "D:\Main Project 6th Sem\AdhnanGroup\Adhnan Project\Safehead\backend"
python start_pipeline.py
```

#### Option B: Individual Services (3 Separate PowerShell Windows)

**Window 1:**
```powershell
cd "D:\Main Project 6th Sem\AdhnanGroup\Adhnan Project\Safehead\backend"
python app.py
```

**Window 2:**
```powershell
cd "D:\Main Project 6th Sem\AdhnanGroup\Adhnan Project\Safehead\backend"
python violations_api.py
```

**Window 3:**
```powershell
cd "D:\Main Project 6th Sem\AdhnanGroup\Adhnan Project\Safehead\backend"
python image_processing.py
```

## Testing the Pipeline

### Start Video Stream

```powershell
curl -X POST http://localhost:5000/start_stream -H "Content-Type: application/json" -d "{\"source_type\": \"camera\", \"source\": 0}"
```

Or use PowerShell's Invoke-WebRequest:

```powershell
$body = @{
    source_type = "camera"
    source = 0
} | ConvertTo-Json

Invoke-WebRequest -Uri "http://localhost:5000/start_stream" -Method POST -Body $body -ContentType "application/json"
```

### Check Status

```powershell
curl http://localhost:5000/status
curl http://localhost:5001/api/helmet_pipeline/status
curl http://localhost:5001/api/violations/stats
```

### View in Browser

- Video Feed: http://localhost:5000/video_feed
- Status: http://localhost:5000/status
- API Health: http://localhost:5001/api/health

## Windows-Specific Notes

### Console Output

All emoji characters have been replaced with ASCII tags:
- `[OK]` - Success
- `[ERROR]` - Error
- `[WARNING]` - Warning
- `[API]` - API calls
- `[OCR]` - OCR processing
- `[START]` - Service starting
- `[STOP]` - Service stopping

### File Paths

Windows uses backslashes for paths:
- `backend\cropped_images\`
- `backend\violations\`
- `backend\processed_violations\`

### Port Conflicts

If ports are in use, check and kill processes:

```powershell
# Find processes using port 5000
Get-NetTCPConnection -LocalPort 5000 | Select-Object -Property OwningProcess

# Kill the process (replace PID)
Stop-Process -Id PID -Force

# Or for port 5001
Get-NetTCPConnection -LocalPort 5001 | Select-Object -Property OwningProcess
Stop-Process -Id PID -Force
```

### PostgreSQL Setup

1. Download PostgreSQL: https://www.postgresql.org/download/windows/
2. Install and remember your password
3. Create database:

```powershell
psql -U postgres
CREATE DATABASE safehead_violations;
\q
```

4. Update DATABASE_URL in .env with your password

### Firewall Configuration

You may need to allow Python through Windows Firewall:
1. Open Windows Defender Firewall
2. Click "Allow an app or feature"
3. Find Python and check both Private and Public boxes

## Troubleshooting

### Unicode/Encoding Errors

✓ **FIXED** - All Unicode characters have been replaced with ASCII

### Module Not Found Errors

```powershell
pip install --upgrade flask flask-cors flask-sqlalchemy
pip install --upgrade ultralytics opencv-python pillow
pip install --upgrade google-generativeai cloudinary
```

### Database Connection Errors

1. Verify PostgreSQL is running:
   - Open Services (`services.msc`)
   - Find "postgresql" service
   - Ensure it's running

2. Test connection:
   ```powershell
   psql -U postgres -d safehead_violations
   ```

3. Check DATABASE_URL format:
   ```
   postgresql://postgres:your_password@localhost:5432/safehead_violations
   ```

### Camera Access Errors

1. Check camera permissions:
   - Settings → Privacy → Camera
   - Allow apps to access camera

2. Try different camera indices:
   ```json
   {"source_type": "camera", "source": 0}  // First camera
   {"source_type": "camera", "source": 1}  // Second camera
   ```

### Path Issues

Use raw strings or forward slashes:

```python
# Good
path = r"D:\Main Project 6th Sem\..."
path = "D:/Main Project 6th Sem/..."

# Bad
path = "D:\Main Project 6th Sem\..."  # \M will cause issues
```

## Performance Optimization

### GPU Acceleration

If you have an NVIDIA GPU:

1. Install CUDA Toolkit: https://developer.nvidia.com/cuda-downloads
2. Install cuDNN
3. Reinstall PyTorch with CUDA:
   ```powershell
   pip uninstall torch torchvision
   pip install torch torchvision --index-url https://download.pytorch.org/whl/cu118
   ```

### Memory Management

For low-memory systems:
- Close unnecessary applications
- Reduce video resolution in app.py
- Adjust poll intervals in services

## Running as Windows Service

To run the pipeline as a Windows Service, use NSSM (Non-Sucking Service Manager):

1. Download NSSM: http://nssm.cc/download
2. Install service:
   ```powershell
   nssm install SafeHeadPipeline "C:\Python311\python.exe" "D:\...\backend\start_pipeline.py"
   nssm start SafeHeadPipeline
   ```

## Logs and Monitoring

View logs in real-time:
```powershell
Get-Content -Path "logfile.log" -Wait -Tail 50
```

## Quick Reference

### Start Services
```powershell
cd "D:\Main Project 6th Sem\AdhnanGroup\Adhnan Project\Safehead\backend"
python start_pipeline.py
```

### Stop Services
Press `CTRL+C` in the PowerShell window

### Check Directories
```powershell
# Count cropped images
(Get-ChildItem -Path backend\cropped_images\*.jpg).Count

# Count violations
(Get-ChildItem -Path backend\violations\*.jpg).Count

# Count processed
(Get-ChildItem -Path backend\processed_violations\*.jpg).Count
```

### View Latest Images
```powershell
# View latest cropped image
Get-ChildItem -Path backend\cropped_images\*.jpg | Sort-Object LastWriteTime -Descending | Select-Object -First 1

# View latest violation
Get-ChildItem -Path backend\violations\*.jpg | Sort-Object LastWriteTime -Descending | Select-Object -First 1
```

## Support

For Windows-specific issues:
1. Check Windows Event Viewer for errors
2. Verify antivirus isn't blocking Python
3. Ensure Windows Defender Firewall allows connections
4. Check Windows Task Manager for resource usage

## System Requirements

**Minimum:**
- CPU: Intel Core i5 or equivalent
- RAM: 8 GB
- Storage: 20 GB free space
- GPU: Optional (CPU works but slower)

**Recommended:**
- CPU: Intel Core i7 or equivalent
- RAM: 16 GB
- Storage: 50 GB free space (SSD recommended)
- GPU: NVIDIA GTX 1060 or better with CUDA support

---

**All Unicode issues have been resolved! The pipeline is fully Windows-compatible.** 🎉

