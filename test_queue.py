import threading
import urllib.request
import json
import time

# URL of the local webhook server
URL = "http://127.0.0.1:5000/check-experience"

# Test targets (we use different profile usernames to simulate separate lookups)
targets = [
    "https://www.linkedin.com/in/advait-sant-9a0198262/details/experience/",
    "https://www.linkedin.com/in/adwita-dixit-42975925b/details/experience",
    "satyanadella"
]

def send_request(thread_id, target):
    print(f"[Thread {thread_id}] Sending POST request for: {target}")
    
    payload = json.dumps({"target": target}).encode('utf-8')
    req = urllib.request.Request(
        URL, 
        data=payload, 
        headers={'Content-Type': 'application/json'},
        method='POST'
    )
    
    start_time = time.time()
    try:
        with urllib.request.urlopen(req, timeout=120) as response:
            res_data = json.loads(response.read().decode('utf-8'))
            elapsed = time.time() - start_time
            print(f"\n=======================================================")
            print(f"🎉 [Thread {thread_id}] SUCCESS (Received response in {elapsed:.1f}s)")
            print(f"   Target:   {target}")
            print(f"   Result:   {res_data.get('result')}")
            print(f"   Company:  {res_data.get('company')}")
            print(f"   Position: {res_data.get('position')}")
            print("=======================================================\n")
    except Exception as e:
        elapsed = time.time() - start_time
        print(f"❌ [Thread {thread_id}] ERROR after {elapsed:.1f}s: {e}")

def main():
    print("=======================================================")
    print("🚀 LAUNCHING 3 SIMULTANEOUS POST REQUESTS 🚀")
    print("=======================================================\n")
    
    threads = []
    for i, target in enumerate(targets):
        t = threading.Thread(target=send_request, args=(i + 1, target))
        threads.append(t)
        
    # Start all threads simultaneously
    for t in threads:
        t.start()
        
    # Wait for all threads to complete
    for t in threads:
        t.join()
        
    print("\n=======================================================")
    print("🏁 CONCURRENCY QUEUE TEST RUN FINISHED 🏁")
    print("=======================================================")

if __name__ == "__main__":
    main()
