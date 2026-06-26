# Challan System Documentation

## Overview

The Challan System automatically generates and manages traffic violation fines (challans) for helmet violations. When a violation is detected, the system:

1. Matches the number plate with vehicle owner database
2. Calculates the fine amount (progressive: ₹500 per person without helmet)
3. Automatically generates a challan
4. Stores challan with all violation details

---

## Database Schema

### 1. Vehicle Owners (`vehicle_owners`)

Stores information about vehicle owners.

| Field | Type | Description |
|-------|------|-------------|
| `number_plate` | String(20) | Primary Key - Vehicle number plate |
| `owner_name` | String(100) | Owner's full name |
| `phone_number` | String(20) | Contact phone number |
| `email` | String(100) | Email address (optional) |
| `address` | Text | Physical address (optional) |
| `vehicle_type` | String(50) | Type of vehicle (Scooter/Motorcycle) |
| `created_at` | DateTime | Record creation timestamp |
| `updated_at` | DateTime | Last update timestamp |

### 2. Challans (`challans`)

Stores generated traffic challans/fines.

| Field | Type | Description |
|-------|------|-------------|
| `challan_id` | Integer | Primary Key (Auto-increment) |
| `number_plate` | String(20) | Vehicle number plate |
| `violation_timestamp` | DateTime | When violation occurred |
| `image_url` | String(500) | Cloudinary URL of violation image |
| `challan_type` | String(50) | Type (no_helmet, triple_riding) |
| `no_helmet_count` | Integer | Number of people without helmets |
| `location` | String(100) | Violation location |
| `fine_amount` | Float | Total fine amount in rupees |
| `owner_name` | String(100) | Owner's name (denormalized) |
| `phone_number` | String(20) | Owner's phone (denormalized) |
| `status` | String(20) | pending/sent/paid/cancelled |
| `sent_at` | DateTime | When challan was sent |
| `paid_at` | DateTime | When fine was paid |
| `created_at` | DateTime | Record creation timestamp |
| `updated_at` | DateTime | Last update timestamp |

---

## Fine Calculation

### Progressive Fine System

The fine amount increases progressively based on the number of people without helmets:

| No-Helmet Count | Calculation | Total Fine |
|-----------------|-------------|------------|
| 1 person | 1 × ₹500 | ₹500 |
| 2 people | (1 × ₹500) + (2 × ₹500) | ₹1,500 |
| 3 people | (1 × ₹500) + (2 × ₹500) + (3 × ₹500) | ₹3,000 |
| 4 people | (1 × ₹500) + (2 × ₹500) + (3 × ₹500) + (4 × ₹500) | ₹5,000 |

**Formula**: `Total Fine = Σ(i × 500)` for i from 1 to no_helmet_count

**Code Implementation**:
```python
def calculate_fine(no_helmet_count):
    total_fine = 0
    for i in range(1, no_helmet_count + 1):
        total_fine += i * 500
    return total_fine
```

---

## API Endpoints

### Vehicle Owners API

#### 1. Create Vehicle Owner
```http
POST /api/owners
Content-Type: application/json

{
  "number_plate": "MH12AB1234",
  "owner_name": "Rajesh Kumar",
  "phone_number": "+919876543210",
  "email": "rajesh@example.com",
  "address": "123 Main St, Mumbai",
  "vehicle_type": "Scooter"
}
```

**Response (201)**:
```json
{
  "success": true,
  "message": "Vehicle owner created successfully",
  "owner": {
    "number_plate": "MH12AB1234",
    "owner_name": "Rajesh Kumar",
    ...
  }
}
```

#### 2. Get All Owners
```http
GET /api/owners?page=1&per_page=20&search=MH12
```

**Response (200)**:
```json
{
  "success": true,
  "owners": [...],
  "pagination": {
    "page": 1,
    "pages": 5,
    "total": 100,
    "per_page": 20,
    "has_next": true,
    "has_prev": false
  }
}
```

#### 3. Get Owner by Number Plate
```http
GET /api/owners/MH12AB1234
```

#### 4. Update Owner
```http
PUT /api/owners/MH12AB1234
Content-Type: application/json

{
  "phone_number": "+919876543999",
  "email": "newemail@example.com"
}
```

