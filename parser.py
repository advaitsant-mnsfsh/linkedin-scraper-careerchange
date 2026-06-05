import os
import re
import json
from bs4 import BeautifulSoup

def clean_text(text):
    """Clean whitespace and formatting from text."""
    if not text:
        return ""
    cleaned = re.sub(r'\s+', ' ', text)
    return cleaned.strip()

def is_date_range_string(text):
    """Determine if a string represents a date range or duration."""
    indicators = [
        r'\b(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]* \d{4}',
        r'\b\d{4} - (Present|\d{4})',
        r'\b\d+ yrs?\b',
        r'\b\d+ mos?\b',
        r'· \d+ yr',
        r'· \d+ mo'
    ]
    return any(re.search(ind, text, re.IGNORECASE) for ind in indicators)

def parse_compiled_role_lines(lines, inherited_company=None):
    """Parse text lines extracted from a single compiled role entry."""
    if not lines:
        return None
        
    role = {
        "title": "",
        "company": inherited_company or "",
        "employment_type": "",
        "dates": "",
        "duration": "",
        "location": "",
        "description": "",
        "skills": []
    }
    
    if inherited_company:
        role["title"] = lines[0]
        remaining = lines[1:]
    else:
        role["title"] = lines[0]
        if len(lines) > 1:
            company_part = lines[1]
            if " · " in company_part:
                parts = company_part.split(" · ")
                role["company"] = parts[0]
                role["employment_type"] = parts[1]
            else:
                role["company"] = company_part
            remaining = lines[2:]
        else:
            remaining = []
            
    desc_parts = []
    i = 0
    while i < len(remaining):
        text = remaining[i]
        
        if text.lower().startswith("skills:"):
            if len(text) > 7:
                skills_part = text[7:].strip()
            elif i + 1 < len(remaining):
                skills_part = remaining[i+1]
                i += 1
            else:
                skills_part = ""
            role["skills"] = [clean_text(s) for s in re.split(r'[,·•]', skills_part) if s.strip()]
        elif is_date_range_string(text):
            if " · " in text:
                parts = text.split(" · ")
                role["dates"] = parts[0]
                role["duration"] = parts[1]
            else:
                role["dates"] = text
        elif text in ["Hybrid", "On-site", "Remote", "Onsite"]:
            role["location"] = text
        elif "," in text and not role["location"]:
            role["location"] = text
        else:
            desc_parts.append(text)
        i += 1
        
    if desc_parts:
        role["description"] = "\n\n".join(desc_parts)
        
    return role

def parse_modern_compiled_experience(soup):
    """Tier 1 Parser: Extracts experience from the modern Flagship compiled DOM structure."""
    experiences = []
    
    # Locate the "Experience" header
    exp_header = None
    for tag in ['p', 'span', 'h1', 'h2', 'h3', 'h4']:
        found = soup.find_all(tag, string=re.compile(r'^Experience$', re.IGNORECASE))
        if found:
            exp_header = found[0]
            break
            
    if not exp_header:
        found = soup.find_all(string=re.compile(r'^Experience$', re.IGNORECASE))
        if found:
            exp_header = found[0].parent

    if not exp_header:
        return []
        
    # Go up to the major parent section container
    parent_container = exp_header.find_parent('div', class_=lambda c: c and any(x in str(c) for x in ['_1074d197', 'ExperienceDetailsSection']))
    if not parent_container:
        parent_container = exp_header.parent.parent.parent
        
    # Get all direct entry blocks (sibling divs of the header)
    children = parent_container.find_all('div', recursive=False)
    entry_blocks = []
    for child in children:
        child_text = child.get_text().strip()
        if "experience" in child_text.lower() and len(child_text) < 15:
            continue
        if not child_text:
            continue
        entry_blocks.append(child)
        
    for block in entry_blocks:
        ul_node = block.find('ul')
        if ul_node:
            ul_node_extracted = ul_node.extract()
        else:
            ul_node_extracted = None
            
        parent_lines = [clean_text(line) for line in block.get_text('\n').split('\n') if line.strip()]
        
        # Restore ul
        if ul_node_extracted:
            block.append(ul_node_extracted)
            
        if not parent_lines:
            continue
            
        company_name = parent_lines[0]
        overall_duration = ""
        location = ""
        employment_type = ""
        
        if len(parent_lines) > 1:
            duration_part = parent_lines[1]
            if " · " in duration_part:
                parts = duration_part.split(" · ")
                employment_type = parts[0]
                overall_duration = parts[1]
            elif is_date_range_string(duration_part):
                overall_duration = duration_part
            else:
                employment_type = duration_part
                
        if len(parent_lines) > 2:
            location = parent_lines[2]
            
        if ul_node_extracted:
            roles = []
            sub_items = ul_node_extracted.find_all('li', recursive=False)
            
            for sub_item in sub_items:
                sub_lines = [clean_text(line) for line in sub_item.get_text('\n').split('\n') if line.strip()]
                if not sub_lines:
                    continue
                role_info = parse_compiled_role_lines(sub_lines, company_name)
                if role_info:
                    roles.append(role_info)
                    
            experiences.append({
                "type": "nested",
                "company": company_name,
                "overall_duration": overall_duration,
                "employment_type": employment_type,
                "location": location,
                "roles": roles
            })
        else:
            # Single role
            role_info = parse_compiled_role_lines(parent_lines)
            if role_info:
                experiences.append({
                    "type": "single",
                    **role_info
                })
                
    return experiences

