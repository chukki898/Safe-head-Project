from flask import Flask, request, jsonify, send_file
from flask_cors import CORS
from flask_sqlalchemy import SQLAlchemy
from datetime import datetime
import os
from dotenv         import load_dotenv
import cloudinary
import cloudinary.uploader
import cloudinary.api
import threading
import time
import cv2
import numpy as np
from ultralytics import YOLO
import shutil

# Load environment variables
load_dotenv()

# Initialize Flask app
app = Flask(__name__)
CORS(app)

# Database configuration
app.config['SQLALCHEMY_DATABASE_URI'] = os.getenv('DATABASE_URL', 'postgresql://username:password@localhost/safehead_violations')
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

# Initialize database
db = SQLAlchemy(app)

# Cloudinary configuration
cloudinary.config(
    cloud_name=os.getenv('CLOUDINARY_CLOUD_NAME'),
    api_key=os.getenv('CLOUDINARY_API_KEY'),
    api_secret=os.getenv('CLOUDINARY_API_SECRET')
)

# =============================
# HELMET DETECTION CONFIGURATION
# =============================
CROPPED_IMAGES_DIR = os.path.join(os.path.dirname(__file__), "cropped_images")
VIOLATIONS_DIR = os.path.join(os.path.dirname(__file__), "violations")
HELMET_MODEL_PATH = os.path.join(os.path.dirname(__file__), "best-helmet-2.pt")

# Create directories
os.makedirs(CROPPED_IMAGES_DIR, exist_ok=True)
os.makedirs(VIOLATIONS_DIR, exist_ok=True)

# Global helmet detection state
helmet_pipeline = None

# =============================
# DATABASE MODELS
# =============================
class Violation(db.Model):
    __tablename__ = 'violations'
    
    number_plate = db.Column(db.String(20), primary_key=True)
    violation_type = db.Column(db.String(50), nullable=False)
    violation_description = db.Column(db.Text)
    image_url = db.Column(db.String(500))
    image_public_id = db.Column(db.String(100))
    violation_timestamp = db.Column(db.DateTime, nullable=False)
    confidence_score = db.Column(db.Float)
    vehicle_id = db.Column(db.String(50))
    crop_filename = db.Column(db.String(200))
    no_helmet_count = db.Column(db.Integer, nullable=True, default=1)
    location = db.Column(db.String(100))
    camera_id = db.Column(db.String(50))
    status = db.Column(db.String(20), default='active')
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    def to_dict(self):
        return {
            'number_plate': self.number_plate,
            'violation_type': self.violation_type,
            'violation_description': self.violation_description,
            'image_url': self.image_url,
            'image_public_id': self.image_public_id,
            'violation_timestamp': self.violation_timestamp.isoformat() if self.violation_timestamp else None,
            'confidence_score': self.confidence_score,
            'vehicle_id': self.vehicle_id,
            'crop_filename': self.crop_filename,
            'no_helmet_count': self.no_helmet_count,
            'location': self.location,
            'camera_id': self.camera_id,
            'status': self.status,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'updated_at': self.updated_at.isoformat() if self.updated_at else None
        }
    
    @classmethod
    def create_violation(cls, **kwargs):
        violation = cls(**kwargs)
        return violation

class VehicleOwner(db.Model):
    __tablename__ = 'vehicle_owners'
    
    number_plate = db.Column(db.String(20), primary_key=True)
    owner_name = db.Column(db.String(100), nullable=False)
    phone_number = db.Column(db.String(20), nullable=False)
    email = db.Column(db.String(100))
    address = db.Column(db.Text)
    vehicle_type = db.Column(db.String(50))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    def to_dict(self):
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
    __tablename__ = 'challans'
    
    challan_id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    number_plate = db.Column(db.String(20), nullable=False)
    violation_timestamp = db.Column(db.DateTime, nullable=False)
    image_url = db.Column(db.String(500))
    challan_type = db.Column(db.String(50), nullable=False)  # 'no_helmet', 'triple_riding', etc.
    no_helmet_count = db.Column(db.Integer, default=1)
    location = db.Column(db.String(100))
    fine_amount = db.Column(db.Float, nullable=False)
    
    # Owner details (denormalized for easy access)
    owner_name = db.Column(db.String(100))
    phone_number = db.Column(db.String(20))
    
    # Challan status
    status = db.Column(db.String(20), default='pending')  # pending, sent, paid, cancelled
    sent_at = db.Column(db.DateTime)
    paid_at = db.Column(db.DateTime)
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    def to_dict(self):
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
        """Calculate progressive fine: 500 for first, 1000 for second, 1500 for third, etc."""
        if no_helmet_count <= 0:
            return 0
        
        total_fine = 0
        for i in range(1, no_helmet_count + 1):
            total_fine += i * 500
        
        return total_fine

