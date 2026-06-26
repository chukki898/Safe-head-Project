from flask_sqlalchemy import SQLAlchemy
from datetime import datetime
import uuid

db = SQLAlchemy()

class Violation(db.Model):
    """Violation model for storing helmet violation records."""
    
    __tablename__ = 'violations'
    
    # Primary key - number plate
    number_plate = db.Column(db.String(20), primary_key=True, nullable=False)
    
    # Violation details
    violation_type = db.Column(db.String(50), nullable=False)  # e.g., 'no_helmet', 'helmet_violation'
    violation_description = db.Column(db.Text, nullable=True)
    
    # Image information
    image_url = db.Column(db.String(500), nullable=False)  # Cloudinary URL
    image_public_id = db.Column(db.String(200), nullable=True)  # Cloudinary public ID for deletion
    
    # Timing information
    violation_timestamp = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Detection details
    confidence_score = db.Column(db.Float, nullable=True)  # Detection confidence
    vehicle_id = db.Column(db.String(50), nullable=True)  # Internal vehicle tracking ID
    crop_filename = db.Column(db.String(200), nullable=True)  # Original crop filename
    no_helmet_count = db.Column(db.Integer, nullable=True, default=1)  # Number of people without helmets
    
    # Location information (optional)
    location = db.Column(db.String(200), nullable=True)
    camera_id = db.Column(db.String(50), nullable=True)
    
    # Status
    status = db.Column(db.String(20), default='active')  # active, resolved, dismissed
    
    def __repr__(self):
        return f'<Violation {self.number_plate}: {self.violation_type}>'
    
    def to_dict(self):
        """Convert violation to dictionary for JSON serialization."""
        return {
            'number_plate': self.number_plate,
            'violation_type': self.violation_type,
            'violation_description': self.violation_description,
            'image_url': self.image_url,
            'image_public_id': self.image_public_id,
            'violation_timestamp': self.violation_timestamp.isoformat() if self.violation_timestamp else None,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'updated_at': self.updated_at.isoformat() if self.updated_at else None,
            'confidence_score': self.confidence_score,
            'vehicle_id': self.vehicle_id,
            'crop_filename': self.crop_filename,
            'no_helmet_count': self.no_helmet_count,
            'location': self.location,
            'camera_id': self.camera_id,
            'status': self.status
        }
    
    @classmethod
    def create_violation(cls, number_plate, violation_type, image_url, **kwargs):
        """Create a new violation record."""
        violation = cls(
            number_plate=number_plate,
            violation_type=violation_type,
            image_url=image_url,
            **kwargs
        )
        return violation

class VehicleOwner(db.Model):
    """Vehicle owner model for storing vehicle and owner details."""
    
    __tablename__ = 'vehicle_owners'
    
    # Primary key
    number_plate = db.Column(db.String(20), primary_key=True, nullable=False)
    
    # Owner details
    owner_name = db.Column(db.String(100), nullable=False)
    phone_number = db.Column(db.String(20), nullable=False)
    email = db.Column(db.String(100), nullable=True)
    address = db.Column(db.Text, nullable=True)
    vehicle_type = db.Column(db.String(50), nullable=True)
    
    # Timestamps
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    def __repr__(self):
        return f'<VehicleOwner {self.number_plate}: {self.owner_name}>'
    
    def to_dict(self):
        """Convert vehicle owner to dictionary for JSON serialization."""
        return {
            'number_plate': self.number_plate,
            'owner_name': self.owner_name,
            'phone_number': self.phone_number,
            'email': self.email,
            'address': self.address,
            'vehicle_type': self.vehicle_type,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'updated_at': self.updated_at.isoformat() if self.updated_at else None
        }

class Challan(db.Model):
    """Challan model for storing traffic fines."""
    
    __tablename__ = 'challans'
    
    # Primary key
    challan_id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    
    # Violation details
    number_plate = db.Column(db.String(20), nullable=False)
    violation_timestamp = db.Column(db.DateTime, nullable=False)
    image_url = db.Column(db.String(500), nullable=True)
    challan_type = db.Column(db.String(50), nullable=False)
    no_helmet_count = db.Column(db.Integer, nullable=False, default=1)
    location = db.Column(db.String(100), nullable=True)
    fine_amount = db.Column(db.Float, nullable=False)
    
    # Owner details (denormalized for quick access)
    owner_name = db.Column(db.String(100), nullable=True)
    phone_number = db.Column(db.String(20), nullable=True)
    
    # Challan status tracking
    status = db.Column(db.String(20), nullable=False, default='pending')  # pending, sent, paid, cancelled
    sent_at = db.Column(db.DateTime, nullable=True)
    paid_at = db.Column(db.DateTime, nullable=True)
    
    # Timestamps
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    def __repr__(self):
        return f'<Challan {self.challan_id}: {self.number_plate} - ₹{self.fine_amount}>'
    
    def to_dict(self):
        """Convert challan to dictionary for JSON serialization."""
        return {
            'challan_id': self.challan_id,
            'number_plate': self.number_plate,
            'violation_timestamp': self.violation_timestamp.isoformat() if self.violation_timestamp else None,
            'image_url': self.image_url,
            'challan_type': self.challan_type,
            'no_helmet_count': self.no_helmet_count,
            'location': self.location,
            'fine_amount': self.fine_amount,
            'owner_name': self.owner_name,
            'phone_number': self.phone_number,
            'status': self.status,
            'sent_at': self.sent_at.isoformat() if self.sent_at else None,
            'paid_at': self.paid_at.isoformat() if self.paid_at else None,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'updated_at': self.updated_at.isoformat() if self.updated_at else None
        }
    
    @staticmethod
    def calculate_fine(no_helmet_count):
        """Calculate progressive fine amount.
        
        Formula: Total Fine = Σ(i × 500) for i from 1 to no_helmet_count
        
        Examples:
        - 1 person: 1 × 500 = ₹500
        - 2 people: (1 × 500) + (2 × 500) = ₹1,500
        - 3 people: (1 × 500) + (2 × 500) + (3 × 500) = ₹3,000
        """
        if no_helmet_count <= 0:
            return 0
        
        total_fine = 0
        for i in range(1, no_helmet_count + 1):
            total_fine += i * 500
        
        return total_fine