#### 5. Delete Owner
```http
DELETE /api/owners/MH12AB1234
```

---

### Challans API

#### 1. Get All Challans
```http
GET /api/challans?page=1&per_page=20&status=pending&search=MH12
```

**Query Parameters**:
- `page`: Page number (default: 1)
- `per_page`: Results per page (default: 20)
- `status`: Filter by status (pending/sent/paid/cancelled)
- `search`: Search by number plate or owner name

**Response (200)**:
```json
{
  "success": true,
  "challans": [
    {
      "challan_id": 1,
      "number_plate": "MH12AB1234",
      "violation_timestamp": "2025-10-25T10:30:00",
      "image_url": "https://res.cloudinary.com/...",
      "challan_type": "no_helmet",
      "no_helmet_count": 2,
      "location": "Main Street Camera 1",
      "fine_amount": 1500.0,
      "owner_name": "Rajesh Kumar",
      "phone_number": "+919876543210",
      "status": "pending",
      "sent_at": null,
      "paid_at": null,
      "created_at": "2025-10-25T10:30:05",
      "updated_at": "2025-10-25T10:30:05"
    }
  ],
  "pagination": {...}
}
```

#### 2. Get Single Challan
```http
GET /api/challans/1
```

#### 3. Update Challan Status
```http
PUT /api/challans/1/status
Content-Type: application/json

{
  "status": "sent"
}
```

**Status Values**: `pending`, `sent`, `paid`, `cancelled`

**Response (200)**:
```json
{
  "success": true,
  "message": "Challan status updated successfully",
  "challan": {...}
}
```

#### 4. Get Challan Statistics
```http
GET /api/challans/stats
```

**Response (200)**:
```json
{
  "success": true,
  "stats": {
    "total_challans": 150,
    "pending_challans": 50,
    "sent_challans": 40,
    "paid_challans": 55,
    "cancelled_challans": 5,
    "total_fine_amount": 225000.0,
    "paid_fine_amount": 82500.0,
    "pending_fine_amount": 135000.0
  }
}
```

---

## Automatic Challan Generation

### How It Works

1. **Violation Created**: When a new violation is detected and saved
2. **Owner Lookup**: System searches for matching number plate in `vehicle_owners`
3. **Fine Calculation**: Calculates fine based on `no_helmet_count`
4. **Challan Creation**: Generates challan with all details
5. **Response**: Returns violation + challan in API response

### Example Flow

```python
# 1. Violation detected
violation_data = {
    'number_plate': 'MH12AB1234',
    'violation_type': 'no_helmet',
    'no_helmet_count': 2,
    'image_url': 'https://cloudinary.com/image.jpg',
    'location': 'Main Street',
    'violation_timestamp': '2025-10-25T10:30:00'
}

# 2. System automatically:
# - Finds owner with plate MH12AB1234
# - Calculates fine: 2 people = ₹1,500
# - Creates challan with status 'pending'

# 3. Returns both violation and challan
{
    "success": true,
    "violation": {...},
    "challan_generated": true,
    "challan": {
        "challan_id": 1,
        "fine_amount": 1500.0,
        ...
    }
}
```

---

## Setup Instructions

### 1. Install Dependencies

Already included in `requirements.txt`:
```
flask
flask-cors
flask-sqlalchemy
psycopg2-binary
python-dotenv
cloudinary
```

### 2. Configure Database

Add to `.env`:
```bash
DB_HOST=localhost
DB_PORT=5432
DB_NAME=safehead_violations
DB_USER=postgres
DB_PASSWORD=your_password
```

### 3. Initialize Database

```bash
cd backend
python init_challan_system.py
```

This will:
- Create `vehicle_owners` and `challans` tables
- Verify all tables exist
- Optionally add sample data

### 4. Add Vehicle Owners

**Option A: Using API**
```bash
curl -X POST http://localhost:5001/api/owners \
  -H "Content-Type: application/json" \
  -d '{
    "number_plate": "MH12AB1234",
    "owner_name": "Rajesh Kumar",
    "phone_number": "+919876543210",
    "email": "rajesh@example.com"
  }'
```

