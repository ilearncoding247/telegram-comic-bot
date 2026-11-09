import requests
import json
import re
from bs4 import BeautifulSoup

url = "https://erovault.xyz/comic-reader/Forbidden%20Desire%2011-31%20%E2%80%93%20Remake%20%5BCrazydad3D%5D?chapter=1"
res = requests.get(url, headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"})
print("Reader HTTP Status:", res.status_code)

soup = BeautifulSoup(res.text, "html.parser")
script = soup.find("script", id="__NEXT_DATA__")

if script:
    data = json.loads(script.string)
    print("Found __NEXT_DATA__!")
    dump_str = json.dumps(data, indent=2)
    with open("next_data_dump.json", "w", encoding="utf-8") as f:
        f.write(dump_str)
    
    img_urls = re.findall(r'https?://[^\s\"\'\>]+\.(?:jpg|jpeg|png|webp)', dump_str)
    print(f"Found {len(img_urls)} image URLs in __NEXT_DATA__:")
    for u in img_urls[:20]:
        print("  -", u)
else:
    print("No __NEXT_DATA__ found.")

# Also inspect the main comic page (non-reader)
comic_page_url = "https://erovault.xyz/comics1/Forbidden%20Desire%2011-31%20%E2%80%93%20Remake%20%5BCrazydad3D%5D"
res2 = requests.get(comic_page_url, headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"})
soup2 = BeautifulSoup(res2.text, "html.parser")
script2 = soup2.find("script", id="__NEXT_DATA__")
if script2:
    data2 = json.loads(script2.string)
    with open("comic_page_dump.json", "w", encoding="utf-8") as f:
        json.dump(data2, f, indent=2)
    img_urls2 = re.findall(r'https?://[^\s\"\'\>]+\.(?:jpg|jpeg|png|webp)', json.dumps(data2))
    print(f"\nFound {len(img_urls2)} image URLs in comic page __NEXT_DATA__:")
    for u in img_urls2[:20]:
        print("  -", u)
