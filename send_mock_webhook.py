import os
import json
import urllib.request

# Load env variables from .env file
def load_env_file(filepath=".env"):
    if os.path.exists(filepath):
        with open(filepath, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    key, val = line.split("=", 1)
                    os.environ[key.strip()] = val.strip()

def main():
    print("=======================================================")
    print("      SEND MOCK WEBHOOK UTILITY (TEST MAKE.COM)        ")
    print("=======================================================\n")
    
    load_env_file()
    
    webhook_url = os.environ.get("MAKE_WEBHOOK_URL")
    if not webhook_url:
        print("[ERROR] MAKE_WEBHOOK_URL is not set in your .env file or environment!")
        print("Please enter the Make.com Webhook URL to test: ")
        webhook_url = input("> ").strip()
        if not webhook_url:
            print("No URL provided. Exiting.")
            return

    # Formulate qualifying candidate details
    name = "Jane Doe"
    current_company = "TechCorp Solutions"
    current_role = "Senior Software Engineer"
    current_tenure_months = 2
    prev_company = "Old Web Ventures"
    prev_role = "Software Engineer"
    prev_tenure_months = 14
    target_url = "https://www.linkedin.com/in/janedoe/details/experience/"

    output_text = f"""Name: {name}

New Company: {current_company}

New Role: {current_role}

Time at New Company (months): {current_tenure_months}

Previous Company: {prev_company}

Previous Role: {prev_role}

Time at Previous Company (months): {prev_tenure_months}"""

    payload = {
        "output": output_text,
        "name": name,
        "linkedin_url": target_url,
        "new_company": current_company,
        "new_role": current_role,
        "new_company_tenure_months": current_tenure_months,
        "previous_company": prev_company,
        "previous_role": prev_role,
        "previous_company_tenure_months": prev_tenure_months,
        "qualification_reason": "Joined a new company within the last 3 months",
        "change_type": "new_job"
    }

    print("Formulated Mock Payload:")
    print(json.dumps(payload, indent=2))
    print("\n-------------------------------------------------------")
    print(f"Sending POST request to: {webhook_url}")
    print("-------------------------------------------------------\n")

    try:
        req_data = json.dumps(payload).encode('utf-8')
        req = urllib.request.Request(
            webhook_url,
            data=req_data,
            headers={'Content-Type': 'application/json'},
            method='POST'
        )
        with urllib.request.urlopen(req, timeout=20) as response:
            res_body = response.read().decode('utf-8')
            print(f"[SUCCESS] Webhook delivered successfully!")
            print(f"Status Code: {response.status}")
            print(f"Response Body: {res_body}")
    except Exception as e:
        print(f"[ERROR] Failed to send webhook: {e}")

if __name__ == "__main__":
    main()