# =============================
# SAFE MODEL LOADING
# =============================
def load_yolo_model_safe(model_path):
    """
    Safely load YOLO model with PyTorch 2.6 compatibility.
    Handles the weights_only parameter issue.
    """
    try:
        # Method 1: Try with safe globals
        import torch
        from ultralytics.nn.tasks import DetectionModel
        
        # Add safe globals for YOLO model loading
        torch.serialization.add_safe_globals([DetectionModel])
        
        model = YOLO(model_path)
        return model
        
    except Exception as e1:
        try:
            # Method 2: Monkey patch torch.load
            import torch
            original_load = torch.load
            
            def safe_load(*args, **kwargs):
                kwargs['weights_only'] = False
                return original_load(*args, **kwargs)
            
            torch.load = safe_load
            model = YOLO(model_path)
            torch.load = original_load  # Restore original
            
            return model
            
        except Exception as e2:
            try:
                # Method 3: Set environment variable
                import os
                os.environ['TORCH_SERIALIZATION_WEIGHTS_ONLY'] = 'False'
                model = YOLO(model_path)
                return model
                
            except Exception as e3:
                raise Exception(f"Could not load YOLO model {model_path}. Try updating ultralytics or downgrading PyTorch.")

# =============================
# HELMET DETECTION PIPELINE
# =============================
class HelmetDetectionPipeline:
    def __init__(self):
        """Initialize helmet detection pipeline."""
        self.is_running = False
        self.processed_files = set()
        self.helmet_model = None
        self.confidence_threshold = 0.25
        self.poll_interval = 2.0  # Check every 2 seconds
        
        # Load helmet model
        try:
            if os.path.exists(HELMET_MODEL_PATH):
                print(f"[SEARCH] Loading helmet detection model from {HELMET_MODEL_PATH}")
                self.helmet_model = load_yolo_model_safe(HELMET_MODEL_PATH)
                print("[OK] Helmet detection model loaded successfully")
            else:
                print(f"[WARNING] Helmet model not found at {HELMET_MODEL_PATH}")
        except Exception as e:
            print(f"[ERROR] Error loading helmet model: {e}")
    
    def detect_helmets(self, image_path):
        """Run helmet detection on an image."""
        if not self.helmet_model:
            return []
        
        try:
            # Load image
            image = cv2.imread(image_path)
            if image is None:
                return []
            
            # Run detection
            results = self.helmet_model(image, conf=self.confidence_threshold)
            detections = []
            
            if results and len(results) > 0:
                result = results[0]
                if result.boxes is not None:
                    for box, cls, conf in zip(result.boxes.xyxy, result.boxes.cls, result.boxes.conf):
                        x1, y1, x2, y2 = box.cpu().numpy()
                        class_name = self.helmet_model.names[int(cls)]
                        detections.append({
                            'class': class_name,
                            'confidence': float(conf.cpu().numpy()),
                            'bbox': [int(x1), int(y1), int(x2), int(y2)]
                        })
            
            return detections
        except Exception as e:
            print(f"[ERROR] Error detecting helmets in {image_path}: {e}")
            return []
    
    def process_image(self, filename):
        """Process a single cropped image for helmet violations."""
        try:
            crop_path = os.path.join(CROPPED_IMAGES_DIR, filename)
            
            if not os.path.exists(crop_path):
                return
            
            # Run helmet detection
            detections = self.detect_helmets(crop_path)
            
            if not detections:
                return
            
            # Check for no_helmet violations
            no_helmet_detections = [d for d in detections if 'no_helmet' in d.get('class', '').lower() or 'without' in d.get('class', '').lower()]
            
            if no_helmet_detections:
                no_helmet_count = len(no_helmet_detections)
                
                # Load image
                image = cv2.imread(crop_path)
                if image is None:
                    return
                
                # Annotate image with detections
                annotated_image = image.copy()
                
                for detection in detections:
                    x1, y1, x2, y2 = detection['bbox']
                    confidence = detection.get('confidence', 0)
                    label = detection.get('class', 'Unknown')
                    
                    # White color for all annotations
                    color = (255, 255, 255)
                    
                    # Draw bounding box
                    cv2.rectangle(annotated_image, (x1, y1), (x2, y2), color, 2)
                    
                    # Draw label
                    label_text = f"{label}: {confidence:.2f}"
                    cv2.putText(annotated_image, label_text, (x1, y2 + 20), 
                               cv2.FONT_HERSHEY_SIMPLEX, 0.6, color, 2)
                
                # Add violation count overlay
                count_text = f"No Helmets: {no_helmet_count}"
                cv2.putText(annotated_image, count_text, (10, 30), 
                           cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 0, 255), 2)
                
                # Generate violation filename with no helmet count
                violation_filename = filename.replace('.jpg', f'_nohelmets{no_helmet_count}.jpg')
                violation_filename = f"violation_{violation_filename}"
                violation_path = os.path.join(VIOLATIONS_DIR, violation_filename)
                
                # Save annotated image to violations directory
                cv2.imwrite(violation_path, annotated_image)
                
                print(f"[OK] Violation detected: {filename} → {violation_filename} (No helmets: {no_helmet_count})")
            
        except Exception as e:
            print(f"[ERROR] Error processing {filename}: {e}")
    
    def run(self):
        """Main processing loop."""
        print("[START] Starting Helmet Detection Pipeline...")
        print(f"[DIR] Monitoring: {CROPPED_IMAGES_DIR}")
        print(f"[DIR] Violations: {VIOLATIONS_DIR}")
        print(f"[TIME] Poll interval: {self.poll_interval}s")
        
        self.is_running = True
        
        while self.is_running:
            try:
                # Get list of files in cropped_images directory
                if not os.path.exists(CROPPED_IMAGES_DIR):
                    time.sleep(self.poll_interval)
                    continue
                
                current_files = set([f for f in os.listdir(CROPPED_IMAGES_DIR) 
                                    if f.lower().endswith('.jpg') and 'vehicle_' in f])
                
                # Find new files
                new_files = current_files - self.processed_files
                
                if new_files:
                    print(f"[LIST] Found {len(new_files)} new images to process")
                    for filename in new_files:
                        # Wait for file to be fully written
                        time.sleep(0.5)
                        self.process_image(filename)
                        self.processed_files.add(filename)
                
                # Sleep before next check
                time.sleep(self.poll_interval)
                
            except Exception as e:
                print(f"[ERROR] Error in helmet detection loop: {e}")
                time.sleep(self.poll_interval)
    
    def stop(self):
        """Stop the pipeline."""
        print("[STOP] Stopping Helmet Detection Pipeline...")
        self.is_running = False

