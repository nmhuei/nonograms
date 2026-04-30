import requests
from bs4 import BeautifulSoup
import re
import json
import time
import random
import logging
import os

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

class NonogramSolver:
    """
    Ported directly from extension/solver.js
    Implements a DP-based solver with backtracking.
    """
    def __init__(self, rows, columns):
        self.rows = rows
        self.columns = columns
        self.height = len(rows)
        self.width = len(columns)
        # 0: unknown, 1: filled, -1: empty
        self.grid = [0] * (self.height * self.width)
        self.cell_scores = [0] * (self.height * self.width)
        self.calculate_cell_scores()

    def calculate_cell_scores(self):
        row_weights = [sum(r) + len(r) - 1 for r in self.rows]
        col_weights = [sum(c) + len(c) - 1 for c in self.columns]
        for r in range(self.height):
            for c in range(self.width):
                self.cell_scores[r * self.width + c] = row_weights[r] + col_weights[c]

    def get_cell(self, r, c): return self.grid[r * self.width + c]
    def set_cell(self, r, c, v): self.grid[r * self.width + c] = v

    def solve(self):
        dirty_rows = set(range(self.height))
        dirty_cols = set(range(self.width))

        while dirty_rows or dirty_cols:
            if dirty_rows:
                rows_to_process = list(dirty_rows)
                dirty_rows.clear()
                for r in rows_to_process:
                    changed = self.solve_line(r, True)
                    if changed is None: return None # Contradiction
                    for c in changed: dirty_cols.add(c)

            if dirty_cols:
                cols_to_process = list(dirty_cols)
                dirty_cols.clear()
                for c in cols_to_process:
                    changed = self.solve_line(c, False)
                    if changed is None: return None # Contradiction
                    for r in changed: dirty_rows.add(r)

        if 0 not in self.grid:
            return self.get_formatted_grid()
        
        return self.backtrack()

    def solve_line(self, index, is_row):
        length = self.width if is_row else self.height
        line = [0] * length
        for i in range(length):
            line[i] = self.get_cell(index, i) if is_row else self.get_cell(i, index)

        hints = self.rows[index] if is_row else self.columns[index]
        res = self.get_dp(line, hints)
        if res is None: return None

        changed_indices = []
        new_line = res['new_line']
        for i in range(length):
            if line[i] == 0 and new_line[i] != 0:
                if is_row: self.set_cell(index, i, new_line[i])
                else: self.set_cell(i, index, new_line[i])
                changed_indices.append(i)
        return changed_indices

    def get_dp(self, line, hints):
        n = len(line)
        m = len(hints)
        
        dp = [0] * ((n + 1) * (m + 1))
        def get_idx(i, j): return i * (m + 1) + j

        dp[get_idx(0, 0)] = 1
        for i in range(1, n + 1):
            for j in range(m + 1):
                # Try white
                if line[i - 1] != 1 and dp[get_idx(i - 1, j)]:
                    dp[get_idx(i, j)] = 1
                # Try black block
                if j > 0:
                    h_len = hints[j - 1]
                    if i >= h_len:
                        can_place = True
                        for k in range(i - h_len, i):
                            if line[k] == -1:
                                can_place = False
                                break
                        if can_place:
                            if i == h_len and j == 1:
                                dp[get_idx(i, j)] = 1
                            elif i > h_len and line[i - h_len - 1] != 1 and dp[get_idx(i - h_len - 1, j - 1)]:
                                dp[get_idx(i, j)] = 1

        if not dp[get_idx(n, m)]: return None

        can_be_black = [0] * n
        can_be_white = [0] * n
        suffix = [0] * ((n + 1) * (m + 1))
        suffix[get_idx(n, m)] = 1

        for i in range(n - 1, -1, -1):
            for j in range(m + 1):
                if line[i] != 1 and suffix[get_idx(i + 1, j)] and dp[get_idx(i, j)]:
                    suffix[get_idx(i, j)] = 1
                    can_be_white[i] = 1
                if j < m:
                    h_len = hints[j]
                    if i + h_len <= n:
                        can_place = True
                        for k in range(i, i + h_len):
                            if line[k] == -1:
                                can_place = False
                                break
                        if can_place:
                            next_pos = i + h_len
                            if next_pos == n and j == m - 1 and dp[get_idx(i, j)]:
                                suffix[get_idx(i, j)] = 1
                                for k in range(i, next_pos): can_be_black[k] = 1
                            elif next_pos < n and line[next_pos] != 1 and suffix[get_idx(next_pos + 1, j + 1)] and dp[get_idx(i, j)]:
                                suffix[get_idx(i, j)] = 1
                                for k in range(i, next_pos): can_be_black[k] = 1

        new_line = [0] * n
        for i in range(n):
            if can_be_black[i] and not can_be_white[i]: new_line[i] = 1
            elif not can_be_black[i] and can_be_white[i]: new_line[i] = -1
        return {'new_line': new_line}

    def backtrack(self):
        best_idx = -1
        max_score = -1

        for i in range(len(self.grid)):
            if self.grid[i] == 0:
                if self.cell_scores[i] > max_score:
                    max_score = self.cell_scores[i]
                    best_idx = i

        if best_idx == -1: return None

        for val in [1, -1]:
            backup = list(self.grid)
            self.grid[best_idx] = val
            res = self.solve()
            if res: return res
            self.grid = backup

        return None

    def get_formatted_grid(self):
        res = []
        for r in range(self.height):
            res.append(self.grid[r * self.width : (r + 1) * self.width])
        return res

