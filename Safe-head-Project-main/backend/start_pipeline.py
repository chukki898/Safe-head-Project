"""
SafeHead Pipeline Orchestrator
Manages and coordinates all backend services:
- app.py: Vehicle detection and cropping
- violations_api.py: Helmet detection and database API
- image_processing.py: OCR and violation logging with SMS
"""

import subprocess
import sys
import time
import signal
import threading
from datetime import datetime
import os
from collections import deque

# Color codes for terminal output
class Colors:
    HEADER = '\033[95m'
    OKBLUE = '\033[94m'
    OKCYAN = '\033[96m'
    OKGREEN = '\033[92m'
    WARNING = '\033[93m'
    FAIL = '\033[91m'
    ENDC = '\033[0m'
    BOLD = '\033[1m'
    UNDERLINE = '\033[4m'

# Service configuration
SERVICES = {
    'app': {
        'name': 'Vehicle Detection',
        'script': 'app.py',
        'color': Colors.OKGREEN,
        'port': 5000,
        'description': 'Video processing and vehicle cropping',
        'restart_delay': 5
    },
    'violations_api': {
        'name': 'Helmet Detection API',
        'script': 'violations_api.py',
        'color': Colors.OKCYAN,
        'port': 5001,
        'description': 'Helmet detection and database API',
        'restart_delay': 5
    },
    'image_processing': {
        'name': 'OCR Processing',
        'script': 'image_processing.py',
        'color': Colors.WARNING,
        'port': None,
        'description': 'OCR and violation logging with SMS',
        'restart_delay': 5
    }
}

class ServiceManager:
    def __init__(self):
        """Initialize the service manager."""
        self.services = {}
        self.is_running = False
        self.restart_count = {key: 0 for key in SERVICES.keys()}
        self.max_restarts = 5  # Max restarts per service before giving up
        self.log_queues = {key: deque(maxlen=100) for key in SERVICES.keys()}
        
    def get_timestamp(self):
        """Get formatted timestamp."""
        return datetime.now().strftime('%H:%M:%S')
    
    def log(self, service_key, message, color=None):
        """Log a message with service tag and timestamp."""
        if color is None:
            color = SERVICES[service_key]['color']
        
        timestamp = self.get_timestamp()
        service_name = SERVICES[service_key]['name']
        log_line = f"{color}[{timestamp}] [{service_name}]{Colors.ENDC} {message}"
        
        print(log_line)
        self.log_queues[service_key].append(log_line)
    
    def log_system(self, message, color=Colors.BOLD):
        """Log a system message."""
        timestamp = self.get_timestamp()
        print(f"{color}[{timestamp}] [SYSTEM]{Colors.ENDC} {message}")
    
    def start_service(self, service_key):
        """Start a single service."""
        config = SERVICES[service_key]
        script_path = os.path.join(os.path.dirname(__file__), config['script'])
        
        if not os.path.exists(script_path):
            self.log(service_key, f"[ERROR] Script not found: {script_path}", Colors.FAIL)
            return None
        
        try:
            self.log(service_key, f"[START] Starting {config['description']}...")
            
            # Start the process
            process = subprocess.Popen(
                [sys.executable, script_path],
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                universal_newlines=True,
                bufsize=1,
                cwd=os.path.dirname(__file__)
            )
            
            self.log(service_key, f"[OK] Started (PID: {process.pid})")
            
            if config['port']:
                self.log(service_key, f"[API] Listening on port {config['port']}")
            
            return process
            
        except Exception as e:
            self.log(service_key, f"[ERROR] Failed to start: {e}", Colors.FAIL)
            return None
    
    def monitor_service(self, service_key, process):
        """Monitor a service and handle output."""
        config = SERVICES[service_key]
        
        try:
            # Read output line by line
            for line in process.stdout:
                if not self.is_running:
                    break
                
                line = line.rstrip()
                if line:
                    self.log(service_key, line)
            
            # Process has ended
            return_code = process.wait()
            
            if self.is_running:
                self.log(service_key, f"[WARNING] Process exited with code {return_code}", Colors.WARNING)
                
                # Check if we should restart
                if self.restart_count[service_key] < self.max_restarts:
                    self.restart_count[service_key] += 1
                    self.log(service_key, 
                            f"[PROCESS] Auto-restarting ({self.restart_count[service_key]}/{self.max_restarts})...", 
                            Colors.WARNING)
                    
                    time.sleep(config['restart_delay'])
                    
                    # Restart the service
                    new_process = self.start_service(service_key)
                    if new_process:
                        self.services[service_key] = new_process
                        self.monitor_service(service_key, new_process)
                else:
                    self.log(service_key, 
                            f"[ERROR] Max restarts reached. Service stopped.", 
                            Colors.FAIL)
                    
        except Exception as e:
            if self.is_running:
                self.log(service_key, f"[ERROR] Monitor error: {e}", Colors.FAIL)
    
    def start_all_services(self):
        """Start all services."""
        self.log_system("[START] Starting SafeHead Backend Pipeline...")
        self.log_system("=" * 60)
        
        self.is_running = True
        threads = []
        
        # Start each service
        for service_key, config in SERVICES.items():
            self.log_system(f"Initializing {config['name']}...")
            
            process = self.start_service(service_key)
            if process:
                self.services[service_key] = process
                
                # Start monitoring thread
                thread = threading.Thread(
                    target=self.monitor_service,
                    args=(service_key, process),
                    daemon=True
                )
                thread.start()
                threads.append(thread)
                
                # Small delay between service starts
                time.sleep(2)
            else:
                self.log_system(f"[ERROR] Failed to start {config['name']}", Colors.FAIL)
        
        self.log_system("=" * 60)
        self.log_system(f"[OK] {len(self.services)} services started successfully")
        self.log_system("[DATA] Dashboard URLs:")
        self.log_system("   • Vehicle Detection: http://localhost:5000/status")
        self.log_system("   • Violations API: http://localhost:5001/api/health")
        self.log_system("=" * 60)
        self.log_system("Press CTRL+C to stop all services")
        
        return threads
    
    def stop_all_services(self):
        """Stop all services gracefully."""
        self.log_system("[STOP] Stopping all services...")
        self.is_running = False
        
        for service_key, process in self.services.items():
            try:
                config = SERVICES[service_key]
                self.log(service_key, "Stopping...")
                
                # Send termination signal
                process.terminate()
                
                # Wait for graceful shutdown (max 5 seconds)
                try:
                    process.wait(timeout=5)
                    self.log(service_key, "[OK] Stopped gracefully")
                except subprocess.TimeoutExpired:
                    # Force kill if not stopped
                    self.log(service_key, "[WARNING] Force killing...", Colors.WARNING)
                    process.kill()
                    process.wait()
                    self.log(service_key, "[OK] Stopped (forced)")
                    
            except Exception as e:
                self.log(service_key, f"[ERROR] Error stopping: {e}", Colors.FAIL)
        
        self.log_system("[OK] All services stopped")
    
    def check_service_health(self, service_key):
        """Check if a service is running."""
        if service_key not in self.services:
            return False
        
        process = self.services[service_key]
        return process.poll() is None
    
    def get_status(self):
        """Get status of all services."""
        status = {}
        for service_key in SERVICES.keys():
            is_running = self.check_service_health(service_key)
            restart_count = self.restart_count[service_key]
            
            status[service_key] = {
                'running': is_running,
                'restarts': restart_count,
                'pid': self.services[service_key].pid if service_key in self.services else None
            }
        
        return status