# =============================
# HELPER FUNCTIONS
# =============================

def generate_challan_for_violation(violation_data):
    """Generate a challan when a violation is created."""
    try:
        number_plate = violation_data.get('number_plate')
        
        # Find vehicle owner
        owner = VehicleOwner.query.filter_by(number_plate=number_plate).first()
        
        if not owner:
            print(f"[WARNING] No owner found for plate: {number_plate}")
            return None
        
        # Calculate fine based on no_helmet_count
        no_helmet_count = violation_data.get('no_helmet_count', 1)
        fine_amount = Challan.calculate_fine(no_helmet_count)
        
        # Create challan
        challan = Challan(
            number_plate=number_plate,
            violation_timestamp=violation_data.get('violation_timestamp'),
            image_url=violation_data.get('image_url'),
            challan_type=violation_data.get('violation_type', 'no_helmet'),
            no_helmet_count=no_helmet_count,
            location=violation_data.get('location', 'Unknown'),
            fine_amount=fine_amount,
            owner_name=owner.owner_name,
            phone_number=owner.phone_number,
            status='pending'
        )
        
        db.session.add(challan)
        db.session.commit()
        
        print(f"[OK] Challan generated: ID={challan.challan_id}, Plate={number_plate}, Fine=Rs{fine_amount}")
        
        return challan
        
    except Exception as e:
        print(f"[ERROR] Error generating challan: {e}")
        db.session.rollback()
        return None

# =============================
# API ROUTES
# =============================

