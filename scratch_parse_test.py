from bs4 import BeautifulSoup
import re
import json

def clean_text(text):
    if not text:
        return ""
    cleaned = re.compile(r'\s+').sub(' ', text)
    return cleaned.strip()

def is_date_range_string(text):
    indicators = [
        r'\b(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]* \d{4}',
        r'\b\d{4} - (Present|\d{4})',
        r'\b\d+ yrs?\b',
        r'\b\d+ mos?\b',
        r'· \d+ yr',
        r'· \d+ mo'
    ]
    return any(re.search(ind, text, re.IGNORECASE) for ind in indicators)

def parse_modern_experience(html_content):
    soup = BeautifulSoup(html_content, 'lxml')
    experiences = []
    
    # 1. Find the "Experience" header element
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
        print("Error: Could not locate 'Experience' header on the page.")
        return []
        
    print(f"Located Experience Header: {exp_header.name}")
    
    # 2. Go up to the major parent section container
    # LinkedIn's experience list section typically wraps the header and entries together
    # Let's traverse upwards until we find the container holding everything.
    parent_container = exp_header.find_parent('div', class_=lambda c: c and any(x in str(c) for x in ['_1074d197', 'ExperienceDetailsSection']))
    if not parent_container:
        # Fall back to going up 3 levels
        parent_container = exp_header.parent.parent.parent
        
    print(f"Section Container: tag={parent_container.name}, class={parent_container.get('class')}")
    
    # 3. Find all entry blocks under this section container.
    # The entries are sibling divs of the header's container.
    # Let's get all direct divs inside the section container.
    children = parent_container.find_all('div', recursive=False)
    
    # We filter out spacers and the header div itself.
    # An entry block will have significant text content (> 1 line) and may contain list items.
    entry_blocks = []
    for child in children:
        child_text = child.get_text().strip()
        # Skip if child is just the header itself
        if "experience" in child_text.lower() and len(child_text) < 15:
            continue
        # Skip if it is empty
        if not child_text:
            continue
        entry_blocks.append(child)
        
    print(f"Found {len(entry_blocks)} entry blocks under Section Container.")
    
    for idx, block in enumerate(entry_blocks):
        print(f"\nParsing Entry Block {idx+1}...")
        # Get all text lines inside this block (excluding nested ul lines so we can parse parent company details separately)
        # We can do this by temporarily removing the nested ul, extracting parent text, then putting it back
        ul_node = block.find('ul')
        if ul_node:
            ul_node_extracted = ul_node.extract()
        else:
            ul_node_extracted = None
            
        parent_lines = [clean_text(line) for line in block.get_text('\n').split('\n') if line.strip()]
        
        # Restore the ul node if extracted
        if ul_node_extracted:
            block.append(ul_node_extracted)
            
        if not parent_lines:
            continue
            
        # The parent_lines contains company info (e.g. ['Nepathya Social', 'Part-time · 1 yr 9 mos', 'Pune District...'])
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
            
        # If there are nested roles under this company
        if ul_node_extracted:
            roles = []
            sub_items = ul_node_extracted.find_all('li', recursive=False)
            print(f"  Nested structure: Found {len(sub_items)} roles under company '{company_name}'")
            
            for s_idx, sub_item in enumerate(sub_items):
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
            # Single role block: the parent lines themselves represent the single role!
            # For a single role, parent_lines contains:
            # 0: Job Title
            # 1: Company + employment type (e.g. "Google · Full-time")
            # 2: Dates / Duration (e.g. "Jan 2021 - Present · 5 yrs 5 mos")
            # 3: Location
            # 4+: Description / Skills
            print(f"  Single role structure under company block '{company_name}'")
            role_info = parse_compiled_role_lines(parent_lines)
            if role_info:
                experiences.append({
                    "type": "single",
                    **role_info
                })
                
    return experiences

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
            # The next element contains the actual skills list, or it is in the same string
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

# Run the test
if __name__ == "__main__":
    with open('experience.html', 'r', encoding='utf-8') as f:
        html = f.read()
        
    exps = parse_modern_experience(html)
    print("\n=======================================================")
    print("PARSED EXPERIENCES RESULTS:")
    print("=======================================================")
    print(json.dumps(exps, indent=4, ensure_ascii=False))
