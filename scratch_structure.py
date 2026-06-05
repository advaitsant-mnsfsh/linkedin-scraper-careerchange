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
    # Try searching for text within elements
    found = soup.find_all(string=re.compile(r'^Experience$', re.IGNORECASE))
    if found:
        exp_header = found[0].parent

if exp_header:
    print(f"Found Experience Header: tag={exp_header.name}, class={exp_header.get('class')}")
    
    # Traverse upwards to find a container that has siblings
    curr = exp_header
    for i in range(5):
        curr = curr.parent
        print(f"Parent Level {i+1}: name={curr.name}, class={curr.get('class')}")
        
        # Look for sibling lists (ul or divs containing items)
        siblings = curr.find_all_next(['ul', 'ol', 'div'])
        lists = [s for s in siblings if s.name in ['ul', 'ol']][:3]
        if lists:
            print(f"  Found {len(lists)} sibling lists at this level:")
            for l_idx, l in enumerate(lists):
                items = l.find_all('li')
                print(f"    List {l_idx+1}: tag={l.name}, class={l.get('class')}, item_count={len(items)}")
                for item_idx, item in enumerate(items[:3]):
                    print(f"      Item {item_idx+1}: tag={item.name}, class={item.get('class')}")
                    # Print all clean lines of text inside the item
                    item_lines = [line.strip() for line in item.get_text('\n').split('\n') if line.strip()]
                    print(f"        Lines: {item_lines[:6]}")
else:
    print("Experience header not found by exact text!")