@app.route('/api/violations', methods=['POST'])
def create_violation():
    """Create a new violation record."""
    try:
        data = request.get_json()
        
        # Validate required fields
        required_fields = ['number_plate', 'violation_type', 'violation_timestamp']
        for field in required_fields:
            if field not in data:
                return jsonify({
                    'success': False,
                    'message': f'Missing required field: {field}'
                }), 400
        
        # Check if violation already exists
        existing_violation = Violation.query.filter_by(number_plate=data['number_plate']).first()
        
        if existing_violation:
            # Update existing violation
            for key, value in data.items():
                if hasattr(existing_violation, key):
                    setattr(existing_violation, key, value)
            existing_violation.updated_at = datetime.utcnow()
            db.session.commit()
            
            return jsonify({
                'success': True,
                'message': 'Violation updated successfully',
                'violation': existing_violation.to_dict()
            }), 200
        else:
            # Create new violation
            violation = Violation.create_violation(**data)
            db.session.add(violation)
            db.session.commit()
            
            # Automatically generate challan for this violation
            challan = generate_challan_for_violation(data)
            
            response_data = {
                'success': True,
                'message': 'Violation created successfully',
                'violation': violation.to_dict()
            }
            
            if challan:
                response_data['challan_generated'] = True
                response_data['challan'] = challan.to_dict()
            else:
                response_data['challan_generated'] = False
                response_data['challan_message'] = 'No owner found for this number plate'
            
            return jsonify(response_data), 201
            
    except Exception as e:
        db.session.rollback()
        return jsonify({
            'success': False,
            'message': f'Error creating violation: {str(e)}'
        }), 500

@app.route('/api/violations', methods=['GET'])
def get_violations():
    """Get all violations with pagination and filtering."""
    try:
        page = request.args.get('page', 1, type=int)
        per_page = request.args.get('per_page', 20, type=int)
        status = request.args.get('status', '')
        search = request.args.get('search', '')
        
        # Build query
        query = Violation.query
        
        if status:
            query = query.filter(Violation.status == status)
        
        if search:
            query = query.filter(Violation.number_plate.ilike(f'%{search}%'))
        
        # Order by created_at descending
        query = query.order_by(Violation.created_at.desc())
        
        # Paginate
        pagination = query.paginate(
            page=page, 
            per_page=per_page, 
            error_out=False
        )
        
        violations = [violation.to_dict() for violation in pagination.items]
        
        return jsonify({
            'success': True,
            'violations': violations,
            'pagination': {
                'page': pagination.page,
                'pages': pagination.pages,
                'per_page': pagination.per_page,
                'total': pagination.total,
                'has_next': pagination.has_next,
                'has_prev': pagination.has_prev
            }
        }), 200
        
    except Exception as e:
        return jsonify({
            'success': False,
            'message': f'Error fetching violations: {str(e)}'
        }), 500

@app.route('/api/violations/<number_plate>', methods=['GET'])
def get_violation(number_plate):
    """Get a specific violation by number plate."""
    try:
        violation = Violation.query.filter_by(number_plate=number_plate).first()
        
        if not violation:
            return jsonify({
                'success': False,
                'message': 'Violation not found'
            }), 404
        
        return jsonify({
            'success': True,
            'violation': violation.to_dict()
        }), 200
        
    except Exception as e:
        return jsonify({
            'success': False,
            'message': f'Error fetching violation: {str(e)}'
        }), 500

@app.route('/api/violations/<number_plate>', methods=['PUT'])
def update_violation(number_plate):
    """Update a violation's status."""
    try:
        data = request.get_json()
        violation = Violation.query.filter_by(number_plate=number_plate).first()
        
        if not violation:
            return jsonify({
                'success': False,
                'message': 'Violation not found'
            }), 404
        
        # Update fields
        for key, value in data.items():
            if hasattr(violation, key):
                setattr(violation, key, value)
        
        violation.updated_at = datetime.utcnow()
        db.session.commit()
        
        return jsonify({
            'success': True,
            'message': 'Violation updated successfully',
            'violation': violation.to_dict()
        }), 200
        
    except Exception as e:
        db.session.rollback()
        return jsonify({
            'success': False,
            'message': f'Error updating violation: {str(e)}'
        }), 500

