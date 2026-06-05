import os
import sys
import argparse
from crawler import run_crawler
from parser import run_parser_on_file

def main():
    # Setup command-line argument parsing
    parser = argparse.ArgumentParser(description="LinkedIn Experience Scraper & Parser Coordinator")
    parser.add_argument(
        "target", 
        nargs="?", 
        default=None, 
        help="LinkedIn Profile ID, username, or full URL to scrape (e.g. 'satyanadella')"
    )
    parser.add_argument(
        "--parse-only", 
        dest="parse_only",
        metavar="HTML_FILE",
        help="Skip crawling and only parse the specified local HTML file (e.g., --parse-only experience.html)"
    )
    
    args = parser.parse_args()
    
    # If parse-only mode is selected
    if args.parse_only:
        html_file = args.parse_only
        json_file = "experience.json"
        md_file = "experience.md"
        
        print(f"\n[Parse-Only Mode] Parsing local file: {html_file}")
        success = run_parser_on_file(html_file, json_file, md_file)
        
        if success:
            print_success_banner(json_file, md_file)
        else:
            print("\nError: Parsing failed. Please make sure the HTML file contains valid LinkedIn Experience source code.")
        sys.exit(0)
        
    # Standard flow: Crawl then Parse
    target = args.target
    
    # Run the interactive Playwright crawler
    crawl_success = run_crawler(target)
    
    if not crawl_success:
        print("\nError: Crawling step failed or was aborted.")
        sys.exit(1)
        
    # Run the BeautifulSoup parser on the extracted HTML
    html_file = "experience.html"
    json_file = "experience.json"
    md_file = "experience.md"
    
    print("\n-------------------------------------------------------")
    print("Parsing extracted experience content...")
    parse_success = run_parser_on_file(html_file, json_file, md_file)
    
    if parse_success:
        print_success_banner(json_file, md_file)
    else:
        print("\nError: Failed to parse the experience data.")
        sys.exit(1)

def print_success_banner(json_path, md_path):
    """Print a beautiful success message with details of output files."""
    print("\n=======================================================")
    print(">> SUCCESS: LINKEDIN EXPERIENCE DATA EXTRACTED <<")
    print("=======================================================")
    print(f"   Structured JSON data:  {os.path.abspath(json_path)}")
    print(f"   Premium Markdown file: {os.path.abspath(md_path)}")
    print("=======================================================\n")
    print("You can view 'experience.md' for a beautifully formatted copy,")
    print("or use 'experience.json' to process the fields programmatically.")
    print("All scraping has been terminated immediately. We're all done!")
    print("=======================================================\n")

if __name__ == "__main__":
    main()
