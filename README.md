# 🏢 LinkedIn Career-Change Monitoring System
### Handover Guide: How to Get, Run, and Troubleshoot

Welcome to the LinkedIn Career-Change Monitoring System. If you have cloned this repository or downloaded it as a `.zip` file, this guide will walk you through running the project from scratch, understanding the files, and troubleshooting any issues.

---

## 📦 File Inventory (What is in the Folder)

When you download this project, you will see the following key files:
* **`start_server.bat`**: **The Launcher.** Double-clicking this on Windows sets up the environment and starts the Flask server and ngrok tunnel automatically.
* **`server.py`**: The core Webhook Server. It hosts the endpoints, receives incoming batches of LinkedIn URLs from Make.com, queues them, and triggers the callbacks.
* **`crawler.py`**: The Browser Automation. It launches Playwright Chromium (headless/headful), logs into LinkedIn, scrolls the profile, and downloads the HTML.
* **`parser.py`**: The Extraction Engine. It reads the downloaded HTML, parses the candidate's name, converts job durations (e.g. `2 mos` or `Jan 2026 - Present`) into months, and applies the 3-month filter.
* **`test_monitoring.py`**: Local Integration Test. Runs a mockup of the entire pipeline offline to verify that everything works end-to-end.
* **`send_mock_webhook.py`**: Make.com Webhook Tester. Immediately triggers a mock qualified candidate payload to your Make webhook URL so you can test your scenarios without scraping.
* **`.gitignore`**: Git Configuration. Prevents tracking of your secret keys (`.env`) or browser session cookies (`linkedin_profile_context`) on GitHub.

---

## 🚀 Getting Started (Run from Scratch)

Follow these steps to run the application on any Windows computer after downloading:

