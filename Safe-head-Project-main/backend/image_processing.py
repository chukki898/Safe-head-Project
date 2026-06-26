"""
Image Processing Pipeline - OCR and Violation Logging
Monitors violations directory, performs OCR, saves to database, sends SMS notifications
"""

import os
import re
import time
import json
from datetime import datetime
from PIL import Image
import google.generativeai as genai
from dotenv import load_dotenv
import requests
import threading

# Load environment variables
load_dotenv()

# =============================
# CONFIGURATION
# =============================
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
VIOLATIONS_DIR = os.path.join(SCRIPT_DIR, "violations")
PROCESSED_DIR = os.path.join(SCRIPT_DIR, "processed_violations")
RESULTS_DIR = os.path.join(SCRIPT_DIR, "ocr_results")

# OCR Model Configuration
GEMINI_API_KEY = os.getenv('GEMINI_API_KEY', '')
if GEMINI_API_KEY:
    genai.configure(api_key=GEMINI_API_KEY)
    print("[OK] OCR model configured successfully")
else:
    print("[WARNING] OCR API key not found. Set GEMINI_API_KEY in .env file")

# API Configuration
VIOLATIONS_API_URL = os.getenv('VIOLATIONS_API_URL', 'http://localhost:5001')

# SMS Configuration (Twilio or similar)
SMS_ENABLED = os.getenv('SMS_ENABLED', 'False').lower() == 'true'
SMS_API_KEY = os.getenv('SMS_API_KEY', '')
SMS_API_URL = os.getenv('SMS_API_URL', '')

# Cloudinary Configuration
CLOUDINARY_CLOUD_NAME = os.getenv('CLOUDINARY_CLOUD_NAME', '')
CLOUDINARY_API_KEY = os.getenv('CLOUDINARY_API_KEY', '')
CLOUDINARY_API_SECRET = os.getenv('CLOUDINARY_API_SECRET', '')

# Create directories
os.makedirs(VIOLATIONS_DIR, exist_ok=True)
os.makedirs(PROCESSED_DIR, exist_ok=True)
os.makedirs(RESULTS_DIR, exist_ok=True)

# Enhanced prompt for number plate reading
PLATE_READING_PROMPT = """
Look at this image and extract ONLY the number plate text.

CRITICAL REQUIREMENTS:
1. The number plate must be COMPLETELY VISIBLE in the image
2. The number plate must follow this exact Indian format:
   - 2 alphabets + 2 digits + 1 or 2 alphabets + 3 or 4 digits
   - Example: MH12AB1234 or KA01CD567

3. The number plate may be in one line or two lines
4. If it's a two-line number plate, combine both lines into a single line of text

VALIDATION RULES:
- If the number plate is partially hidden, cut off, or obscured, return "incomplete_plate"
- If the number plate is too blurry or unclear to read accurately, return "unreadable"
- If the number plate does not match the Indian format (2 letters + 2 digits + 1-2 letters + 3-4 digits), return "invalid_format"
- If no number plate is visible in the image, return "no_plate_visible"
- If the number plate is too small or low resolution to read clearly, return "low_quality"

ONLY return the complete, clearly visible number plate text if it meets ALL requirements above.
Do not guess or make up number plate text.
Do not include any other information or analysis.
Do not read Number plates of Vehicle other than Scooter or Bike.
"""

# Number plate validation settings
MIN_PLATE_LENGTH = 8
MAX_PLATE_LENGTH = 10

# =============================
# HELPER FUNCTIONS
# =============================

def normalize_plate_text(plate_text):
    """Normalize number plate text by removing dashes, spaces, newlines, and converting to uppercase."""
    if not plate_text or plate_text.lower() in ['unreadable', 'error', 'gemini_not_configured', 'incomplete_plate', 'no_plate_visible', 'low_quality', 'invalid_format']:
        return None
    
    # Remove dashes, spaces, newlines, and convert to uppercase
    normalized = plate_text.replace('-', '').replace(' ', '').replace('\n', '').replace('\r', '').upper()
    return normalized

def is_valid_plate(plate_text):
    """Check if the plate text is valid and follows Indian number plate format."""
    normalized = normalize_plate_text(plate_text)
    
    if not normalized:
        return False
    
    # Check for invalid responses from OCR
    if normalized.upper() in ['UNREADABLE', 'INVALID_FORMAT', 'ERROR', 'OCR_NOT_CONFIGURED', 'INCOMPLETE_PLATE', 'NO_PLATE_VISIBLE', 'LOW_QUALITY']:
        return False
    
    # Check length (Indian plates are typically 8-10 characters)
    if len(normalized) < MIN_PLATE_LENGTH or len(normalized) > MAX_PLATE_LENGTH:
        return False
    
    # Check Indian number plate format: 2 letters + 2 digits + 1-2 letters + 3-4 digits
    pattern = r'^[A-Z]{2}[0-9]{2}[A-Z]{1,2}[0-9]{3,4}$'
    
    if not re.match(pattern, normalized):
        return False
    
    return True

