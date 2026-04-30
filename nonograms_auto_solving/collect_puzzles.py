import requests
from bs4 import BeautifulSoup
import re
import time
import logging

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(message)s')
logger = logging.getLogger(__name__)

def get_puzzle_ids(base_url, page_num):
    url = f"{base_url}/p/{page_num}"
    try:
        response = requests.get(url, headers={'User-Agent': 'Mozilla/5.0'}, timeout=10)
        if response.status_code != 200: return []
        soup = BeautifulSoup(response.text, 'html.parser')
        links = soup.find_all('a', href=re.compile(r'/nonograms/i/\d+'))
        return list(set(re.search(r'/i/(\d+)', l['href']).group(1) for l in links))
    except Exception as e:
        logger.error(f"Error on {url}: {e}")
        return []

def main():
    categories = [
        "https://www.nonograms.org/nonograms",  # B&W
        "https://www.nonograms.org/nonograms2", # Color
        "https://www.nonograms.org/nonograms3"  # Big Color
    ]
    
    output_file = "puzzles.txt"
    pages_per_cat = 4000 # ~100,000 puzzles total
    all_ids = set()
    
    # Load existing IDs to avoid duplicates if re-running
    try:
        with open(output_file, 'r') as f:
            for line in f:
                all_ids.add(line.strip())
    except FileNotFoundError:
        pass

    with open(output_file, 'a') as f: # Use 'a' to append
        for cat in categories:
            logger.info(f"Scanning category: {cat}")
            for page in range(1, pages_per_cat + 1):
                ids = get_puzzle_ids(cat, page)
                if not ids: # Stop if we hit a page with no puzzles (end of category)
                    logger.info(f"End of category reached at page {page}")
                    break
                    
                new_count = 0
                for pid in ids:
                    if pid not in all_ids:
                        all_ids.add(pid)
                        f.write(f"{pid}\n")
                        new_count += 1
                
                if page % 10 == 0:
                    logger.info(f"Page {page}: Added {new_count} new IDs. Total unique: {len(all_ids)}")
                
                time.sleep(0.1) # Faster but still polite
                
    logger.info(f"Done! Total unique puzzles collected: {len(all_ids)}")

if __name__ == "__main__":
    main()
