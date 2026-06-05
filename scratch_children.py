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
    parent_container = exp_header.find_parent('div', class_=lambda c: c and '_1074d197' in str(c))
    if not parent_container:
        parent_container = exp_header.parent.parent.parent
        
    print(f"Parent Container: tag={parent_container.name}, class={parent_container.get('class')}")
    
    children = parent_container.find_all('div', recursive=False)
    print(f"Direct children count: {len(children)}")
    for i, child in enumerate(children):
        print(f"\n--- CHILD {i+1} ---")
        print(f"Tag: {child.name}, class={child.get('class')}")
        # Print lines of text inside this child
        lines = [line.strip() for line in child.get_text('\n').split('\n') if line.strip()]
        print(f"Lines count: {len(lines)}")
        print("First 8 lines:")
        for line in lines[:8]:
            print(f"  * {line}")
            
        # Check for nested uls
        uls = child.find_all('ul')
        print(f"Nested uls count: {len(uls)}")
        for u_idx, ul in enumerate(uls):
            print(f"  ul {u_idx+1} class={ul.get('class')}, items count={len(ul.find_all('li'))}")
else:
    print("Experience header not found!")