@app.route('/api/violations/<number_plate>', methods=['DELETE'])
def delete_violation(number_plate):
    """Delete a violation and its associated image from Cloudinary."""
    try:
        violation = Violation.query.filter_by(number_plate=number_plate).first()
        
        if not violation:
            return jsonify({
                'success': False,
                'message': 'Violation not found'
            }), 404
        
        # Delete image from Cloudinary if it exists
        if violation.image_public_id:
            try:
                cloudinary.uploader.destroy(violation.image_public_id)
                print(f"[OK] Deleted image from Cloudinary: {violation.image_public_id}")
            except Exception as e:
                print(f"[WARNING] Error deleting image from Cloudinary: {e}")
        
        # Delete from database
        db.session.delete(violation)
        db.session.commit()
        
        return jsonify({
            'success': True,
            'message': 'Violation deleted successfully'
        }), 200
        
    except Exception as e:
        db.session.rollback()
        return jsonify({
            'success': False,
            'message': f'Error deleting violation: {str(e)}'
        }), 500

@app.route('/api/violations/stats', methods=['GET'])
def get_violations_stats():
    """Get violation statistics."""
    try:
        total_violations = Violation.query.count()
        active_violations = Violation.query.filter_by(status='active').count()
        resolved_violations = Violation.query.filter_by(status='resolved').count()
        dismissed_violations = Violation.query.filter_by(status='dismissed').count()
        
        # Recent violations (last 24 hours)
        from datetime import datetime, timedelta
        yesterday = datetime.utcnow() - timedelta(days=1)
        recent_violations_24h = Violation.query.filter(
            Violation.created_at >= yesterday
        ).count()
        
        # Violations by type
        violations_by_type = db.session.query(
            Violation.violation_type,
            db.func.count(Violation.violation_type)
        ).group_by(Violation.violation_type).all()
        
        return jsonify({
            'success': True,
            'stats': {
                'total_violations': total_violations,
                'active_violations': active_violations,
                'resolved_violations': resolved_violations,
                'dismissed_violations': dismissed_violations,
                'recent_violations_24h': recent_violations_24h,
                'violations_by_type': dict(violations_by_type)
            }
        }), 200
        
    except Exception as e:
        return jsonify({
            'success': False,
            'message': f'Error fetching stats: {str(e)}'
        }), 500

@app.route('/api/violations/export', methods=['GET'])
def export_violations():
    """Export all violations to CSV."""
    try:
        import csv
        import io
        
        violations = Violation.query.order_by(Violation.created_at.desc()).all()
        
        output = io.StringIO()
        writer = csv.writer(output)
        
        # Write header
        writer.writerow([
            'Number Plate', 'Violation Type', 'Description', 'Timestamp',
            'Confidence Score', 'Vehicle ID', 'Location', 'Camera ID', 'Status',
            'Created At', 'Updated At'
        ])
        
        # Write data
        for violation in violations:
            writer.writerow([
                violation.number_plate,
                violation.violation_type,
                violation.violation_description,
                violation.violation_timestamp.isoformat() if violation.violation_timestamp else '',
                violation.confidence_score,
                violation.vehicle_id,
                violation.location,
                violation.camera_id,
                violation.status,
                violation.created_at.isoformat() if violation.created_at else '',
                violation.updated_at.isoformat() if violation.updated_at else ''
            ])
        
        output.seek(0)
        
        from flask import Response
        return Response(
            output.getvalue(),
            mimetype='text/csv',
            headers={'Content-Disposition': 'attachment; filename=violations_export.csv'}
        )
        
    except Exception as e:
        return jsonify({
            'success': False,
            'message': f'Error exporting violations: {str(e)}'
        }), 500

# =============================
# VEHICLE OWNERS API ROUTES
# =============================

@app.route('/api/owners', methods=['POST'])
def create_owner():
    """Create a new vehicle owner record."""
    try:
        data = request.get_json()
        
        # Validate required fields
        required_fields = ['number_plate', 'owner_name', 'phone_number']
        for field in required_fields:
            if field not in data:
                return jsonify({
                    'success': False,
                    'message': f'Missing required field: {field}'
                }), 400
        
        # Check if owner already exists
        existing_owner = VehicleOwner.query.filter_by(number_plate=data['number_plate']).first()
        
        if existing_owner:
            return jsonify({
                'success': False,
                'message': 'Vehicle owner already exists for this number plate'
            }), 409
        
        # Create new owner
        owner = VehicleOwner(**data)
        db.session.add(owner)
        db.session.commit()
        
        return jsonify({
            'success': True,
            'message': 'Vehicle owner created successfully',
            'owner': owner.to_dict()
        }), 201
        
    except Exception as e:
        db.session.rollback()
        return jsonify({
            'success': False,
            'message': f'Error creating vehicle owner: {str(e)}'
        }), 500

