import requests
import re
from bs4 import BeautifulSoup

url = "https://erovault.xyz"
res = requests.get(url, headers={"User-Agent": "Mozilla/5.0"})
print("Status:", res.status_code)

soup = BeautifulSoup(res.text, "html.parser")
links = soup.find_all("a", href=True)
comic_links = [l['href'] for l in links if '/comics1/' in l['href']]
print("Found comic links count:", len(set(comic_links)))
for link in list(set(comic_links))[:10]:
    print("Comic:", link)

# Also check for images or scripts
scripts = soup.find_all("script")
print("Found scripts:", len(scripts))
for s in scripts:
    if s.string and "NEXT_DATA" in s.string:
        print("Found Next.js data!")
