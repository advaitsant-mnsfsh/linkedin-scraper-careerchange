import os
import sys
import time
import json
import urllib.request
import threading
from flask import Flask, request, jsonify

# Setup a Mock Webhook Receiver on Port 5001 to simulate Make.com receiving candidates
mock_app = Flask("mock_make_webhook")
received_webhooks = []

@mock_app.route("/make-webhook", methods=["POST"])
def make_webhook():
    payload = request.get_json(silent=True) or {}
    print(f"\n[Mock Webhook] Received qualified candidate callback!")
    print(json.dumps(payload, indent=2))
    received_webhooks.append(payload)
    return jsonify({"status": "success"}), 200

def start_mock_receiver():
    # Runs the mock receiver on 127.0.0.1:5001
    mock_app.run(host="127.0.0.1", port=5001, debug=False)

def main():
    print("=======================================================")
    print("=== LINKEDIN MONITORING PIPELINE INTEGRATION TEST ===")
    print("=======================================================\n")
    
    # 1. Set environment variables for the main server to pick up
    os.environ["MAKE_WEBHOOK_URL"] = "http://127.0.0.1:5001/make-webhook"
    os.environ["MOCK_CRAWLER"] = "true"
    print(f"Set environment variable MAKE_WEBHOOK_URL = {os.environ['MAKE_WEBHOOK_URL']}")
    print(f"Set environment variable MOCK_CRAWLER = {os.environ['MOCK_CRAWLER']}")
    
    # 2. Start the mock webhook receiver thread
    print("Starting Mock Make.com Webhook Receiver on port 5001...")
    receiver_thread = threading.Thread(target=start_mock_receiver, daemon=True)
    receiver_thread.start()
    time.sleep(2) # Allow receiver server to boot up
    
    # 3. Formulate Flow 1 Request
    # We point to a profile URL that we have locally saved in experience.html.
    # To prevent browser loading during the test, this will run on your local browser profile.
    # We include your profile as the target to test parsing and webhook firing.
    flow1_payload = {
        "job_id": "test_weekly_monitoring_run_1",
        "targets": [
            {
                "linkedin_url": "https://www.linkedin.com/in/advait-sant-9a0198262/details/experience/"
            }
        ]
    }
    
    original_html = None
    html_file = "experience.html"
    try:
        # Backup and temporarily modify experience.html so that the candidate qualifies (duration <= 3 months)
        if os.path.exists(html_file):
            print(f"[Test Setup] Backing up and temporarily modifying {html_file} to qualify candidate...")
            with open(html_file, "r", encoding="utf-8") as f:
                original_html = f.read()
            
            # Modify overall_duration and role duration to be "2 mos" so it parses as <= 3 months
            modified_html = original_html.replace("1 yr 10 mos", "2 mos").replace("1 yr 6 mos", "2 mos")
            with open(html_file, "w", encoding="utf-8") as f:
                f.write(modified_html)
        
        print("\n-------------------------------------------------------")
        print("1. Sending Flow 1 Job request to http://127.0.0.1:5000/start-monitoring...")
        
        req_data = json.dumps(flow1_payload).encode('utf-8')
        req = urllib.request.Request(
            "http://127.0.0.1:5000/start-monitoring",
            data=req_data,
            headers={'Content-Type': 'application/json'},
            method='POST'
        )
        
        try:
            start_time = time.time()
            with urllib.request.urlopen(req, timeout=10) as response:
                res_body = json.loads(response.read().decode('utf-8'))
                elapsed = time.time() - start_time
                print(f"   [Response] Status: {response.status} (Received in {elapsed:.2f}s)")
                print(f"   [Response] Payload: {json.dumps(res_body)}")
                
                # Assertions for Flow 1 immediate response
                assert response.status == 200
                assert res_body["status"] == "accepted"
                assert res_body["profiles_received"] == 1
                print("   [SUCCESS] Flow 1 decoupled accept verification PASSED! Response was instant.")
                
        except Exception as e:
            print(f"❌ Error communicating with main server: {e}")
            print("Please make sure you started server.py in another terminal window first!")
            sys.exit(1)
            
        print("\n-------------------------------------------------------")
        print("2. Waiting for Background Worker to process job and trigger Webhook...")
        print("   (The server will launch Playwright, parse, calculate tenure, and POST back here)")
        print("-------------------------------------------------------\n")
        
        # Wait up to 60 seconds for the worker thread to crawl and POST the webhook
        timeout_limit = 60
        check_interval = 2
        waited = 0
        
        while waited < timeout_limit:
            if received_webhooks:
                break
            time.sleep(check_interval)
            waited += check_interval
            print(f"   ... Waiting for webhook callback ({waited}s / {timeout_limit}s)")
            
        if received_webhooks:
            print("\n=======================================================")
            print("=== INTEGRATION TEST PASSED SUCCESSFULLY! ===")
            print("=======================================================")
            print(f"1. Make.com Flow 1 was accepted immediately.")
            print(f"2. Scraper processed the job in the background.")
            print(f"3. Flow 2 Webhook callback was successfully captured by Mock Receiver!")
            print("=======================================================\n")
        else:
            print("\n=======================================================")
            print("=== WEBHOOK CALLBACK TIMED OUT / NOT RECEIVED ===")
            print("=======================================================")
            print("Things to check:")
            print("  1. Is server.py running in another window?")
            print("  2. Did the crawler fail to open the browser? Check server.py console logs.")
            print("  3. Make sure you set MAKE_WEBHOOK_URL correctly in server.py.")
            print("=======================================================\n")
            
    finally:
        # Restore original experience.html
        if original_html is not None:
            print("[Test Cleanup] Restoring original experience.html...")
            with open(html_file, "w", encoding="utf-8") as f:
                f.write(original_html)

if __name__ == "__main__":
    main()