def read_number_plate_with_ocr(image_path):
    """Read number plate using OCR model."""
    if not GEMINI_API_KEY:
        return "ocr_not_configured"
    
    # Try different model names in order of preference
    model_names = [
        'gemini-2.0-flash',
        'gemini-2.0-flash-001',
        'gemini-2.5-flash',
        'gemini-2.0-pro-exp',
        'gemini-2.5-pro',
        'gemini-1.5-flash',
        'gemini-1.5-pro',
        'gemini-pro'
    ]
    
    for model_name in model_names:
        try:
            print(f"[OCR] Trying OCR model: {model_name}")
            
            # Load the image
            img = Image.open(image_path)
            
            # Initialize OCR model
            model = genai.GenerativeModel(model_name)
            
            # Analyze the image
            response = model.generate_content([PLATE_READING_PROMPT, img])
            
            # Get the response text
            plate_text = response.text.strip()
            
            print(f"[OK] Successfully used model: {model_name}")
            
            # Clean up the response
            plate_text_lower = plate_text.lower().strip()
            
            # Check for specific error responses
            if any(error in plate_text_lower for error in ['unreadable', 'incomplete_plate', 'no_plate_visible', 'low_quality', 'invalid_format']):
                return plate_text_lower
            
            # Remove any extra text and return just the plate
            lines = plate_text.split('\n')
            for line in lines:
                line = line.strip()
                if line and len(line) > 3:
                    return line
            
            return "unreadable"
            
        except Exception as e:
            print(f"[WARNING] Model {model_name} failed: {e}")
            continue
    
    # If all models failed
    print(f"[ERROR] All OCR models failed for {image_path}")
    return "error"

def upload_to_cloudinary(image_path, public_id):
    """Upload image to Cloudinary and return URL and public_id."""
    if not all([CLOUDINARY_CLOUD_NAME, CLOUDINARY_API_KEY, CLOUDINARY_API_SECRET]):
        print("[WARNING] Cloudinary credentials not configured")
        return None
    
    try:
        import cloudinary
        import cloudinary.uploader
        
        # Configure Cloudinary
        cloudinary.config(
            cloud_name=CLOUDINARY_CLOUD_NAME,
            api_key=CLOUDINARY_API_KEY,
            api_secret=CLOUDINARY_API_SECRET
        )
        
        print(f"[CLOUD] Uploading image to Cloudinary: {image_path}")
        
        # Upload image
        result = cloudinary.uploader.upload(
            image_path,
            folder="violations",
            public_id=public_id,
            resource_type="image"
        )
        
        print(f"[OK] Upload successful! URL: {result.get('url')}")
        
        return {
            'url': result.get('url'),
            'public_id': result.get('public_id')
        }
        
    except Exception as e:
        print(f"[ERROR] Error uploading to Cloudinary: {e}")
        return None

def save_violation_to_database(violation_data):
    """Save violation data to the violations database via API."""
    try:
        print(f"[API] Sending violation data to API: {VIOLATIONS_API_URL}/api/violations")
        print(f"[DATA] Data: {violation_data['number_plate']} - No helmets: {violation_data.get('no_helmet_count', 1)}")
        
        response = requests.post(
            f"{VIOLATIONS_API_URL}/api/violations",
            json=violation_data,
            timeout=10
        )
        
        print(f"[API] API Response: {response.status_code}")
        
        if response.status_code in [200, 201]:
            result = response.json()
            print(f"[OK] Violation saved to database: {violation_data['number_plate']}")
            return result
        else:
            print(f"[ERROR] Failed to save violation: {response.status_code} - {response.text}")
            return None
            
    except Exception as e:
        print(f"[ERROR] Error saving to database: {e}")
        return None

def get_vehicle_owner(number_plate):
    """Get vehicle owner information from database."""
    try:
        response = requests.get(
            f"{VIOLATIONS_API_URL}/api/owners/{number_plate}",
            timeout=10
        )
        
        if response.status_code == 200:
            result = response.json()
            if result.get('success'):
                return result.get('owner')
        
        return None
        
    except Exception as e:
        print(f"[ERROR] Error fetching owner: {e}")
        return None