@app.route('/api/owners', methods=['GET'])
def get_owners():
    """Get all vehicle owners with pagination."""
    try:
        page = request.args.get('page', 1, type=int)
        per_page = request.args.get('per_page', 20, type=int)
        search = request.args.get('search', '')
        
        query = VehicleOwner.query
        
        if search:
            query = query.filter(
                (VehicleOwner.number_plate.ilike(f'%{search}%')) |
                (VehicleOwner.owner_name.ilike(f'%{search}%')) |
                (VehicleOwner.phone_number.ilike(f'%{search}%'))
            )
        
        query = query.order_by(VehicleOwner.created_at.desc())
        
        pagination = query.paginate(
            page=page,
            per_page=per_page,
            error_out=False
        )
        
        owners = [owner.to_dict() for owner in pagination.items]
        
        return jsonify({
            'success': True,
            'owners': owners,
            'pagination': {
                'page': pagination.page,
                'pages': pagination.pages,
                'per_page': pagination.per_page,
                'total': pagination.total,
                'has_next': pagination.has_next,
                'has_prev': pagination.has_prev
            }
        }), 200
        
    except Exception as e:
        return jsonify({
            'success': False,
            'message': f'Error fetching vehicle owners: {str(e)}'
        }), 500

@app.route('/api/owners/<number_plate>', methods=['GET'])
def get_owner(number_plate):
    """Get a specific vehicle owner by number plate."""
    try:
        owner = VehicleOwner.query.filter_by(number_plate=number_plate).first()
        
        if not owner:
            return jsonify({
                'success': False,
                'message': 'Vehicle owner not found'
            }), 404
        
        return jsonify({
            'success': True,
            'owner': owner.to_dict()
        }), 200
        
    except Exception as e:
        return jsonify({
            'success': False,
            'message': f'Error fetching vehicle owner: {str(e)}'
        }), 500

@app.route('/api/owners/<number_plate>', methods=['PUT'])
def update_owner(number_plate):
    """Update a vehicle owner's information."""
    try:
        data = request.get_json()
        owner = VehicleOwner.query.filter_by(number_plate=number_plate).first()
        
        if not owner:
            return jsonify({
                'success': False,
                'message': 'Vehicle owner not found'
            }), 404
        
        # Update fields
        for key, value in data.items():
            if hasattr(owner, key) and key != 'number_plate':  # Don't allow changing number plate
                setattr(owner, key, value)
        
        owner.updated_at = datetime.utcnow()
        db.session.commit()
        
        return jsonify({
            'success': True,
            'message': 'Vehicle owner updated successfully',
            'owner': owner.to_dict()
        }), 200
        
    except Exception as e:
        db.session.rollback()
        return jsonify({
            'success': False,
            'message': f'Error updating vehicle owner: {str(e)}'
        }), 500

@app.route('/api/owners/<number_plate>', methods=['DELETE'])
def delete_owner(number_plate):
    """Delete a vehicle owner."""
    try:
        owner = VehicleOwner.query.filter_by(number_plate=number_plate).first()
        
        if not owner:
            return jsonify({
                'success': False,
                'message': 'Vehicle owner not found'
            }), 404
        
        db.session.delete(owner)
        db.session.commit()
        
        return jsonify({
            'success': True,
            'message': 'Vehicle owner deleted successfully'
        }), 200
        
    except Exception as e:
        db.session.rollback()
        return jsonify({
            'success': False,
            'message': f'Error deleting vehicle owner: {str(e)}'
        }), 500

# =============================
# CHALLANS API ROUTES
# =============================