def parse_visually_hidden_experience(soup):
    """Tier 2 Parser: Extracts experience from standard elements containing visually-hidden classes."""
    experiences = []
    items = soup.find_all(class_=lambda c: c and 'pvs-list__paged-list-item' in c)
    
    if not items:
        items = soup.find_all(role="listitem")
    if not items:
        items = soup.find_all(class_=lambda c: c and 'pvs-entity' in c)
        
    top_level_items = []
    for item in items:
        is_nested = False
        parent = item.parent
        while parent:
            if parent in items:
                is_nested = True
                break
            parent = parent.parent
        if not is_nested:
            top_level_items.append(item)
            
    for item in top_level_items:
        try:
            spans = item.find_all(class_="visually-hidden")
            texts = [clean_text(span.get_text()) for span in spans if span.get_text()]
            if not texts:
                continue
                
            nested_list = item.find('ul', class_=lambda c: c and 'list' in c.lower())
            if not nested_list:
                nested_items = item.find_all(role="listitem")
                if len(nested_items) > 1:
                    nested_list = True
                    
            if nested_list:
                company_name = re.sub(r'\s*·.*$', '', texts[0]) if len(texts) > 0 else "Unknown Company"
                nested_lists = item.find_all('ul')
                sub_items = []
                for ul in nested_lists:
                    sub_li = ul.find_all('li', recursive=False)
                    if sub_li:
                        sub_items = sub_li
                        break
                        
                roles = []
                for sub_item in sub_items:
                    sub_spans = sub_item.find_all(class_="visually-hidden")
                    sub_texts = [clean_text(s.get_text()) for s in sub_spans if s.get_text()]
                    if not sub_texts:
                        continue
                    role_info = parse_flat_experience_list(sub_texts, company_name)
                    if role_info:
                        roles.append(role_info)
                        
                experiences.append({
                    "type": "nested",
                    "company": company_name,
                    "overall_duration": texts[1] if len(texts) > 1 else "",
                    "roles": roles
                })
            else:
                role_info = parse_flat_experience_list(texts)
                if role_info:
                    experiences.append({
                        "type": "single",
                        **role_info
                    })
        except Exception as e:
            print(f"Warning: Failed to parse experience item in Tier 2: {e}")
            
    return experiences

