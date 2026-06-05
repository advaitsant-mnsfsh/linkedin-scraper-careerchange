from bs4 import BeautifulSoup

with open('experience.html', 'r', encoding='utf-8') as f:
    soup = BeautifulSoup(f.read(), 'lxml')

# Search for elements containing "Nepathya Social"
targets = soup.find_all(string=lambda text: text and "Nepathya Social" in text)
print(f"Found {len(targets)} elements containing 'Nepathya Social':")

for idx, t in enumerate(targets):
    print(f"\n--- MATCH {idx+1} ---")
    print("Text snippet:", repr(t[:100]))
    
    # Trace parents up to 8 levels
    curr = t
    path = []
    for level in range(8):
        if not curr.parent:
            break
        curr = curr.parent
        path.append(f"{curr.name}.{'.'.join(curr.get('class', []))}" if curr.get('class') else curr.name)
        
    print("DOM Path up:")
    for level, p in enumerate(path):
        print(f"  Level {level+1}: {p}")

print("\n--- Let's list some general headings and lists in the body ---")
# List some h2, h3 or lists inside <main>
main_node = soup.find('main')
if main_node:
    print("Found <main> tag")
    # List first 10 list items
    items = main_node.find_all(['li', 'div'], class_=lambda c: c and any(x in str(c).lower() for x in ['entity', 'item', 'list']))
    print(f"Found {len(items)} elements matching class heuristics inside <main>.")
    for i, item in enumerate(items[:5]):
        print(f"Item {i+1}: tag={item.name}, class={item.get('class')}")
        # Print first few characters of inner text
        print("  Text snippet:", repr(item.get_text()[:150]))
else:
    print("No <main> tag found!")