@app.route('/api/challans', methods=['GET'])
def get_challans():
    """Get all challans with pagination and filtering."""
    try:
        page = request.args.get('page', 1, type=int)
        per_page = request.args.get('per_page', 20, type=int)
        status = request.args.get('status', '')
        search = request.args.get('search', '')
        
        query = Challan.query
        
        if status:
            query = query.filter(Challan.status == status)
        
        if search:
            query = query.filter(
                (Challan.number_plate.ilike(f'%{search}%')) |
                (Challan.owner_name.ilike(f'%{search}%'))
            )
        
        query = query.order_by(Challan.created_at.desc())
        
        pagination = query.paginate(
            page=page,
            per_page=per_page,
            error_out=False
        )
        
        challans = [challan.to_dict() for challan in pagination.items]
        
        return jsonify({
            'success': True,
            'challans': challans,
            'pagination': {
                'page': pagination.page,
                'pages': pagination.pages,
                'per_page': pagination.per_page,
                'total': pagination.total,
                'has_next': pagination.has_next,
                'has_prev': pagination.has_prev
            }
        }), 200
        
    except Exception as e:
        return jsonify({
            'success': False,
            'message': f'Error fetching challans: {str(e)}'
        }), 500

@app.route('/api/challans/<int:challan_id>', methods=['GET'])
def get_challan(challan_id):
    """Get a specific challan by ID."""
    try:
        challan = Challan.query.get(challan_id)
        
        if not challan:
            return jsonify({
                'success': False,
                'message': 'Challan not found'
            }), 404
        
        return jsonify({
            'success': True,
            'challan': challan.to_dict()
        }), 200
        
    except Exception as e:
        return jsonify({
            'success': False,
            'message': f'Error fetching challan: {str(e)}'
        }), 500

@app.route('/api/challans/<int:challan_id>/status', methods=['PUT'])
def update_challan_status(challan_id):
    """Update challan status (sent, paid, cancelled)."""
    try:
        data = request.get_json()
        challan = Challan.query.get(challan_id)
        
        if not challan:
            return jsonify({
                'success': False,
                'message': 'Challan not found'
            }), 404
        
        new_status = data.get('status')
        if not new_status:
            return jsonify({
                'success': False,
                'message': 'Status is required'
            }), 400
        
        challan.status = new_status
        
        # Update timestamps based on status
        if new_status == 'sent' and not challan.sent_at:
            challan.sent_at = datetime.utcnow()
        elif new_status == 'paid' and not challan.paid_at:
            challan.paid_at = datetime.utcnow()
        
        challan.updated_at = datetime.utcnow()
        db.session.commit()
        
        return jsonify({
            'success': True,
            'message': 'Challan status updated successfully',
            'challan': challan.to_dict()
        }), 200
        
    except Exception as e:
        db.session.rollback()
        return jsonify({
            'success': False,
            'message': f'Error updating challan status: {str(e)}'
        }), 500

@app.route('/api/challans/stats', methods=['GET'])
def get_challan_stats():
    """Get challan statistics."""
    try:
        total_challans = Challan.query.count()
        pending_challans = Challan.query.filter_by(status='pending').count()
        sent_challans = Challan.query.filter_by(status='sent').count()
        paid_challans = Challan.query.filter_by(status='paid').count()
        cancelled_challans = Challan.query.filter_by(status='cancelled').count()
        
        # Calculate total fine amounts
        total_fine_amount = db.session.query(db.func.sum(Challan.fine_amount)).scalar() or 0
        paid_fine_amount = db.session.query(db.func.sum(Challan.fine_amount)).filter(
            Challan.status == 'paid'
        ).scalar() or 0
        pending_fine_amount = db.session.query(db.func.sum(Challan.fine_amount)).filter(
            Challan.status.in_(['pending', 'sent'])
        ).scalar() or 0
        
        return jsonify({
            'success': True,
            'stats': {
                'total_challans': total_challans,
                'pending_challans': pending_challans,
                'sent_challans': sent_challans,
                'paid_challans': paid_challans,
                'cancelled_challans': cancelled_challans,
                'total_fine_amount': float(total_fine_amount),
                'paid_fine_amount': float(paid_fine_amount),
                'pending_fine_amount': float(pending_fine_amount)
            }
        }), 200
        
    except Exception as e:
        return jsonify({
            'success': False,
            'message': f'Error fetching challan stats: {str(e)}'
        }), 500

@app.route('/api/health', methods=['GET'])
def health_check():
    """Health check endpoint."""
    return jsonify({
        'success': True,
        'message': 'Violations API is running',
        'timestamp': datetime.utcnow().isoformat()
    }), 200