def parse_flat_experience_list(texts, inherited_company=None):
    """Helper to parse a list of visually-hidden strings from a single role."""
    if not texts:
        return None
        
    role = {
        "title": "",
        "company": inherited_company or "",
        "employment_type": "",
        "dates": "",
        "duration": "",
        "location": "",
        "description": "",
        "skills": []
    }
    
    if inherited_company:
        role["title"] = texts[0]
        remaining_texts = texts[1:]
    else:
        role["title"] = texts[0]
        if len(texts) > 1:
            company_part = texts[1]
            if " · " in company_part:
                parts = company_part.split(" · ")
                role["company"] = parts[0]
                role["employment_type"] = parts[1]
            else:
                role["company"] = company_part
            remaining_texts = texts[2:]
        else:
            remaining_texts = []
            
    description_parts = []
    for text in remaining_texts:
        if text.lower().strip().startswith("skills:") or text.lower().strip().startswith("skills "):
            skills_part = re.sub(r'^skills:\s*', '', text, flags=re.IGNORECASE)
            role["skills"] = [clean_text(s) for s in re.split(r'[,·•]', skills_part) if s.strip()]
        elif is_date_range_string(text):
            if " · " in text:
                parts = text.split(" · ")
                role["dates"] = parts[0]
                role["duration"] = parts[1]
            else:
                role["dates"] = text
        elif "," in text or text.lower() in ["remote", "hybrid", "on-site", "onsite"]:
            if not role["location"] and len(text) < 100:
                role["location"] = text
            else:
                description_parts.append(text)
        else:
            description_parts.append(text)
            
    if description_parts:
        role["description"] = "\n\n".join(description_parts)
        
    return role

def parse_raw_text_heuristics(text):
    """Tier 3 Parser: Fallback regex-based parser for raw copy-pasted text."""
    experiences = []
    lines = [clean_text(line) for line in text.split('\n') if line.strip()]
    
    i = 0
    while i < len(lines):
        line = lines[i]
        if is_date_range_string(line) and i > 0:
            title = lines[i-1]
            company = ""
            if i > 1 and not is_date_range_string(lines[i-2]) and len(lines[i-2]) < 100:
                company = lines[i-1]
                title = lines[i-2]
                
            location = ""
            if i + 1 < len(lines) and ("," in lines[i+1] or len(lines[i+1]) < 50):
                location = lines[i+1]
                desc_start = i + 2
            else:
                desc_start = i + 1
                
            desc_parts = []
            while desc_start < len(lines) and not is_date_range_string(lines[desc_start]) and len(lines[desc_start]) > 30:
                desc_parts.append(lines[desc_start])
                desc_start += 1
                
            experiences.append({
                "type": "single",
                "title": title,
                "company": company,
                "employment_type": "",
                "dates": line,
                "duration": "",
                "location": location,
                "description": "\n\n".join(desc_parts),
                "skills": []
            })
            i = desc_start
        else:
            i += 1
            
    return experiences

def parse_linkedin_experience(html_content):
    """Main parsing entry point with a three-tiered fallback strategy."""
    soup = BeautifulSoup(html_content, 'lxml')
    
    # Tier 1: Modern Flagship Compiled DOM Parser
    print("Attempting Tier 1 parser (Modern Flagship DOM)...")
    experiences = parse_modern_compiled_experience(soup)
    if experiences:
        print(f"Tier 1 parser succeeded! Found {len(experiences)} entries.")
        return experiences
        
    # Tier 2: Standard LinkedIn DOM Parser
    print("Tier 1 parser returned no results. Trying Tier 2 parser (Standard DOM)...")
    experiences = parse_visually_hidden_experience(soup)
    if experiences:
        print(f"Tier 2 parser succeeded! Found {len(experiences)} entries.")
        return experiences
        
    # Tier 3: Text Heuristics Fallback
    print("Tier 2 parser returned no results. Running Tier 3 parser (Heuristic Fallback)...")
    text_content = soup.get_text()
    experiences = parse_raw_text_heuristics(text_content)
    if experiences:
        print(f"Tier 3 parser succeeded! Found {len(experiences)} entries.")
        return experiences
        
    return []