def send_sms_notification(phone_number, message):
    """Send SMS notification to vehicle owner."""
    if not SMS_ENABLED or not SMS_API_KEY or not SMS_API_URL:
        print("[WARNING] SMS notifications not configured")
        return False
    
    try:
        print(f"[SMS] Sending SMS to {phone_number}")
        
        # This is a generic template - adjust based on your SMS provider
        response = requests.post(
            SMS_API_URL,
            headers={
                'Authorization': f'Bearer {SMS_API_KEY}',
                'Content-Type': 'application/json'
            },
            json={
                'to': phone_number,
                'message': message
            },
            timeout=10
        )
        
        if response.status_code in [200, 201]:
            print(f"[OK] SMS sent successfully to {phone_number}")
            return True
        else:
            print(f"[ERROR] Failed to send SMS: {response.status_code}")
            return False
            
    except Exception as e:
        print(f"[ERROR] Error sending SMS: {e}")
        return False

def extract_no_helmet_count(filename):
    """Extract no helmet count from filename."""
    try:
        # Look for pattern like _nohelmets2 or _nohelmets1
        match = re.search(r'_nohelmets(\d+)', filename)
        if match:
            return int(match.group(1))
        return 1
    except:
        return 1

def extract_vehicle_id(filename):
    """Extract vehicle ID from filename."""
    try:
        # Look for pattern like ID123
        match = re.search(r'ID(\d+)', filename)
        if match:
            return match.group(1)
        return "Unknown"
    except:
        return "Unknown"