# =============================
# IMAGE SERVING ENDPOINTS
# =============================

@app.route('/api/cropped_images', methods=['GET'])
def list_cropped_images():
    """List all cropped vehicle images."""
    try:
        if os.path.exists(CROPPED_IMAGES_DIR):
            files = [f for f in os.listdir(CROPPED_IMAGES_DIR) 
                    if f.lower().endswith('.jpg') and 'vehicle_' in f]
            files.sort(key=lambda x: os.path.getmtime(os.path.join(CROPPED_IMAGES_DIR, x)), reverse=True)
            return jsonify({
                'success': True,
                'files': files,
                'count': len(files)
            })
        else:
            return jsonify({
                'success': True,
                'files': [],
                'count': 0
            })
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

@app.route('/api/cropped_images/<filename>', methods=['GET'])
def serve_cropped_image(filename):
    """Serve a specific cropped vehicle image."""
    try:
        image_path = os.path.join(CROPPED_IMAGES_DIR, filename)
        if os.path.exists(image_path):
            return send_file(image_path, mimetype='image/jpeg')
        else:
            return jsonify({
                'success': False,
                'message': 'Image not found'
            }), 404
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

@app.route('/api/violations/images', methods=['GET'])
def list_violation_images():
    """List all violation images."""
    try:
        if os.path.exists(VIOLATIONS_DIR):
            files = [f for f in os.listdir(VIOLATIONS_DIR) 
                    if f.lower().endswith('.jpg') and 'violation_' in f]
            files.sort(key=lambda x: os.path.getmtime(os.path.join(VIOLATIONS_DIR, x)), reverse=True)
            return jsonify({
                'success': True,
                'files': files,
                'count': len(files)
            })
        else:
            return jsonify({
                'success': True,
                'files': [],
                'count': 0
            })
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

@app.route('/api/violations/images/<filename>', methods=['GET'])
def serve_violation_image(filename):
    """Serve a specific violation image."""
    try:
        image_path = os.path.join(VIOLATIONS_DIR, filename)
        if os.path.exists(image_path):
            return send_file(image_path, mimetype='image/jpeg')
        else:
            return jsonify({
                'success': False,
                'message': 'Image not found'
            }), 404
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

@app.route('/api/helmet_pipeline/status', methods=['GET'])
def helmet_pipeline_status():
    """Get helmet detection pipeline status."""
    global helmet_pipeline
    
    if helmet_pipeline:
        cropped_count = len([f for f in os.listdir(CROPPED_IMAGES_DIR) 
                            if f.lower().endswith('.jpg')]) if os.path.exists(CROPPED_IMAGES_DIR) else 0
        violation_count = len([f for f in os.listdir(VIOLATIONS_DIR) 
                              if f.lower().endswith('.jpg')]) if os.path.exists(VIOLATIONS_DIR) else 0
        
        return jsonify({
            'success': True,
            'is_running': helmet_pipeline.is_running,
            'processed_files': len(helmet_pipeline.processed_files),
            'cropped_images': cropped_count,
            'violations_detected': violation_count,
            'cropped_dir': CROPPED_IMAGES_DIR,
            'violations_dir': VIOLATIONS_DIR
        })
    else:
        return jsonify({
            'success': False,
            'message': 'Helmet pipeline not initialized'
        }), 500

# =============================
# DATABASE INITIALIZATION
# =============================
def init_db():
    """Initialize the database."""
    with app.app_context():
        db.create_all()
        print("[OK] Database tables created successfully")

def start_helmet_pipeline():
    """Start helmet detection pipeline in background thread."""
    global helmet_pipeline
    helmet_pipeline = HelmetDetectionPipeline()
    helmet_pipeline.run()

if __name__ == '__main__':
    # Initialize database
    init_db()
    
    # Start helmet detection pipeline in background thread
    print("[SEARCH] Initializing Helmet Detection Pipeline...")
    pipeline_thread = threading.Thread(target=start_helmet_pipeline, daemon=True)
    pipeline_thread.start()
    print("[OK] Helmet Detection Pipeline started in background")
    
    # Run the app
    port = int(os.getenv('VIOLATIONS_API_PORT', 5001))
    print(f"[START] Starting Violations API on port {port}")
    app.run(host='0.0.0.0', port=port, debug=True)