def format_to_markdown(experiences):
    """Format parsed experience data into a beautiful, premium Markdown document."""
    md = []
    md.append("# LinkedIn Experience Details\n")
    md.append("Parsed successfully from your LinkedIn profile.\n")
    md.append("--- \n")
    
    for exp in experiences:
        if exp["type"] == "nested":
            company_header = f"## 🏢 {exp['company']}"
            if exp.get('employment_type') or exp.get('overall_duration'):
                details = []
                if exp.get('employment_type'):
                    details.append(exp['employment_type'])
                if exp.get('overall_duration'):
                    details.append(exp['overall_duration'])
                company_header += f" *({', '.join(details)})*"
            md.append(company_header)
            
            if exp.get('location'):
                md.append(f"📍 *{exp['location']}*\n")
            md.append("")
            
            for role in exp["roles"]:
                md.append(f"### 💼 {role['title']}")
                
                meta = []
                if role['dates']:
                    meta.append(f"**Dates**: {role['dates']}")
                if role['duration']:
                    meta.append(f"**Duration**: {role['duration']}")
                if role['location']:
                    meta.append(f"**Location / Style**: {role['location']}")
                if meta:
                    md.append(" | ".join(meta) + "\n")
                    
                if role['description']:
                    md.append(f"{role['description']}\n")
                    
                if role['skills']:
                    md.append(f"**Key Skills**: " + ", ".join([f"`{s}`" for s in role['skills']]) + "\n")
                    
                md.append("---")
            md.append("")
        else:
            md.append(f"## 💼 {exp['title']}")
            
            company_str = f"🏢 **{exp['company']}**"
            if exp['employment_type']:
                company_str += f" ({exp['employment_type']})"
            md.append(company_str + "\n")
            
            meta = []
            if exp['dates']:
                meta.append(f"**Dates**: {exp['dates']}")
            if exp['duration']:
                meta.append(f"**Duration**: {exp['duration']}")
            if exp['location']:
                meta.append(f"**Location**: {exp['location']}")
            if meta:
                md.append(" | ".join(meta) + "\n")
                
            if exp['description']:
                md.append(f"{exp['description']}\n")
                
            if exp['skills']:
                md.append(f"**Key Skills**: " + ", ".join([f"`{s}`" for s in exp['skills']]) + "\n")
                
            md.append("--- \n")
            
    return "\n".join(md)

def run_parser_on_file(input_filepath, output_json_path, output_md_path):
    """Run parser on file and save results."""
    if not os.path.exists(input_filepath):
        print(f"Error: Input file '{input_filepath}' not found.")
        return False
        
    print(f"Reading and parsing {input_filepath}...")
    with open(input_filepath, 'r', encoding='utf-8') as f:
        html_content = f.read()
        
    experiences = parse_linkedin_experience(html_content)
    
    if not experiences:
        print("Warning: No experience items could be parsed. Check HTML structure.")
        return False
        
    print(f"Successfully parsed {len(experiences)} experience entries!")
    
    # Save as JSON
    with open(output_json_path, 'w', encoding='utf-8') as f:
        json.dump(experiences, f, indent=4, ensure_ascii=False)
    print(f"Saved structured JSON to {output_json_path}")
    
    # Save as Markdown
    md_content = format_to_markdown(experiences)
    with open(output_md_path, 'w', encoding='utf-8') as f:
        f.write(md_content)
    print(f"Saved premium Markdown to {output_md_path}")
    
    return True

def get_most_recent_job_dates(experiences):
    """Extract the dates string of the most recent job."""
    if not experiences:
        return None
    first_exp = experiences[0]
    if first_exp["type"] == "nested":
        if first_exp.get("roles"):
            return first_exp["roles"][0].get("dates")
    else:
        return first_exp.get("dates")
    return None

