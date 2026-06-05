import urllib.request
import json
import time

URL = "http://127.0.0.1:5000/check-experience"

# Standard batch payload with 3 targets
payload_data = {
    "targets": [
        "https://www.linkedin.com/in/advait-sant-9a0198262/details/experience/",
        "https://www.linkedin.com/in/adwita-dixit-42975925b/details/experience",
        "satyanadella"
    ]
}

def main():
    print("=======================================================")
    print("🚀 SENDING SINGLE BATCH POST REQUEST (3 TARGETS) 🚀")
    print("=======================================================\n")
    
    payload = json.dumps(payload_data).encode('utf-8')
    req = urllib.request.Request(
        URL, 
        data=payload, 
        headers={'Content-Type': 'application/json'},
        method='POST'
    )
    
    start_time = time.time()
    try:
        print("Sending request to local server... (Sequential crawl in progress...)")
        with urllib.request.urlopen(req, timeout=300) as response:
            res_data = json.loads(response.read().decode('utf-8'))
            elapsed = time.time() - start_time
            print("\n=======================================================")
            print(f"🎉 SUCCESS: RECEIVED BATCH RESPONSE IN {elapsed:.1f}s")
            print("=======================================================")
            print(json.dumps(res_data, indent=2))
            print("=======================================================\n")
    except Exception as e:
        elapsed = time.time() - start_time
        print(f"❌ ERROR after {elapsed:.1f}s: {e}")

if __name__ == "__main__":
    main()