def signal_handler(signum, frame):
    """Handle interrupt signals."""
    print()  # New line after ^C
    manager.log_system("Received interrupt signal", Colors.WARNING)
    manager.stop_all_services()
    sys.exit(0)

def print_banner():
    """Print startup banner."""
    banner = f"""
{Colors.HEADER}{Colors.BOLD}
+==========================================================+
|                                                          |
|             SafeHead Backend Pipeline v1.0              |
|                                                          |
|  Automated Video Processing & Violation Detection       |
|                                                          |
+==========================================================+
{Colors.ENDC}

{Colors.OKBLUE}Services:{Colors.ENDC}
  1. {Colors.OKGREEN}Vehicle Detection{Colors.ENDC}       - Video processing and cropping
  2. {Colors.OKCYAN}Helmet Detection API{Colors.ENDC}     - Violations and database
  3. {Colors.WARNING}OCR Processing{Colors.ENDC}          - License plate recognition & SMS

{Colors.OKBLUE}Features:{Colors.ENDC}
  • Parallel service execution
  • Automatic crash recovery
  • Live log streaming
  • Graceful shutdown handling

"""
    print(banner)

def main():
    """Main function to orchestrate all services."""
    global manager
    
    # Print banner
    print_banner()
    
    # Initialize manager
    manager = ServiceManager()
    
    # Register signal handlers
    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)
    
    # Start all services
    threads = manager.start_all_services()
    
    try:
        # Keep main thread alive
        while manager.is_running:
            time.sleep(1)
            
            # Optional: Periodic health check
            # You can add periodic status updates here
            
    except KeyboardInterrupt:
        pass
    finally:
        manager.stop_all_services()

if __name__ == "__main__":
    main()

