#!/usr/bin/env python3
"""
Initialize Challan System - Create tables for vehicle owners and challans.
Run this after the violations database is set up.
"""

import os
import sys
from dotenv import load_dotenv
from violations_api import app, db, VehicleOwner, Challan, Violation

load_dotenv()

def init_challan_tables():
    """Create vehicle_owners and challans tables."""
    with app.app_context():
        try:
            print("🚀 Initializing Challan System Database")
            print("=" * 60)
            print()
            
            print("📊 Creating database tables...")
            
            # This will create all tables defined in the models
            db.create_all()
            
            print("✅ Database tables created successfully!")
            print()
            
            # Verify tables exist
            from sqlalchemy import inspect
            inspector = inspect(db.engine)
            tables = inspector.get_table_names()
            
            print("📋 Existing tables:")
            for table in tables:
                print(f"   ✅ {table}")
            
            print()
            
            # Check if we have the required tables
            required_tables = ['violations', 'vehicle_owners', 'challans']
            missing_tables = [t for t in required_tables if t not in tables]
            
            if missing_tables:
                print(f"⚠️  Missing tables: {', '.join(missing_tables)}")
                return False
            
            print("🎉 All required tables are present!")
            print()
            
            # Show table counts
            print("📊 Table Statistics:")
            print(f"   Violations: {Violation.query.count()} records")
            print(f"   Vehicle Owners: {VehicleOwner.query.count()} records")
            print(f"   Challans: {Challan.query.count()} records")
            print()
            
            print("=" * 60)
            print("✅ Challan System Initialization Complete!")
            print()
            print("📋 Next Steps:")
            print("1. Add vehicle owners using: POST /api/owners")
            print("2. Create violations (they will auto-generate challans)")
            print("3. View challans at: GET /api/challans")
            print("4. View statistics at: GET /api/challans/stats")
            print()
            print("💡 Example: Add a vehicle owner:")
            print('   curl -X POST http://localhost:5001/api/owners \\')
            print('   -H "Content-Type: application/json" \\')
            print('   -d \'{')
            print('     "number_plate": "MH12AB1234",')
            print('     "owner_name": "John Doe",')
            print('     "phone_number": "+919876543210",')
            print('     "email": "john@example.com"')
            print('   }\'')
            print()
            
            return True
            
        except Exception as e:
            print(f"❌ Error initializing database: {e}")
            print()
            print("🔍 Troubleshooting:")
            print("1. Make sure PostgreSQL is running")
            print("2. Check your .env file has correct database credentials")
            print("3. Ensure the database exists: psql -U <user> -d safehead_violations")
            print("4. Run fix_database.py first to ensure violations table is correct")
            return False

def add_sample_owners():
    """Add sample vehicle owners for testing."""
    with app.app_context():
        try:
            print("📝 Adding sample vehicle owners...")
            
            sample_owners = [
                {
                    'number_plate': 'MH12AB1234',
                    'owner_name': 'Rajesh Kumar',
                    'phone_number': '+919876543210',
                    'email': 'rajesh@example.com',
                    'vehicle_type': 'Scooter'
                },
                {
                    'number_plate': 'KA01CD5678',
                    'owner_name': 'Priya Sharma',
                    'phone_number': '+919876543211',
                    'email': 'priya@example.com',
                    'vehicle_type': 'Motorcycle'
                },
                {
                    'number_plate': 'DL03EF9012',
                    'owner_name': 'Amit Patel',
                    'phone_number': '+919876543212',
                    'email': 'amit@example.com',
                    'vehicle_type': 'Scooter'
                }
            ]
            
            added_count = 0
            for owner_data in sample_owners:
                # Check if owner already exists
                existing = VehicleOwner.query.filter_by(
                    number_plate=owner_data['number_plate']
                ).first()
                
                if not existing:
                    owner = VehicleOwner(**owner_data)
                    db.session.add(owner)
                    added_count += 1
                    print(f"   ✅ Added: {owner_data['number_plate']} - {owner_data['owner_name']}")
                else:
                    print(f"   ⏭️  Skipped: {owner_data['number_plate']} (already exists)")
            
            db.session.commit()
            
            print()
            print(f"✅ Added {added_count} sample vehicle owners!")
            return True
            
        except Exception as e:
            print(f"❌ Error adding sample owners: {e}")
            db.session.rollback()
            return False

def main():
    """Main function."""
    print()
    
    # Step 1: Initialize tables
    if not init_challan_tables():
        sys.exit(1)
    
    # Step 2: Ask if user wants to add sample data
    print("❓ Would you like to add sample vehicle owners for testing? (y/n): ", end='')
    try:
        response = input().strip().lower()
        if response == 'y':
            add_sample_owners()
    except:
        # Non-interactive mode, skip sample data
        pass
    
    print()
    print("🎉 Setup complete! Your challan system is ready to use.")
    print()

if __name__ == "__main__":
    main()