def parse_start_date(dates_str):
    """Parse start date string into (year, month)."""
    if not dates_str:
        return None
        
    # Split by delimiters like "-", "—", "–", "to"
    parts = re.split(r'[-–—]|to', dates_str)
    start_str = clean_text(parts[0])
    
    # Map months
    month_map = {
        'jan': 1, 'feb': 2, 'mar': 3, 'apr': 4, 'may': 5, 'jun': 6,
        'jul': 7, 'aug': 8, 'sep': 9, 'oct': 10, 'nov': 11, 'dec': 12,
        'january': 1, 'february': 2, 'march': 3, 'april': 4, 'june': 6,
        'july': 7, 'august': 8, 'september': 9, 'october': 10, 'november': 11, 'december': 12
    }
    
    words = [w.lower() for w in start_str.split()]
    year = None
    month = 1 # Default to January if only year is specified
    
    for word in words:
        if word.isdigit() and len(word) == 4:
            year = int(word)
        elif word in month_map:
            month = month_map[word]
            
    if year is None:
        # Regex search for year
        match = re.search(r'\b(19|20)\d{2}\b', start_str)
        if match:
            year = int(match.group(0))
            
    if year is None:
        return None
        
    return year, month

def is_less_than_3_months_ago(year, month):
    """Check if a year/month started less than 3 months ago from today."""
    from datetime import datetime
    today = datetime.now()
    diff_months = (today.year - year) * 12 + (today.month - month)
    return diff_months < 3 and diff_months >= 0

def get_previous_job_details(experiences):
    """
    Extract the previous company, role, and duration.
    This corresponds to the second chronological company block (experiences[1]).
    """
    prev_details = {
        "prev_company": "",
        "prev_position": "",
        "prev_duration": ""
    }
    
    if len(experiences) < 2:
        return prev_details
        
    prev_exp = experiences[1]
    
    if prev_exp["type"] == "nested":
        prev_details["prev_company"] = prev_exp.get("company", "")
        prev_details["prev_duration"] = prev_exp.get("overall_duration", "")
        if prev_exp.get("roles"):
            prev_details["prev_position"] = prev_exp["roles"][0].get("title", "")
    else:
        prev_details["prev_company"] = prev_exp.get("company", "")
        prev_details["prev_position"] = prev_exp.get("title", "")
        prev_details["prev_duration"] = prev_exp.get("duration") or prev_exp.get("dates", "")
        
    return prev_details

def get_recent_job_details(experiences):
    """
    Analyze the most recent job.
    Returns a dictionary containing:
    - result: 'yes' or 'no'
    - company: Company Name
    - position: Job Title
    - prev_company: Previous Company Name
    - prev_position: Previous Job Title
    - prev_duration: Previous Job Duration
    """
    details = {
        "result": "no",
        "company": "",
        "position": "",
        "prev_company": "",
        "prev_position": "",
        "prev_duration": ""
    }
    if not experiences:
        return details
        
    first_exp = experiences[0]
    
    # Extract company and position
    if first_exp["type"] == "nested":
        details["company"] = first_exp.get("company", "")
        if first_exp.get("roles"):
            role = first_exp["roles"][0]
            details["position"] = role.get("title", "")
            dates_str = role.get("dates")
        else:
            dates_str = None
    else:
        details["company"] = first_exp.get("company", "")
        details["position"] = first_exp.get("title", "")
        dates_str = first_exp.get("dates")
        
    if not dates_str:
        return details
        
    start_date = parse_start_date(dates_str)
    if not start_date:
        return details
        
    year, month = start_date
    if is_less_than_3_months_ago(year, month):
        details["result"] = "yes"
        # Extract previous company details only if result is 'yes'
        prev = get_previous_job_details(experiences)
        details.update(prev)
        
    return details

def evaluate_recent_job(experiences):
    """
    Check if the most recent job started less than 3 months ago.
    Returns 'yes' if true, else 'no'.
    """
    return get_recent_job_details(experiences)["result"]

def extract_name_from_html(soup):
    """Extract candidate name from HTML title tags."""
    title_tag = soup.find('title')
    if title_tag:
        title_text = title_tag.get_text()
        parts = title_text.split('|')
        name = parts[0].strip()
        if ":" in name:
            name = name.split(":")[0].strip()
        return name
    return "Unknown Candidate"

