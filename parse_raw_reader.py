import requests
import re
from bs4 import BeautifulSoup

url = "https://erovault.xyz/comic-reader/Forbidden%20Desire%2011-31%20%E2%80%93%20Remake%20%5BCrazydad3D%5D?chapter=1"
res = requests.get(url, headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"})
print("HTML length:", len(res.text))

soup = BeautifulSoup(res.text, "html.parser")
scripts = soup.find_all("script")
print(f"Total script tags: {len(scripts)}")
for i, s in enumerate(scripts):
    if s.get("src"):
        print(f"Script {i} src:", s["src"])
    elif s.string:
        print(f"Script {i} inline (len={len(s.string)}):", s.string[:150])

# Check all images / links / attributes in HTML
all_srcs = re.findall(r'(?:src|data-src|href|url)=["\']([^"\']+)["\']', res.text)
print("All URLs found in HTML attributes:", len(all_srcs))
for s in all_srcs[:30]:
    print(" -", s)
