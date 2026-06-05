from bs4 import BeautifulSoup
import re

with open('experience.html', 'r', encoding='utf-8') as f:
    soup = BeautifulSoup(f.read(), 'lxml')

# Find the "Experience" header element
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

if exp_header:
    print("Found Experience Section! Let's traverse downwards...")
    # Let's find the main container of the experience section
    # Typically, the experience list is inside a div sibling of the header's parent
    parent_container = exp_header.find_parent('div', class_=lambda c: c and '_1074d197' in str(c))
    if not parent_container:
        # Fall back to going up 3 levels
        parent_container = exp_header.parent.parent.parent

    print(f"Parent Container: tag={parent_container.name}, class={parent_container.get('class')}")
    
    # Let's list all elements inside this parent container
    # We want to find each individual experience block
    # Let's find all divs that have a specific parent class or are direct children
    print("\n--- Children of parent container ---")
    children = parent_container.find_all('div', recursive=False)
    print(f"Found {len(children)} direct children divs.")
    
    # Let's search for all lists or items inside
    # Find all divs or lists containing company entries
    entries = parent_container.find_all(class_=lambda c: c and 'entity-collection-item' in str(c))
    if not entries:
        # Try finding elements with class containing 'entity'
        entries = parent_container.find_all(class_=lambda c: c and '_15bdf5e9' in str(c))
        
    print(f"Found {len(entries)} company/experience entry blocks.")
    for idx, entry in enumerate(entries):
        print(f"\n--- ENTRY {idx+1} ---")
        # Dump all text from this entry, preserving structure
        lines = [line.strip() for line in entry.get_text('\n').split('\n') if line.strip()]
        print("Text Lines:")
        for line in lines:
            print(f"  - {line}")
            
        # Check if there is a sublist under this entry
        sublist = entry.find('ul')
        if sublist:
            print("  [Sublist of roles found]")
            sub_items = sublist.find_all('li', recursive=False)
            print(f"  Found {len(sub_items)} sub-roles in this entry.")
            for sub_idx, sub_item in enumerate(sub_items):
                print(f"    Role {sub_idx+1}:")
                sub_lines = [line.strip() for line in sub_item.get_text('\n').split('\n') if line.strip()]
                for s_line in sub_lines:
                    print(f"      * {s_line}")
else:
    print("Experience header not found!")