### 1. Prerequisites
Ensure you have **Python 3.8+** installed. You can download it from the official [python.org](https://www.python.org/downloads/) website. 
> [!IMPORTANT]
> During installation, make sure to check the box that says **"Add Python to PATH"**.

### 2. Run the Launcher (`start_server.bat`)
1. Extract the downloaded ZIP file into a folder.
2. Double-click **`start_server.bat`**.
3. **Configure Webhook**: If running for the first time, the console will prompt you:
   ```text
   [SETUP] No configuration file .env found.
   Please enter the Make.com Webhook URL:
   ```
   Paste your Make.com Flow 2 custom webhook URL and press **Enter**. This creates a `.env` file containing your credentials.
4. **Dependency Installation**: The script will check for required libraries (`flask`, `playwright`, `beautifulsoup4`, `lxml`). If they are missing, it will automatically download and install them for you in the background.
5. **Server Launch**: Once complete, the batch file will automatically spawn **two separate command prompt windows**:
   * **Window 1 (LinkedIn Monitoring Server)**: The Flask webhook server running locally on port 5000.
   * **Window 2 (ngrok Tunnel)**: The secure HTTP tunnel forwarding your port 5000 to the web (e.g. `https://xxxx.ngrok-free.app`).

### 3. Complete Initial LinkedIn Login
Because LinkedIn requires accounts to log in:
1. Since no session cookies exist initially, the Flask server will automatically detect this and pop open a **visible Chromium browser window**.
2. The server console will print:
   ```text
   *** ACTION REQUIRED: MANUAL LOGIN REQUIRED ***
   Launching visible browser window so you can log in...
   ```
3. **Log in manually** in the opened browser window using your LinkedIn credentials or Google account.
4. Once you see your feed and log in successfully, the script will capture and save your session cookies inside the `linkedin_profile_context` folder.
5. The browser window will close automatically. **From this point forward, the crawler will run 100% headlessly (invisibly in the background) without opening any tabs!**

---

## 🔑 Interactive Session & Cookies Reset
Your active LinkedIn login session is stored securely on your local computer in the `linkedin_profile_context/` directory.

* **What if cookies expire?** If LinkedIn logs you out or your session expires, the crawler will automatically detect it, launch a visible browser window, and prompt you to log in again. Once logged in, it goes back to running silently.
* **How to force a reset?** If you want to log out, change LinkedIn accounts, or clear the session cookies:
  1. Stop the server.
  2. Delete the **`linkedin_profile_context`** folder in the project directory.
  3. Start the server again. It will prompt you with a visible browser window to log in fresh.

---

## 🛠️ Troubleshooting: If Anything Gets Stuck

### 1. The Launcher window closes instantly
* **Cause**: Python is either not installed or not in your Windows environment PATH.
* **Solution**: Download Python from python.org, run the installer, choose **Modify/Install**, and ensure **"Add Python to PATH"** is checked. Open a cmd window, type `python --version` to verify it works, then run the launcher again.

### 2. Error: `Address already in use` or `Port 5000 in use`
* **Cause**: Another local server or a hung instance of `server.py` is holding port 5000.
* **Solution**: You can forcefully kill whatever is occupying port 5000. Open a standard Command Prompt and run:
  ```cmd
  netstat -ano | findstr :5000
  taskkill /F /PID [PID_NUMBER]
  ```
  *(Replace `[PID_NUMBER]` with the number shown at the far right of the netstat output, then run the launcher again.)*

### 3. ngrok does not start in the second window
* **Cause**: ngrok is either not installed or not added to your system's PATH.
* **Solution**: Download ngrok from ngrok.com, extract the `ngrok.exe` file, and place it in a folder in your PATH (or simply copy `ngrok.exe` directly into this project directory next to `server.py`!).

### 4. Make.com is not receiving qualified candidates
* **Cause**: The candidate did not fit the criteria, or the `MAKE_WEBHOOK_URL` in `.env` is incorrect.
* **Solution**: 
  1. Check the Flask Server terminal window logs. If a candidate was parsed but their tenure was $> 3$ months, you will see `Candidate 'Name' discarded (Tenure > 3 months)`. This is correct.
  2. Open the `.env` file in a text editor and verify the `MAKE_WEBHOOK_URL` matches your active Make custom webhook scenario node.
  3. Run `python send_mock_webhook.py` in your terminal. This will bypass the scraper and send a mock qualified candidate directly to Make. If your Make scenario triggers, the connection is working.

---

## 🏗️ Architecture & Pipeline Design

For developer maintenance, here is the technical diagram of the decoupled flows:

```mermaid
graph TD
    %% Flow 1: Ingestion
    A[Make.com Scenario 1] -->|1. POST /start-monitoring| B(Flask Server: Route /start-monitoring)
    B -->|2. Queue Profiles Asynchronously| C((FIFO Job Queue))
    B -->|3. Immediate HTTP 200 Response| A

    %% Background Processing
    subgraph Background Worker Thread
        D[Worker Thread] -->|4. Pull Job| C
        D -->|5. Headless Check| E{Is Logged In?}
        
        %% Logged In Path
        E -->|Yes| F[Run Headless Crawl]
        
        %% Expired Session Path
        E -->|No| G[Launch Visible Window]
        G -->|Manual Login| H[Save Cookies & Context]
        H -->|Relaunch Headless| F
        
        F -->|6. Save HTML| I[experience.html]
        I -->|7. Parse Tenure| J[Parser Logic]
        J -->|8. Evaluate Filter| K{Current Tenure <= 3 Months?}
    end

    %% Flow 2: Webhook Trigger
    K -->|Yes: Qualified| L[Compile Plain-Text Template]
    L -->|9. HTTP POST callback| M[Make.com Webhook Scenario 2]
    K -->|No: Discarded| N[Skip Webhook]
```

### 1. Inbound JSON Ingestion Schema (POST to `/start-monitoring`)
```json
{
  "job_id": "weekly_run_2026_06_03",
  "targets": [
    {
      "linkedin_url": "https://www.linkedin.com/in/username1/details/experience/"
    }
  ]
}
```

### 2. Outbound Webhook JSON Schema (POST sent to `MAKE_WEBHOOK_URL`)
```json
{
  "output": "Name: Jane Doe\n\nNew Company: TechCorp Solutions\n\nNew Role: Senior Software Engineer\n\nTime at New Company (months): 2\n\nPrevious Company: Old Web Ventures\n\nPrevious Role: Software Engineer\n\nTime at Previous Company (months): 14",
  "name": "Jane Doe",
  "linkedin_url": "https://www.linkedin.com/in/janedoe/details/experience/",
  "new_company": "TechCorp Solutions",
  "new_role": "Senior Software Engineer",
  "new_company_tenure_months": 2,
  "previous_company": "Old Web Ventures",
  "previous_role": "Software Engineer",
  "previous_company_tenure_months": 14,
  "qualification_reason": "Joined a new company within the last 3 months",
  "change_type": "new_job"
}
```
