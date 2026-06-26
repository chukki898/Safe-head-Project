# Challan System - Quick Start Guide

## 🚀 Setup in 3 Steps

### Step 1: Initialize Database

```bash
cd backend
python init_challan_system.py
```

**What this does:**
- Creates `vehicle_owners` table
- Creates `challans` table
- Optionally adds sample data
- Verifies everything is working

**Expected Output:**
```
🚀 Initializing Challan System Database
============================================================

📊 Creating database tables...
✅ Database tables created successfully!

📋 Existing tables:
   ✅ violations
   ✅ vehicle_owners
   ✅ challans

🎉 All required tables are present!
```

---

### Step 2: Add Vehicle Owners

**Using cURL:**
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

**Using Postman:**
- Method: POST
- URL: `http://localhost:5001/api/owners`
- Body (JSON):
```json
{
  "number_plate": "MH12AB1234",
  "owner_name": "Rajesh Kumar",
  "phone_number": "+919876543210",
  "email": "rajesh@example.com",
  "vehicle_type": "Scooter"
}
```

---

### Step 3: Test the System

1. **Start the services:**
```bash
# Terminal 1: Violations API
python violations_api.py

# Terminal 2: Main App
python app.py

# Terminal 3: Image Pipeline (if using)
python start_image_pipeline.py
```

2. **Process a violation** (manual test):
```bash
curl -X POST http://localhost:5001/api/violations \
  -H "Content-Type: application/json" \
  -d '{
    "number_plate": "MH12AB1234",
    "violation_type": "no_helmet",
    "no_helmet_count": 2,
    "image_url": "https://example.com/image.jpg",
    "location": "Main Street",
    "violation_timestamp": "2025-10-25T10:30:00"
  }'
```

3. **Check generated challan:**
```bash
curl http://localhost:5001/api/challans
```

**Expected Response:**
```json
{
  "success": true,
  "challans": [
    {
      "challan_id": 1,
      "number_plate": "MH12AB1234",
      "fine_amount": 1500.0,
      "no_helmet_count": 2,
      "status": "pending",
      "owner_name": "Rajesh Kumar",
      "phone_number": "+919876543210"
    }
  ]
}
```

---

## 📊 Fine Calculation Examples

| No-Helmet Count | Calculation | Total Fine |
|-----------------|-------------|------------|
| 1 person | 1 × ₹500 | **₹500** |
| 2 people | (1 × ₹500) + (2 × ₹500) | **₹1,500** |
| 3 people | Sum(1+2+3) × ₹500 | **₹3,000** |
| 4 people | Sum(1+2+3+4) × ₹500 | **₹5,000** |

---

## 🔍 Quick Commands

### Check System Status
```bash
curl http://localhost:5001/api/health
```

### Get All Challans
```bash
curl http://localhost:5001/api/challans
```

### Get Challan Statistics
```bash
curl http://localhost:5001/api/challans/stats
```

### Search Owners
```bash
curl "http://localhost:5001/api/owners?search=MH12"
```

### Filter Challans by Status
```bash
curl "http://localhost:5001/api/challans?status=pending"
```

### Update Challan Status to "Sent"
```bash
curl -X PUT http://localhost:5001/api/challans/1/status \
  -H "Content-Type: application/json" \
  -d '{"status": "sent"}'
```

### Mark Challan as Paid
```bash
curl -X PUT http://localhost:5001/api/challans/1/status \
  -H "Content-Type: application/json" \
  -d '{"status": "paid"}'
```

---

## 🎯 API Endpoints Reference

| Endpoint | Method | Purpose |
|----------|--------|---------|
| `/api/owners` | POST | Add vehicle owner |
| `/api/owners` | GET | List all owners |
| `/api/owners/:plate` | GET | Get specific owner |
| `/api/owners/:plate` | PUT | Update owner |
| `/api/owners/:plate` | DELETE | Delete owner |
| `/api/challans` | GET | List all challans |
| `/api/challans/:id` | GET | Get specific challan |
| `/api/challans/:id/status` | PUT | Update challan status |
| `/api/challans/stats` | GET | Get statistics |
| `/api/violations` | POST | Create violation (auto-generates challan) |
| `/api/health` | GET | Check API health |

---

## ✅ Verification Checklist

- [ ] Database tables created (`violations`, `vehicle_owners`, `challans`)
- [ ] At least one vehicle owner added
- [ ] Violations API running on port 5001
- [ ] Test violation created successfully
- [ ] Challan auto-generated with correct fine amount
- [ ] Can view challans at `/api/challans`
- [ ] Can view statistics at `/api/challans/stats`

---

## 🐛 Troubleshooting

### Challan not generated?
**Check:** Does the number plate exist in vehicle_owners?
```bash
curl http://localhost:5001/api/owners/MH12AB1234
```

### Wrong fine amount?
**Check:** Is `no_helmet_count` correct in the violation?

### Can't connect to API?
**Check:** Is violations_api.py running?
```bash
curl http://localhost:5001/api/health
```

### Database error?
**Run:** 
```bash
python fix_database.py
python init_challan_system.py
```

---

## 🎓 Next Steps

1. ✅ **Add more vehicle owners** for your test number plates
2. ✅ **Start the video pipeline** and let violations auto-generate
3. ✅ **Monitor challans** via API or create a frontend dashboard
4. 🔜 **Implement SMS notifications** to send challans to owners
5. 🔜 **Add payment gateway** for fine collection

---

## 📞 Support

If you encounter issues:
1. Check the logs in terminal
2. Review `backend/CHALLAN_SYSTEM.md` for detailed docs
3. Verify `.env` file has correct credentials
4. Ensure PostgreSQL is running

---

**Created:** October 25, 2025  
**Version:** 1.0  
**Status:** ✅ Ready to Use


