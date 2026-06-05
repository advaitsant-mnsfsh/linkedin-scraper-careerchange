import os
import sys
import time
from playwright.sync_api import sync_playwright

# Directory to store persistent browser state (cookies, login session, etc.)
CONTEXT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "linkedin_profile_context"))

def block_unnecessary_resources(route):
    """Intercept and abort requests for heavy decorative assets to load pages fast."""
    resource_type = route.request.resource_type
    if resource_type in ["image", "media", "font"]:
        route.abort()
    else:
        route.continue_()

def execute_crawl_flow(page, target):
    """Executes the standard experience page loading, scrolling, and HTML extraction."""
    # Ask for the target profile to extract if not provided
    if not target:
        print("\n-------------------------------------------------------")
        target = input("Enter LinkedIn Profile ID/Username or full URL to extract experience: ").strip()
        print("-------------------------------------------------------\n")
        if not target:
            print("Error: No profile specified.")
            return False
            
    # Standardize target to a URL
    target_str = target.strip()
    if target_str.startswith("http://") or target_str.startswith("https://"):
        if "/details/experience" in target_str:
            if not target_str.endswith("/"):
                experience_url = target_str + "/"
            else:
                experience_url = target_str
        else:
            base_url = target_str.rstrip("/")
            experience_url = f"{base_url}/details/experience/"
    else:
        username_part = target_str.strip("/")
        experience_url = f"https://www.linkedin.com/in/{username_part}/details/experience/"

    print(f"Navigating to Experience page: {experience_url}")
    page.goto(experience_url)
    
    # Wait for the experience container/items to load
    print("Waiting for page content to load...")
    try:
        page.wait_for_selector(".pvs-list__paged-list-item, [role='listitem'], .pvs-entity", timeout=15000)
        print("Experience section found!")
    except Exception:
        print("Warning: Standard experience elements took long to load. Proceeding anyway...")

    # Scroll page to trigger lazy loading of all list items
    print("Scrolling page to ensure all items load...")
    page.evaluate("window.scrollTo(0, document.body.scrollHeight / 2);")
    time.sleep(1)
    page.evaluate("window.scrollTo(0, document.body.scrollHeight);")
    time.sleep(2)
    
    # Extract full page HTML source
    print("Extracting page HTML source...")
    html_content = page.content()
    
    # Save HTML to a local file
    output_file = "experience.html"
    with open(output_file, "w", encoding="utf-8") as f:
        f.write(html_content)
    print(f"Successfully saved raw experience HTML to '{output_file}'")
    
    return True

def run_crawler(target_username=None):
    """
    Launches an automated browser.
    1. First tries running HEADLESS to check if a valid login session exists.
    2. If logged in, crawls the target profile silently in headless mode.
    3. If NOT logged in, launches HEADFUL so the user can manually sign in, then crawls.
    """
    print("\n=======================================================")
    print("      LINKEDIN SYSTEMATIC EXPERIENCE CRAWLER           ")
    print("=======================================================\n")
    print(f"Browser profile context directory: {CONTEXT_DIR}")
    
    is_logged_in = False
    
    # --- PHASE 1: Headless session check ---
    print("Checking active login session in background (headless)...")
    with sync_playwright() as p:
        try:
            context = p.chromium.launch_persistent_context(
                user_data_dir=CONTEXT_DIR,
                headless=True,
                viewport={"width": 1280, "height": 800},
                args=["--disable-blink-features=AutomationControlled"]
            )
            page = context.pages[0] if context.pages else context.new_page()
            page.route("**/*", block_unnecessary_resources)
            
            page.goto("https://www.linkedin.com/")
            try:
                # Wait up to 5 seconds to detect active feed/nav elements
                page.wait_for_selector("#global-nav, .feed-identity-module", timeout=5000)
                is_logged_in = True
                print("[SUCCESS] Active login session found!")
            except Exception:
                print("[INFO] No active session found or login expired.")
                
            if is_logged_in:
                # Execute the crawl directly in this headless session
                success = execute_crawl_flow(page, target_username)
                context.close()
                return success
            else:
                context.close()
        except Exception as e:
            print(f"[Warning] Headless session check encountered an error: {e}")
            
    # --- PHASE 2: Headful manual login fallback ---
    if not is_logged_in:
        print("\n*** ACTION REQUIRED: MANUAL LOGIN REQUIRED ***")
        print("Launching visible browser window so you can log in...")
        
        with sync_playwright() as p:
            context = p.chromium.launch_persistent_context(
                user_data_dir=CONTEXT_DIR,
                headless=False,
                viewport={"width": 1280, "height": 800},
                args=["--disable-blink-features=AutomationControlled"]
            )
            page = context.pages[0] if context.pages else context.new_page()
            page.route("**/*", block_unnecessary_resources)
            
            page.goto("https://www.linkedin.com/")
            print("\nPlease sign in manually in the opened browser window.")
            print("The script will wait for you to complete the login...")
            
            # Wait loop until login succeeds
            while True:
                try:
                    if page.query_selector("#global-nav") or "feed" in page.url:
                        print("\n[SUCCESS] Login detected! Saving cookies and session...")
                        break
                except Exception:
                    pass
                time.sleep(2)
                
            # Execute crawl in the headful window for this initial run
            success = execute_crawl_flow(page, target_username)
            context.close()
            return success

if __name__ == "__main__":
    target = sys.argv[1] if len(sys.argv) > 1 else None
    run_crawler(target)