def parse_duration_str_to_months(duration_str, dates_str=None):
    """
    Parse duration strings (e.g., "1 yr 9 mos", "3 mos", "2 yrs") into integer months.
    If duration_str is missing/empty, calculate month delta from dates_str (e.g. "Jan 2026 - Present").
    """
    if not duration_str and dates_str:
        start_date = parse_start_date(dates_str)
        if start_date:
            year, month = start_date
            end_year, end_month = None, None
            parts = re.split(r'[-–—]|to', dates_str)
            if len(parts) > 1:
                end_str = clean_text(parts[1]).lower()
                if "present" in end_str:
                    from datetime import datetime
                    today = datetime.now()
                    end_year, end_month = today.year, today.month
                else:
                    end_date = parse_start_date(end_str)
                    if end_date:
                        end_year, end_month = end_date
            if not end_year:
                from datetime import datetime
                today = datetime.now()
                end_year, end_month = today.year, today.month
                
            diff_months = (end_year - year) * 12 + (end_month - month)
            return max(0, diff_months)
        return 0
        
    if not duration_str:
        return 0
        
    duration_str = duration_str.lower()
    
    # Extract years: E.g., "1 yr", "3 yrs"
    years_match = re.search(r'(\d+)\s*yr', duration_str)
    years = int(years_match.group(1)) if years_match else 0
    
    # Extract months: E.g., "9 mos", "1 mo"
    months_match = re.search(r'(\d+)\s*mo', duration_str)
    months = int(months_match.group(1)) if months_match else 0
    
    return years * 12 + months

def evaluate_monitoring_qualification(experiences, name, target_url):
    """
    Evaluates qualification: Current company tenure <= 3 months.
    Returns: A dictionary of the qualifying payload if qualified, else None.
    """
    if not experiences:
        return None
        
    first_exp = experiences[0]
    
    current_company = ""
    current_role = ""
    current_duration_str = ""
    current_dates_str = ""
    
    if first_exp["type"] == "nested":
        current_company = first_exp.get("company", "")
        current_duration_str = first_exp.get("overall_duration", "")
        if first_exp.get("roles"):
            role = first_exp["roles"][0]
            current_role = role.get("title", "")
            current_dates_str = role.get("dates", "")
            if not current_duration_str:
                current_duration_str = role.get("duration", "")
    else:
        current_company = first_exp.get("company", "")
        current_role = first_exp.get("title", "")
        current_duration_str = first_exp.get("duration") or first_exp.get("dates", "")
        current_dates_str = first_exp.get("dates", "")
        
    current_tenure_months = parse_duration_str_to_months(current_duration_str, current_dates_str)
    
    if current_tenure_months > 3:
        print(f"[-] Profile '{name}' does not qualify. Current tenure: {current_tenure_months} months (> 3 months).")
        return None
        
    print(f"[+] Profile '{name}' QUALIFIED! Current tenure: {current_tenure_months} months (<= 3 months).")
    
    prev_company = ""
    prev_role = ""
    prev_duration_str = ""
    prev_dates_str = ""
    
    if len(experiences) > 1:
        prev_exp = experiences[1]
        if prev_exp["type"] == "nested":
            prev_company = prev_exp.get("company", "")
            prev_duration_str = prev_exp.get("overall_duration", "")
            if prev_exp.get("roles"):
                role = prev_exp["roles"][0]
                prev_role = role.get("title", "")
                prev_dates_str = role.get("dates", "")
                if not prev_duration_str:
                    prev_duration_str = role.get("duration", "")
        else:
            prev_company = prev_exp.get("company", "")
            prev_role = prev_exp.get("title", "")
            prev_duration_str = prev_exp.get("duration") or prev_exp.get("dates", "")
            prev_dates_str = prev_exp.get("dates", "")
            
    prev_tenure_months = parse_duration_str_to_months(prev_duration_str, prev_dates_str)
    
    output_text = f"""Name: {name}

New Company: {current_company}

New Role: {current_role}

Time at New Company (months): {current_tenure_months}

Previous Company: {prev_company}

Previous Role: {prev_role}

Time at Previous Company (months): {prev_tenure_months}"""

    output = {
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
    
    return output

if __name__ == "__main__":
    import sys
    input_file = "experience.html"
    if len(sys.argv) > 1:
        input_file = sys.argv[1]
    run_parser_on_file(input_file, "experience.json", "experience.md")