# =============================
# IMAGE PROCESSING PIPELINE
# =============================
class ViolationProcessingPipeline:
    def __init__(self):
        """Initialize the violation processing pipeline."""
        self.is_running = False
        self.processed_files = set()
        self.seen_plates = set()  # Track plates to avoid duplicates
        self.results = []
        self.poll_interval = 2.0  # Check every 2 seconds
        
        print("[SEARCH] Violation Processing Pipeline initialized")
    
    def check_for_new_files(self):
        """Check for new violation images in the directory."""
        if not os.path.exists(VIOLATIONS_DIR):
            return []
        
        current_files = set()
        for filename in os.listdir(VIOLATIONS_DIR):
            if filename.lower().endswith('.jpg') and 'violation_' in filename:
                current_files.add(filename)
        
        # Find new files
        new_files = current_files - self.processed_files
        return list(new_files)
    
    def process_violation_image(self, filename):
        """Process a single violation image."""
        try:
            print(f"[PROCESS] Processing violation image: {filename}")
            
            image_path = os.path.join(VIOLATIONS_DIR, filename)
            
            if not os.path.exists(image_path):
                print(f"[WARNING] Image not found: {image_path}")
                return
            
            # Extract metadata from filename
            no_helmet_count = extract_no_helmet_count(filename)
            vehicle_id = extract_vehicle_id(filename)
            
            print(f"[DATA] No helmet count: {no_helmet_count}, Vehicle ID: {vehicle_id}")
            
            # Read number plate with OCR
            print(f"[OCR] Reading number plate with OCR...")
            plate_text = read_number_plate_with_ocr(image_path)
            print(f"[PLATE] Raw plate text: {plate_text}")
            
            # Validate and normalize plate text
            normalized_plate = normalize_plate_text(plate_text)
            
            if not is_valid_plate(plate_text):
                print(f"[ERROR] Invalid plate: '{plate_text}' (normalized: '{normalized_plate}') - Skipping")
                self.processed_files.add(filename)
                return
            
            # Check for duplicates
            if normalized_plate in self.seen_plates:
                print(f"[PROCESS] Duplicate plate detected: '{normalized_plate}' - Skipping")
                self.processed_files.add(filename)
                return
            
            # Add to seen plates
            self.seen_plates.add(normalized_plate)
            
            print(f"[OK] Valid plate detected: '{plate_text}' (normalized: '{normalized_plate}')")
            
            # Upload to Cloudinary
            public_id = f"violation_{int(time.time())}_{vehicle_id}"
            print(f"[CLOUD] Uploading to Cloudinary with public_id: {public_id}")
            cloudinary_result = upload_to_cloudinary(image_path, public_id)
            
            if not cloudinary_result:
                print(f"[WARNING] Failed to upload to Cloudinary")
                self.processed_files.add(filename)
                return
            
            print(f"[OK] Cloudinary upload successful: {cloudinary_result['url']}")
            
            # Prepare violation data
            violation_data = {
                'number_plate': normalized_plate,
                'violation_type': 'no_helmet',
                'violation_description': f'Helmet violation detected - {no_helmet_count} person(s) without helmet',
                'image_url': cloudinary_result['url'],
                'image_public_id': cloudinary_result['public_id'],
                'violation_timestamp': datetime.now().isoformat(),
                'confidence_score': 0.9,
                'vehicle_id': vehicle_id,
                'crop_filename': filename,
                'no_helmet_count': no_helmet_count,
                'location': 'Unknown',
                'camera_id': 'Unknown',
                'status': 'active'
            }
            
            # Save to database
            print(f"[SAVE] Saving violation to database...")
            db_result = save_violation_to_database(violation_data)
            
            if db_result:
                print(f"[OK] Violation saved successfully!")
                
                # Check if challan was generated
                if db_result.get('challan_generated'):
                    challan = db_result.get('challan')
                    fine_amount = challan.get('fine_amount', 0)
                    
                    print(f"[MONEY] Challan generated: ID={challan.get('challan_id')}, Fine=Rs{fine_amount}")
                    
                    # Get vehicle owner for SMS notification
                    owner = get_vehicle_owner(normalized_plate)
                    
                    if owner and owner.get('phone_number'):
                        # Send SMS notification
                        sms_message = f"""
SafeHead Traffic Violation Alert

Plate: {normalized_plate}
Violation: No Helmet ({no_helmet_count} person(s))
Fine: Rs{fine_amount}
Image: {cloudinary_result['url']}

Please pay your challan to avoid penalties.
                        """.strip()
                        
                        send_sms_notification(owner['phone_number'], sms_message)
                    else:
                        print(f"[WARNING] No owner found for plate {normalized_plate}")
                else:
                    print(f"[INFO] No challan generated: {db_result.get('challan_message', 'Unknown reason')}")
            
            # Save result to JSON
            result = {
                'original_file': filename,
                'vehicle_id': vehicle_id,
                'no_helmet_count': no_helmet_count,
                'plate_text': plate_text,
                'normalized_plate': normalized_plate,
                'timestamp': time.time(),
                'processed_at': time.strftime('%Y-%m-%d %H:%M:%S'),
                'cloudinary_url': cloudinary_result['url'] if cloudinary_result else None,
                'database_saved': db_result is not None
            }
            
            result_filename = filename.replace('.jpg', '_ocr_result.json')
            result_path = os.path.join(RESULTS_DIR, result_filename)
            with open(result_path, 'w') as f:
                json.dump(result, f, indent=2)
            
            self.results.append(result)
            
            # Keep only last 1000 results
            if len(self.results) > 1000:
                self.results = self.results[-1000:]
            
            # Mark file as processed
            self.processed_files.add(filename)
            
            # Move to processed directory
            processed_path = os.path.join(PROCESSED_DIR, filename)
            os.rename(image_path, processed_path)
            print(f"[FILE] Moved to processed: {filename}")
            
            print(f"[OK] Processing complete: {filename}")
            
        except Exception as e:
            print(f"[ERROR] Error processing {filename}: {e}")
            self.processed_files.add(filename)
    
    def run(self):
        """Main processing loop."""
        print("[START] Starting Violation Processing Pipeline...")
        print(f"[DIR] Monitoring: {VIOLATIONS_DIR}")
        print(f"[DIR] Processed: {PROCESSED_DIR}")
        print(f"[DIR] Results: {RESULTS_DIR}")
        print(f"[TIME] Poll interval: {self.poll_interval}s")
        
        self.is_running = True
        
        # Process any existing images
        existing_files = self.check_for_new_files()
        if existing_files:
            print(f"[LIST] Found {len(existing_files)} existing images to process...")
            for filename in existing_files:
                time.sleep(0.5)  # Wait for file to be fully written
                self.process_violation_image(filename)
        
        # Main loop
        while self.is_running:
            try:
                # Check for new files
                new_files = self.check_for_new_files()
                
                if new_files:
                    print(f"[LIST] Found {len(new_files)} new files to process")
                    for filename in new_files:
                        # Wait for file to be fully written
                        time.sleep(0.5)
                        self.process_violation_image(filename)
                
                # Sleep before next check
                time.sleep(self.poll_interval)
                
            except Exception as e:
                print(f"[ERROR] Error in processing loop: {e}")
                time.sleep(self.poll_interval)
    
    def stop(self):
        """Stop the pipeline."""
        print("[STOP] Stopping Violation Processing Pipeline...")
        self.is_running = False

# =============================
# MAIN EXECUTION
# =============================
def main():
    """Main function to run the violation processing pipeline."""
    pipeline = ViolationProcessingPipeline()
    
    try:
        # Start the pipeline
        pipeline.run()
            
    except KeyboardInterrupt:
        print("\n[STOP] Received interrupt signal...")
        pipeline.stop()
        print("[BYE] Pipeline stopped. Goodbye!")

if __name__ == "__main__":
    main()