class NonogramAutoSolver:
    def __init__(self, username, password):
        self.username = username
        self.password = password
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36'
        })
        self.user_id = 0
        self.user_pwd_hash = ""

    def login(self):
        logger.info(f"Logging in as {self.username}...")
        try:
            self.session.get('https://www.nonograms.org/auth')
            payload = {'login': self.username, 'password': self.password, 'is_ajax': '1'}
            response = self.session.post('https://www.nonograms.org/auth', data=payload)
            if "success" in response.text.lower() or self.session.cookies.get('usrid'):
                self.user_id = self.session.cookies.get('usrid')
                logger.info("Login successful!")
                return True
            return False
        except Exception as e:
            logger.error(f"Login error: {e}")
            return False

    def extract_clues_from_d(self, html, puzzle_id):
        """
        Extract clues from the 'd' array. This is the logic used by the site
        to generate the DOM elements the extension interacts with.
        """
        d_match = re.search(r'var d\s*=\s*(\[\[.*?\]\]);', html)
        if not d_match: return None
        
        d = json.loads(d_match.group(1))
        
        # Dimensions logic from nonogram.min.062.js
        # We use d[0][3] as the modulo if available, or a default
        mod = d[0][3] if len(d[0]) > 3 else 252
        
        width = (d[1][0] % d[1][3]) + (d[1][1] % d[1][3]) - (d[1][2] % d[1][3])
        height = (d[2][0] % d[2][3]) + (d[2][1] % d[2][3]) - (d[2][2] % d[2][3])
        num_colors = (d[3][0] % d[3][3]) + (d[3][1] % d[3][3]) - (d[3][2] % d[3][3])
        
        # Decode Grid E (the solution) to get clues N and O
        V = num_colors + 5
        num_blocks = (d[V][0] % d[V][3]) * (d[V][0] % d[V][3]) + (d[V][1] % d[V][3]) * 2 + (d[V][2] % d[V][3])
        Ia = d[V+1]
        
        target_grid = [[0 for _ in range(width)] for _ in range(height)]
        for x in range(V + 2, V + 2 + num_blocks):
            v_start = d[x][0] - Ia[0] - 1
            length = d[x][1] - Ia[1]
            color = d[x][2] - Ia[2]
            row = d[x][3] - Ia[3] - 1
            for i in range(v_start, v_start + length):
                if 0 <= row < height and 0 <= i < width:
                    target_grid[row][i] = color

        # Generate clues from target_grid
        rows_clues = []
        for r in range(height):
            hints = []
            curr_len = 0
            for c in range(width):
                if target_grid[r][c] > 0:
                    curr_len += 1
                else:
                    if curr_len > 0: hints.append(curr_len)
                    curr_len = 0
            if curr_len > 0: hints.append(curr_len)
            rows_clues.append(hints)

        cols_clues = []
        for c in range(width):
            hints = []
            curr_len = 0
            for r in range(height):
                if target_grid[r][c] > 0:
                    curr_len += 1
                else:
                    if curr_len > 0: hints.append(curr_len)
                    curr_len = 0
            if curr_len > 0: hints.append(curr_len)
            cols_clues.append(hints)

        return {
            'id': puzzle_id,
            'width': width,
            'height': height,
            'rows': rows_clues,
            'cols': cols_clues,
            'solution': target_grid
        }

    def encode_for_submit(self, grid, rows_clues, cols_clues):
        def ma(b): return chr(b + (47 if b <= 10 else 54 if b <= 36 else 60))
        
        raw = ""
        for r in range(len(grid)):
            for c in range(len(grid[0])):
                raw += ma(grid[r][c] + 2 if grid[r][c] != -1 else 1)
        
        # Hints state (always mark as solved)
        for r in range(len(rows_clues)):
            for _ in range(len(rows_clues[r])): raw += ma(2)
        for c in range(len(cols_clues)):
            for _ in range(len(cols_clues[c])): raw += ma(2)

        # RLE
        encoded = ""
        if raw:
            cnt = 1
            for i in range(len(raw)-1):
                if raw[i] == raw[i+1] and cnt < 62: cnt += 1
                else:
                    encoded += ma(cnt) + raw[i]
                    cnt = 1
            encoded += ma(cnt) + raw[-1]
            
        return f"1:{int(time.time())}:{random.randint(45,90)}:{encoded}:3."

    def process_puzzle(self, puzzle_url):
        logger.info(f"Processing {puzzle_url}...")
        try:
            puzzle_id = re.search(r'/i/(\d+)', puzzle_url).group(1)
            resp = self.session.get(puzzle_url)
            puzzle_data = self.extract_clues_from_d(resp.text, puzzle_id)
            if not puzzle_data:
                logger.error("Failed to extract clues.")
                return False

            # Save clues.json in clues/ directory
            os.makedirs("clues", exist_ok=True)
            with open(f"clues/clues_{puzzle_id}.json", 'w') as f:
                json.dump(puzzle_data, f, indent=2)
            logger.info(f"Saved clues/clues_{puzzle_id}.json")

            # Solve using the Extension Solver logic
            logger.info("Solving using extension solver logic...")
            solver = NonogramSolver(puzzle_data['rows'], puzzle_data['cols'])
            solution = solver.solve()
            
            if not solution:
                logger.error("Solver failed to find a solution.")
                return False

            # Save solution data in solutions/ directory
            os.makedirs("solutions", exist_ok=True)
            solution_data = {
                'id': puzzle_id,
                'width': puzzle_data['width'],
                'height': puzzle_data['height'],
                'grid': solution
            }
            with open(f"solutions/solution_{puzzle_id}.json", 'w') as f:
                json.dump(solution_data, f, indent=2)
            logger.info(f"Saved solutions/solution_{puzzle_id}.json")

            # Prepare submission credentials
            uid_match = re.search(r'var usrid\s*=\s*(\d+)', resp.text)
            pwd_match = re.search(r'var usrpwd\s*=\s*["\']([^"\']+)["\']', resp.text)
            usrid = uid_match.group(1) if uid_match else "0"
            usrpwd = pwd_match.group(1) if pwd_match else ""

            encoded = self.encode_for_submit(solution, puzzle_data['rows'], puzzle_data['cols'])
            
            # Submit
            solve_url = "https://www.nonograms.org/public/nonograms/solve.php"
            params = {
                'id': puzzle_id,
                'time': encoded.split(':')[2],
                'user': usrid,
                'url': puzzle_url,
                'usrpwd': usrpwd,
                'rand': random.random()
            }
            res = self.session.get(solve_url, params=params)
            if "[response]OK[/response]" in res.text:
                logger.info(f"Puzzle {puzzle_id} solved and submitted!")
                return True
            else:
                logger.warning(f"Submission result: {res.text}")
                return False
        except Exception as e:
            logger.error(f"Error processing puzzle: {e}")
            return False

def main():
    bot = NonogramAutoSolver("huei", "123456789")
    if not bot.login():
        logger.warning("Proceeding without login (results might not be saved to account)")

    # Example: Crawl a category or use a list of URLs
    category = "https://www.nonograms.org/nonograms?size=1"
    resp = bot.session.get(category)
    soup = BeautifulSoup(resp.text, 'html.parser')
    links = soup.find_all('a', href=re.compile(r'/nonograms/i/\d+'))
    
    puzzle_urls = []
    for link in links:
        url = link['href']
        if not url.startswith('http'):
            url = "https://www.nonograms.org" + url
        if url not in puzzle_urls: puzzle_urls.append(url)
    
    logger.info(f"Found {len(puzzle_urls)} puzzles to solve.")
    
    for url in puzzle_urls[:10]: # Limit to 10 for testing
        bot.process_puzzle(url)
        time.sleep(random.uniform(3, 7))

if __name__ == "__main__":
    main()
