import os
import sys
import queue
import threading
import uuid
import time
import random
import urllib.request
import json
from flask import Flask, request, jsonify

# Ensure local imports work correctly
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from crawler import run_crawler
from parser import parse_linkedin_experience, get_recent_job_details, extract_name_from_html, evaluate_monitoring_qualification

# Load environment variables from local .env file
def load_env_file(filepath=".env"):
    """Load environment variables from a local .env file if it exists."""
    if os.path.exists(filepath):
        print(f"\n[Environment] Loading variables from: {os.path.abspath(filepath)}")
        with open(filepath, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    key, val = line.split("=", 1)
                    os.environ[key.strip()] = val.strip()
        print(f"[Environment] MAKE_WEBHOOK_URL is set to: {os.environ.get('MAKE_WEBHOOK_URL')}")
    else:
        print("\n[Environment] WARNING: No .env file found in workspace. MAKE_WEBHOOK_URL must be set in your OS environment.")

load_env_file()

app = Flask(__name__)

# Thread-safe FIFO job queue
job_queue = queue.Queue()

class Job:
    """Tracking container for queue requests."""
    def __init__(self, target):
        self.id = str(uuid.uuid4())
        self.target = target
        self.event = threading.Event()  # Used to sync block Flask route for synchronous requests
        self.response = None
        self.status_code = 200
        self.is_async = False          # Flow 1 jobs are set to True
        self.job_id = None             # Batch identifier for monitoring runs

def background_worker():
    """
    Background worker loop. Processes jobs sequentially (1-at-a-time).
    For Async Jobs (Flow 1 / start-monitoring):
      - Scraping and parsing happen in the background.
      - Calculates tenure; if <= 3 months, fires webhook POST to MAKE_WEBHOOK_URL.
    For Sync Jobs (Flow 2 / check-experience):
      - Synchronously returns data to waiting Flask thread.
    """
    from bs4 import BeautifulSoup
    print("[Worker Thread] Starting sequential job worker loop...")
    while True:
        try:
            job = job_queue.get()
            if job is None:
                print("[Worker Thread] Shutdown signal received. Stopping worker loop.")
                break
                
            print(f"\n[Worker Thread] [Job {job.id[:8]}] Pulled from queue. Target: {job.target} | Async: {job.is_async}")
            
            # 1. Run the interactive/persistent crawler to fetch HTML
            if os.environ.get("MOCK_CRAWLER", "false").lower() == "true":
                print(f"[Worker Thread] [Job {job.id[:8]}] MOCK_CRAWLER is active. Skipping Playwright crawler step.")
                crawl_success = True
            else:
                print(f"[Worker Thread] [Job {job.id[:8]}] Launching Playwright crawler...")
                try:
                    crawl_success = run_crawler(job.target)
                    if not crawl_success:
                        print(f"[Worker Thread] [Job {job.id[:8]}] Playwright crawling step failed.")
                        handle_job_error(job, "Playwright crawling step failed. Verify browser session is active.")
                        job_queue.task_done()
                        continue
                except Exception as e:
                    print(f"[Worker Thread] [Job {job.id[:8]}] Playwright Exception: {e}")
                    handle_job_error(job, f"Internal Playwright Error: {str(e)}")
                    job_queue.task_done()
                    continue
                
            # 2. Read the saved experience.html
            html_file = "experience.html"
            if not os.path.exists(html_file):
                print(f"[Worker Thread] [Job {job.id[:8]}] experience.html was not found.")
                handle_job_error(job, "Crawler failed to save experience HTML.")
                job_queue.task_done()
                continue
                
            with open(html_file, "r", encoding="utf-8") as f:
                html_content = f.read()
                
            # 3. Parse experiences using our multi-tiered parser
            print(f"[Worker Thread] [Job {job.id[:8]}] Parsing HTML...")
            try:
                soup = BeautifulSoup(html_content, 'lxml')
                experiences = parse_linkedin_experience(html_content)
                name = extract_name_from_html(soup)
            except Exception as e:
                print(f"[Worker Thread] [Job {job.id[:8]}] Parsing Exception: {e}")
                handle_job_error(job, f"Internal Parser Error: {str(e)}")
                job_queue.task_done()
                continue
                
            # 4. Handle results based on job mode
            if job.is_async:
                # Flow 1 Asynchronous Background Job Processing
                try:
                    qual_payload = evaluate_monitoring_qualification(experiences, name, job.target)
                    if qual_payload:
                        print("\n=======================================================")
                        print("QUALIFIED CANDIDATE DETAILS:")
                        print("=======================================================")
                        print(qual_payload["output"])
                        print("=======================================================\n")
                        # Candidate qualified! Trigger Make Webhook
                        trigger_make_webhook(qual_payload)
                    else:
                        print(f"[Worker Thread] [Job {job.id[:8]}] Candidate '{name}' discarded (Tenure > 3 months).")
                except Exception as eval_err:
                    print(f"[Worker Thread] [Job {job.id[:8]}] Qualification Eval Error: {eval_err}")
            else:
                # Sync Legacy / Check-Experience Job Processing
                job_details = get_recent_job_details(experiences)
                result = job_details["result"]
                print(f"[Worker Thread] [Job {job.id[:8]}] Sync processing success! Result: '{result.upper()}'")
                job.response = {
                    "result": result,
                    "processed": True,
                    "company": job_details["company"],
                    "position": job_details["position"],
                    "prev_company": job_details["prev_company"],
                    "prev_position": job_details["prev_position"],
                    "prev_duration": job_details["prev_duration"]
                }
                job.status_code = 200
                job.event.set() # Notify blocked Flask thread
                
            job_queue.task_done()
            
            # 5. Evasion safety delay: buffer of 5 to 10 seconds to protect account
            delay = random.randint(5, 10)
            print(f"[Worker Thread] Sleeping for a safety buffer of {delay} seconds to avoid LinkedIn bot detection...")
            time.sleep(delay)
            
        except Exception as e:
            print(f"[Worker Thread] Critical loop exception: {e}")
            time.sleep(2)

def handle_job_error(job, error_msg):
    """Set error payloads on jobs dynamically."""
    if job.is_async:
        # For async, we print to log
        print(f"[Worker Thread] Async Job Error: {error_msg}")
    else:
        # For sync, notify the blocked Flask thread
        job.response = {
            "result": "no",
            "processed": False,
            "company": "",
            "position": "",
            "prev_company": "",
            "prev_position": "",
            "prev_duration": "",
            "error": error_msg
        }
        job.status_code = 500
        job.event.set()

def trigger_make_webhook(payload):
    """Triggers an HTTP POST to MAKE_WEBHOOK_URL containing the candidate details."""
    webhook_url = os.environ.get("MAKE_WEBHOOK_URL")
    if not webhook_url:
        print("[Webhook Trigger] WARNING: MAKE_WEBHOOK_URL is not set! Webhook skipped.")
        return
        
    print(f"[Webhook Trigger] Sending POST request to: {webhook_url}")
    try:
        req_data = json.dumps(payload).encode('utf-8')
        req = urllib.request.Request(
            webhook_url,
            data=req_data,
            headers={'Content-Type': 'application/json'},
            method='POST'
        )
        with urllib.request.urlopen(req, timeout=20) as response:
            print(f"[Webhook Trigger] Webhook delivered successfully! Status: {response.status}")
    except Exception as e:
        print(f"[Webhook Trigger] Failed to send webhook payload: {e}")

@app.route("/", methods=["GET", "POST"])
def index():
    """Friendly root endpoint to prevent 404s and assist with debugging."""
    queue_size = job_queue.qsize()
    return jsonify({
        "status": "online",
        "message": "Welcome to the LinkedIn Experience Webhook Server!",
        "queue": {
            "active_jobs_in_queue": queue_size,
            "concurrency": "sequential (1-at-a-time)",
            "safety_delay_buffer": "5-10 seconds between crawls"
        },
        "endpoints": {
            "GET/POST /check-experience": "Synchronous single or batch query endpoint",
            "POST /start-monitoring": "Asynchronous Flow 1 batch job start endpoint"
        }
    }), 200

@app.route("/check-experience", methods=["GET", "POST"])
def check_experience():
    """
    GET/POST /check-experience
    GET: Returns server online status.
    POST: Processes LinkedIn experience sequentially via thread-safe queue.
          Supports single targets ({"target": "url"}) and batch targets ({"targets": ["url1", "url2"]}).
    """
    if request.method == "GET":
        queue_size = job_queue.qsize()
        return jsonify({
            "status": "online",
            "endpoint": "/check-experience",
            "message": "LinkedIn experience endpoint is active! Please POST target username or URL.",
            "queue_size": queue_size
        }), 200

    # Parse request JSON bulletproof fallback
    data = request.get_json(silent=True)
    if not data:
        try:
            data = json.loads(request.data.decode('utf-8'))
        except Exception:
            data = {}
            
    targets = data.get("targets")
    is_batch = True
    
    if not targets:
        target = data.get("target") or request.form.get("target") or request.args.get("target")
        if target:
            targets = [target]
            is_batch = False
            
    if not targets:
        return jsonify({
            "result": "no",
            "processed": False,
            "error": "Missing 'target' or 'targets' field in JSON request body."
        }), 400
        
    jobs = []
    for t in targets:
        job = Job(t)
        job_queue.put(job)
        jobs.append(job)
        
    results = []
    status_code = 200
    for job in jobs:
        completed = job.event.wait(timeout=90)
        if not completed:
            results.append({
                "target": job.target,
                "result": "no",
                "processed": False,
                "error": "Request timed out waiting in the queue."
            })
            status_code = 504
        else:
            res = job.response.copy()
            res["target"] = job.target
            results.append(res)
            
    if is_batch:
        return jsonify({
            "processed": True,
            "results": results
        }), status_code
    else:
        single_res = results[0]
        single_res.pop("target", None)
        return jsonify(single_res), status_code

@app.route("/start-monitoring", methods=["POST"])
def start_monitoring():
    """
    POST /start-monitoring
    Flow 1: Start Monitoring Job
    Body:
    {
       "job_id": "weekly_run_2026_06_08",
       "targets": [
          { "linkedin_url": "https://linkedin.com/in/person1" },
          { "linkedin_url": "https://linkedin.com/in/person2" }
       ]
    }
    Response: (Responds immediately)
    {
       "status": "accepted",
       "profiles_received": 2
    }
    """
    # Parse request JSON bulletproof fallback
    data = request.get_json(silent=True)
    if not data:
        try:
            data = json.loads(request.data.decode('utf-8'))
        except Exception:
            data = {}
            
    job_id = data.get("job_id", f"job_{int(time.time())}")
    targets_data = data.get("targets", [])
    
    if not targets_data:
        print("[ERROR] Error: Missing 'targets' list in start-monitoring request.")
        return jsonify({
            "status": "error",
            "message": "Missing 'targets' list in JSON request body."
        }), 400
        
    print("\n=======================================================")
    print(f"[FLOW 1] Flow 1: Monitoring Job '{job_id}' Started")
    print(f"   Profiles Received: {len(targets_data)}")
    print("=======================================================")
    
    # Extract URLs and queue them asynchronously
    for item in targets_data:
        url = item.get("linkedin_url")
        if url:
            job = Job(url)
            job.is_async = True
            job.job_id = job_id
            job_queue.put(job)
            print(f"[Flask Server] Queued async profile: {url}")
            
    print(f"[Flask Server] Flow 1 response returned. Processing starts in background...")
    return jsonify({
        "status": "accepted",
        "profiles_received": len(targets_data)
    }), 200

if __name__ == "__main__":
    # Start the background worker thread as daemon
    worker_thread = threading.Thread(target=background_worker, daemon=True)
    worker_thread.start()
    
    # Start Flask server
    print("\n=======================================================")
    print("=== STARTING LINKEDIN CAREER MONITOR WEBHOOK SERVER ===")
    print("=======================================================")
    print("Endpoints:")
    print("  POST http://127.0.0.1:5000/start-monitoring  (Flow 1)")
    print("  POST http://127.0.0.1:5000/check-experience   (Legacy Sync)")
    print("=======================================================\n")
    app.run(host="127.0.0.1", port=5000, debug=False)
