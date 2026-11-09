import requests
import json
import re

url = "https://erovault.xyz/comic-reader/Forbidden%20Desire%2011-31%20%E2%80%93%20Remake%20%5BCrazydad3D%5D?chapter=1"
res = requests.get(url, headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"})

# Extract all __next_f strings
chunks = re.findall(r'self\.__next_f\.push\(\[1,\s*"(.*?)"\]\)', res.text, re.DOTALL)
print(f"Total __next_f chunks: {len(chunks)}")

all_found_urls = []
for i, chunk in enumerate(chunks):
    # Unescape escaped quotes and slashes
    clean_chunk = chunk.replace('\\"', '"').replace('\\\\', '\\')
    imgs = re.findall(r'https?://[^\s\"\'\>]+?\.(?:jpg|jpeg|png|webp)', clean_chunk)
    if imgs:
        print(f"Chunk {i} has {len(imgs)} image URLs!")
        for img in imgs:
            if img not in all_found_urls:
                all_found_urls.append(img)

print(f"\nTotal unique image URLs found: {len(all_found_urls)}")
for u in all_found_urls:
    print(" -", u)

# Also check for API fetch endpoints in JS chunks
apis = re.findall(r'https?://[^\s\"\'\>]+/api/[^\s\"\'\>]+', res.text)
print(f"\nAPI Endpoints found: {len(set(apis))}")
for a in set(apis):
    print(" API:", a)