**Option B: Using Python**
```python
from violations_api import app, db, VehicleOwner

with app.app_context():
    owner = VehicleOwner(
        number_plate="MH12AB1234",
        owner_name="Rajesh Kumar",
        phone_number="+919876543210",
        email="rajesh@example.com"
    )
    db.session.add(owner)
    db.session.commit()
```

### 5. Start Violations API

```bash
python violations_api.py
```

Server will start on `http://localhost:5001`

---

## Testing the System

### 1. Add Test Owner
```bash
curl -X POST http://localhost:5001/api/owners \
  -H "Content-Type: application/json" \
  -d '{
    "number_plate": "MH12AB1234",
    "owner_name": "Test User",
    "phone_number": "+919876543210"
  }'
```

### 2. Create Violation (Auto-generates Challan)
```bash
curl -X POST http://localhost:5001/api/violations \
  -H "Content-Type: application/json" \
  -d '{
    "number_plate": "MH12AB1234",
    "violation_type": "no_helmet",
    "no_helmet_count": 2,
    "image_url": "https://example.com/image.jpg",
    "location": "Test Location",
    "violation_timestamp": "2025-10-25T10:30:00"
  }'
```

### 3. Check Generated Challan
```bash
curl http://localhost:5001/api/challans
```

### 4. Update Challan Status
```bash
curl -X PUT http://localhost:5001/api/challans/1/status \
  -H "Content-Type: application/json" \
  -d '{"status": "sent"}'
```

### 5. View Statistics
```bash
curl http://localhost:5001/api/challans/stats
```

---

## Integration with Main System

The challan system is fully integrated with the violations pipeline:

1. **Vehicle Detection** → Crops vehicle with 50px padding
2. **Helmet Detection** → Detects people without helmets
3. **Violation Creation** → Saves to database
4. **Cloudinary Upload** → Stores violation image
5. **Challan Generation** ✨ **NEW** → Automatically creates challan
6. **Owner Notification** (Future) → Send SMS/Email to owner

---

## Future Enhancements

### Phase 1 (Current) ✅
- [x] Vehicle owner database
- [x] Challan generation
- [x] Progressive fine calculation
- [x] API endpoints for management

### Phase 2 (Planned)
- [ ] SMS notifications to vehicle owners
- [ ] Email notifications with violation image
- [ ] Payment gateway integration
- [ ] Challan PDF generation
- [ ] Admin dashboard for challan management
- [ ] Bulk challan operations
- [ ] Export challans to Excel/PDF

### Phase 3 (Future)
- [ ] Mobile app for payments
- [ ] WhatsApp notifications
- [ ] Appeal system for challans
- [ ] Integration with RTO database
- [ ] Automated reminders for unpaid challans

---

## Troubleshooting

### Issue: Challan not generated
**Cause**: No owner found for number plate  
**Solution**: Add vehicle owner using `/api/owners` endpoint

### Issue: Wrong fine amount
**Cause**: Incorrect `no_helmet_count` in violation  
**Solution**: Verify helmet detection is working correctly

### Issue: Database errors
**Cause**: Tables not created  
**Solution**: Run `python init_challan_system.py`

### Issue: Can't connect to database
**Cause**: Wrong credentials or PostgreSQL not running  
**Solution**: Check `.env` file and start PostgreSQL

---

## API Response Codes

| Code | Meaning | Description |
|------|---------|-------------|
| 200 | OK | Request successful |
| 201 | Created | Resource created successfully |
| 400 | Bad Request | Missing required fields |
| 404 | Not Found | Resource not found |
| 409 | Conflict | Resource already exists |
| 500 | Server Error | Internal server error |

---

## Security Considerations

1. **Data Privacy**: Phone numbers and personal data are stored securely
2. **API Authentication**: Add authentication for production
3. **Rate Limiting**: Implement rate limiting for API endpoints
4. **Input Validation**: All inputs are validated before database insertion
5. **SQL Injection**: Using SQLAlchemy ORM prevents SQL injection

---

## Support & Maintenance

### Logs
Check terminal output for:
- Challan generation messages
- Database connection status
- API request logs

### Database Backup
```bash
pg_dump safehead_violations > backup.sql
```

### Database Restore
```bash
psql safehead_violations < backup.sql
```

---

**Version**: 1.0  
**Last Updated**: October 25, 2025  
**Status**: Production Ready ✅


