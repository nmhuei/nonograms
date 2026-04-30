import os
import subprocess
import json
import requests
import urllib.parse
import re
import time
import logging
import random
from bs4 import BeautifulSoup
import sqlite3
from collections import deque
import threading
import queue
import concurrent.futures
from threading import Lock

from rich.console import Console, Group
from rich.table import Table
from rich.live import Live
from rich.layout import Layout
from rich.panel import Panel
from rich.text import Text
from rich.columns import Columns
from rich.align import Align
from rich.progress import Progress, SpinnerColumn, BarColumn, TextColumn
from datetime import datetime

# ==========================================
# CONFIGURATION & BRANDING
# ==========================================
BASE_URL = "https://www.nonograms.org"
SOLVER_BIN = os.path.join(os.path.dirname(__file__), "bin/autono_solver")
DB_FILE = os.path.join(os.path.dirname(__file__), "puzzles.db")
SESSION_COOKIE = "8eec9248a02f968a456928086354be41" 
VERSION = "v2.1 ULTRA PRO"

# Styling
C_HEADER = "bold gold1"
C_SUCCESS = "bold emerald_green"
C_ERROR = "bold bright_red"
C_INFO = "cyan"
C_STAT = "bold sky_blue"

# Logging setup
log_path = os.path.join(os.path.dirname(__file__), "autono.log")
logging.basicConfig(
    level=logging.INFO, 
    format='%(asctime)s | %(levelname)s | %(message)s', 
    handlers=[logging.FileHandler(log_path)]
)
logger = logging.getLogger("autono")
console = Console()

# ==========================================
# THREAD-LOCAL SESSION
# ==========================================
_thread_local = threading.local()

def get_thread_session():
    if not hasattr(_thread_local, "session"):
        s = requests.Session()
        s.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36',
            'Referer': BASE_URL
        })
        if SESSION_COOKIE:
            s.cookies.set("PHPSESSID", SESSION_COOKIE, domain="www.nonograms.org")
        _thread_local.session = s
    return _thread_local.session

class AutoNo:
    def __init__(self, base_delay=0.8, delay_range=0.4):
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36',
            'Referer': BASE_URL
        })
        if SESSION_COOKIE:
            self.session.cookies.set("PHPSESSID", SESSION_COOKIE, domain="www.nonograms.org")
        
        self.base_delay = base_delay
        self.delay_range = delay_range
        
        self.init_db()
        self.start_time = time.time()
        self.activity_log = deque(maxlen=12)
        self.update_queue = queue.Queue()
        self.db_lock = Lock()
        
        # Cache ID đã xử lý để tránh truy vấn DB liên tục
        self.processed_ids = set()
        self.processed_ids_lock = Lock()
        self._load_processed_ids()

        self.stats = {
            "solved": 0, 
            "failed": 0, 
            "total_points": 0,
            "avg_speed": 0.0,
            "last_id": "N/A", 
            "login_status": "OFFLINE",
            "current_action": "Initializing System...",
            "threads_active": 0
        }

    def _load_processed_ids(self):
        with self.db_lock:
            # CHỈ bỏ qua những câu đã nộp bài thành công
            self.cursor.execute("SELECT id FROM puzzles WHERE status = 'submitted'")
            self.processed_ids = {str(row[0]) for row in self.cursor.fetchall()}

    def log_activity(self, message, style="white"):
        timestamp = datetime.now().strftime("%H:%M:%S")
        self.update_queue.put({"type": "log", "message": message, "style": style, "time": timestamp})

    def _internal_log_update(self, message, style="white", timestamp=None):
        if not timestamp: timestamp = datetime.now().strftime("%H:%M:%S")
        full_msg = f"[{timestamp}] {message}"
        
        # Update UI list
        self.activity_log.append(f"[{style}]{full_msg}[/]")
        if len(self.activity_log) > 12: self.activity_log.pop(0)
        
        # Persistent Logging (Skip noise like 'Infiltrating' or 'Synchronizing')
        clean_msg = re.sub(r'\[.*?\]', '', message)
        if not any(noise in clean_msg for noise in ["Infiltrating", "Synchronizing", "Finalizing"]):
            logger.info(clean_msg)
            
        # Console fallback
        if not getattr(self, 'live_active', False):
            console.print(f"[dim]{timestamp}[/] {message}", style=style)

    def init_db(self):
        self.conn = sqlite3.connect(DB_FILE, check_same_thread=False)
        self.conn.execute("PRAGMA journal_mode=WAL") # Tối ưu ghi đồng thời
        self.cursor = self.conn.cursor()
        self.cursor.execute('''
            CREATE TABLE IF NOT EXISTS puzzles (
                id TEXT PRIMARY KEY,
                type TEXT DEFAULT 'bw',
                status TEXT,
                solve_time REAL,
                submitted_at INTEGER
            )
        ''')
        self.conn.commit()

    def mark_solved(self, pid, solve_time, status="solved"):
        with self.db_lock:
            self.cursor.execute(
                "INSERT OR REPLACE INTO puzzles (id, status, solve_time, submitted_at) VALUES (?, ?, ?, ?)",
                (pid, status, solve_time, int(time.time()))
            )
            self.conn.commit()
        # Chỉ đánh dấu là "đã xử lý xong hoàn toàn" nếu đã nộp bài (submitted)
        if status == "submitted":
            with self.processed_ids_lock:
                self.processed_ids.add(str(pid))

    def is_processed(self, pid):
        with self.processed_ids_lock:
            return str(pid) in self.processed_ids

    def get_pending_ids(self, limit=500):
        with self.db_lock:
            # Chỉ lấy các câu 'pending' hoặc 'solved_offline' (nhưng chưa 'submitted')
            # Bỏ qua các câu đã 'failed' để không bị kẹt vòng lặp
            self.cursor.execute(
                "SELECT id FROM puzzles WHERE status IN ('pending', 'solved_only', 'solved_offline') AND type = 'bw' ORDER BY id DESC LIMIT ?",
                (limit,)
            )
            return [r[0] for r in self.cursor.fetchall()]

    # ==========================================
    # PREMIUM UI COMPONENTS
    # ==========================================
    def make_header(self):
        grid = Table.grid(expand=True)
        grid.add_column(justify="left", ratio=1)
        grid.add_column(justify="center", ratio=1)
        grid.add_column(justify="right", ratio=1)
        
        grid.add_row(
            Text(f" 🛰️ SYS: ONLINE | {VERSION}", style="dim white"),
            Text("AUTONO - NEURAL SOLVER CORE", style=C_HEADER),
            Text(datetime.now().strftime("%Y-%m-%d %H:%M:%S"), style="dim white"),
        )
        return Panel(grid, style="white on grey11")

    def make_stats_panel(self):
        uptime = str(datetime.now() - datetime.fromtimestamp(self.start_time)).split('.')[0]
        table = Table(show_header=False, box=None, padding=(0, 1))
        table.add_row("🔑 [dim]Session:[/]", f"[bold]{self.stats['login_status']}[/]")
        table.add_row("⏱️ [dim]Uptime:[/]", f"[bold cyan]{uptime}[/]")
        table.add_row("🎯 [dim]Success Rate:[/]", f"[bold green]{self.stats['solved']}[/] / [bold red]{self.stats['failed']}[/]")
        table.add_row("⚡ [dim]Avg Speed:[/]", f"[bold yellow]{self.stats['avg_speed']:.2f}s[/]")
        table.add_row("🧵 [dim]Active Workers:[/]", f"[bold magenta]{self.stats.get('threads_active', 0)}[/]")
        return Panel(table, title="[bold cyan]System Metrics[/]", border_style="cyan")

    def make_performance_panel(self):
        points = self.stats["solved"] * 10
        content = Align.center(
            Group(
                Text(f"\n{self.stats['solved']}", style="bold green", justify="center", end=""),
                Text(" PUZZLES SOLVED", style="dim white", justify="center"),
                Text(f"\n≈ {points} pts", style="bold yellow", justify="center")
            ),
            vertical="middle"
        )
        return Panel(content, title="[bold green]Production Hub[/]", border_style="green")

    def make_activity_panel(self):
        log_text = Text.from_markup("\n".join(self.activity_log))
        return Panel(log_text, title="[bold magenta]Live Neural Feed[/]", border_style="magenta")

    def make_layout(self):
        layout = Layout()
        layout.split_column(
            Layout(name="header", size=3),
            Layout(name="main", ratio=1),
            Layout(name="footer", size=14)
        )
        layout["main"].split_row(
            Layout(name="stats", ratio=1),
            Layout(name="perf", ratio=1)
        )
        layout["header"].update(self.make_header())
        layout["stats"].update(self.make_stats_panel())
        layout["perf"].update(self.make_performance_panel())
        layout["footer"].update(self.make_activity_panel())
        return layout

    # ==========================================
    # CORE LOGIC
    # ==========================================
    def login(self, user="huei", password="123456789"):
        self.stats["login_status"] = "[blink yellow]SYNCING...[/]"
        try:
            resp = self.session.get(BASE_URL)
            if "logout" in resp.text.lower():
                user_name = re.search(r'href="/users/([^"]+)"', resp.text)
                name = user_name.group(1) if user_name else user
                self.stats["login_status"] = f"[bold green]AUTHENTICATED: {name}[/]"
                self.log_activity(f"Session established for user: {name}", "green")
                return True

            resp = self.session.post(f"{BASE_URL}/auth#form", data={
                'user_login': user, 'user_password': password, 'user_remember': '1'
            })
            if "logout" in resp.text.lower():
                self.stats["login_status"] = f"[bold green]LOGGED IN: {user}[/]"
                self.log_activity(f"Manual login successful for {user}", "green")
                return True
            self.stats["login_status"] = "[bold yellow]GUEST MODE[/]"
            return False
        except Exception as e:
            self.stats["login_status"] = "[bold red]CONNECTION ERROR[/]"
            return False

    def solve(self, clues):
        bw_clues = {
            "id": clues["id"], "width": clues["width"], "height": clues["height"],
            "rows": [[h["length"] for h in row] for row in clues["rows"]],
            "cols": [[h["length"] for h in col] for col in clues["cols"]]
        }
        try:
            input_data = json.dumps(bw_clues) + "\n"
            result = subprocess.run([SOLVER_BIN], input=input_data, capture_output=True, text=True, timeout=10)
            if result.returncode == 0:
                return json.loads(result.stdout)['grid']
            return None
        except Exception:
            return None

    def worker_task(self, pid, submit_enabled=False, force=False):
        # Chỉ skip nếu không phải chế độ ép buộc (force)
        if not force and self.is_processed(pid):
            return
        
        try:
            worker_session = get_thread_session()
            self.log_activity(f"Infiltrating ID : {pid}...", "cyan")
            self.stats["last_id"] = pid

            url = f"{BASE_URL}/nonograms/i/{pid}"
            resp = None
            # Retry logic với exponential backoff
            for attempt in range(3):
                try:
                    resp = worker_session.get(url, timeout=15)
                    if resp.status_code == 200: break
                except Exception:
                    if attempt == 2: return
                    time.sleep(2 * (attempt + 1))

            if resp and resp.status_code == 200:
                clues = self.get_clues_from_html(resp.text, url)
                if clues:
                    self.log_activity(f"ID : {pid} ({clues['width']}x{clues['height']}): Solving...", "white")
                    start_solve = time.time()
                    solution = self.solve(clues)
                    
                    if solution:
                        solve_time = time.time() - start_solve
                        self.update_queue.put({"type": "solve_success", "pid": pid, "time": solve_time})
                        if submit_enabled:
                            if self.submit_with_session(worker_session, pid, url, solution, clues['rows'], clues['cols'], resp.text):
                                self.mark_solved(pid, solve_time, "submitted")
                                self.log_activity(f"Transmission: Solution for {pid} accepted!", "bold green")
                            else:
                                self.mark_solved(pid, solve_time, "solved_only")
                        else:
                            self.mark_solved(pid, solve_time, "solved_offline")
                    else:
                        self.update_queue.put({"type": "stat_inc", "key": "failed"})
                
                time.sleep(random.uniform(self.base_delay, self.base_delay + 0.5))
        except Exception as e:
            self.update_queue.put({"type": "stat_inc", "key": "failed"})
            self.log_activity(f"Worker Error on {pid}: {e}", "red")

    def submit_with_session(self, session, pid, url, sol, r, c, html):
        u_match = re.search(r'var usrid\s*=\s*(\d+)', html)
        p_match = re.search(r'var usrpwd\s*=\s*["\']([^"\']+)["\']', html)
        encoded = self.encode_submission(sol, r, c)
        params = {
            'id': pid, 'sol': encoded, 'time': encoded.split(':')[2], 
            'user': u_match.group(1) if u_match else "0",
            'url': url, 'usrpwd': p_match.group(1) if p_match else "", 'rand': random.random()
        }
        try:
            # Silent background sync
            save_params = {
                'id': pid, 'data': encoded, 'user': params['user'], 'usrpwd': params['usrpwd']
            }
            session.post(f"{BASE_URL}/public/nonograms/save.php", data=save_params, timeout=10)
            
            # Final submission
            res = session.get(f"{BASE_URL}/public/nonograms/solve.php", params=params, timeout=10)
            
            if "[response]OK[/response]" in res.text:
                return True
            else:
                self.log_activity(f"❌ Server Rejected Solution for {pid}! Response: {res.text[:100]}", "bold red")
                return False
        except Exception as e: 
            self.log_activity(f"🌐 Network Error during submission for {pid}: {e}", "red")
            return False

    def encode_submission(self, grid, rows, cols):
        def ma(b): return chr(b + (47 if b <= 10 else 54 if b <= 36 else 60))
        raw = ""
        for r in range(len(grid)):
            for c in range(len(grid[0])):
                val = grid[r][c]
                # Map 0 (white) to -1 (cross) for submission
                if val == 0: val = -1
                raw += ma(val + 2 if val != -1 else 1)
        for r in rows:
            for _ in r: raw += ma(2)
        for c in cols:
            for _ in c: raw += ma(2)
        encoded = ""
        if raw:
            cnt = 1
            for i in range(len(raw)-1):
                if raw[i] == raw[i+1] and cnt < 62: cnt += 1
                else: encoded += ma(cnt) + raw[i]; cnt = 1
            encoded += ma(cnt) + raw[-1]
        return f"1:{int(time.time())}:{random.randint(45,90)}:{encoded}:3."

    def get_clues_from_html(self, html, url):
        d_match = re.search(r'var d\s*=\s*(\[\[.*?\]\]);', html)
        if not d_match: return None
        d = json.loads(d_match.group(1))
        w = (d[1][0] % d[1][3]) + (d[1][1] % d[1][3]) - (d[1][2] % d[1][3])
        h = (d[2][0] % d[2][3]) + (d[2][1] % d[2][3]) - (d[2][2] % d[2][3])
        V = (d[3][0] % d[3][3]) + (d[3][1] % d[3][3]) - (d[3][2] % d[3][3]) + 5
        nb = (d[V][0] % d[V][3]) * (d[V][0] % d[V][3]) + (d[V][1] % d[V][3]) * 2 + (d[V][2] % d[V][3])
        Ia = d[V+1]; grid = [[0 for _ in range(w)] for _ in range(h)]
        for x in range(V + 2, V + 2 + nb):
            v_s, length, color, row = d[x][0]-Ia[0]-1, d[x][1]-Ia[1], d[x][2]-Ia[2], d[x][3]-Ia[3]-1
            for i in range(v_s, v_s + length):
                if 0 <= row < h and 0 <= i < w: grid[row][i] = color
        rows, cols = [], []
        for r in range(h):
            hl, cur_l, cur_c = [], 0, 0
            for col in range(w):
                cl = grid[r][col]
                if cl > 0:
                    if cl == cur_c: cur_l += 1
                    else:
                        if cur_l > 0: hl.append({"length": cur_l, "color": cur_c})
                        cur_l, cur_c = 1, cl
                else:
                    if cur_l > 0: hl.append({"length": cur_l, "color": cur_c})
                    cur_l, cur_c = 0, 0
            if cur_l > 0: hl.append({"length": cur_l, "color": cur_c})
            rows.append(hl)
        for col in range(w):
            hl, cur_l, cur_c = [], 0, 0
            for r in range(h):
                cl = grid[r][col]
                if cl > 0:
                    if cl == cur_c: cur_l += 1
                    else:
                        if cur_l > 0: hl.append({"length": cur_l, "color": cur_c})
                        cur_l, cur_c = 1, cl
                else:
                    if cur_l > 0: hl.append({"length": cur_l, "color": cur_c})
                    cur_l, cur_c = 0, 0
            if cur_l > 0: hl.append({"length": cur_l, "color": cur_c})
            cols.append(hl)
        return {"rows": rows, "cols": cols, "id": re.search(r'/i/(\d+)', url).group(1), "width": w, "height": h}

    def run_auto(self, id_list, submit=False, workers=10, force=False):
        self.login()
        executor = concurrent.futures.ThreadPoolExecutor(max_workers=workers)
        futures = [executor.submit(self.worker_task, pid, submit, force) for pid in id_list]
        with Live(self.make_layout(), refresh_per_second=10, screen=True) as live:
            while any(not f.done() for f in futures) or not self.update_queue.empty():
                self.stats["threads_active"] = sum(1 for f in futures if not f.done())
                try:
                    while True:
                        item = self.update_queue.get_nowait()
                        if item["type"] == "log": 
                            self._internal_log_update(item["message"], item.get("style", "white"), item.get("time"))
                        elif item["type"] == "stat": self.stats[item["key"]] = item["value"]
                        elif item["type"] == "stat_inc": self.stats[item["key"]] += 1
                        elif item["type"] == "solve_success":
                            self.stats["solved"] += 1
                            solve_time = item["time"]
                            if self.stats["avg_speed"] == 0: self.stats["avg_speed"] = solve_time
                            else: self.stats["avg_speed"] = self.stats["avg_speed"] * 0.9 + solve_time * 0.1
                        self.update_queue.task_done()
                except queue.Empty: pass
                live.update(self.make_layout())
                time.sleep(0.1)
        executor.shutdown(wait=True)

if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--id", help="Puzzle ID to solve")
    parser.add_argument("--submit", action="store_true", help="Submit solution to server")
    parser.add_argument("--workers", type=int, default=10, help="Number of parallel workers")
    args = parser.parse_args()

    app = AutoNo()
    if args.id:
        pids = [pid.strip() for pid in args.id.split(",") if pid.strip()]
        if len(pids) == 1:
            pid = pids[0]
            app.log_activity(f"🎯 SNIPER MODE ACTIVATED: Focusing on ID {pid}", "bold magenta")
            app.login()
            # Handle queue manually for sniper mode
            app.worker_task(pid, submit_enabled=args.submit, force=True)
            while not app.update_queue.empty():
                item = app.update_queue.get()
                if item["type"] == "log":
                    app._internal_log_update(item["message"], item.get("style", "white"), item.get("time"))
                elif item["type"] == "solve_success":
                    app.stats["solved"] += 1
            
            # Hậu kiểm (Post-check verification)
            if args.submit:
                app._internal_log_update(f"🔍 Verifying submission for {pid}...", "yellow")
                time.sleep(2)
                resp = requests.get(f"https://www.nonograms.org/nonograms/i/{pid}", cookies={"PHPSESSID": SESSION_COOKIE})
                success_keywords = ["already solved", "you've solved", "completely solved", "congratulations"]
                if any(k in resp.text.lower() for k in success_keywords):
                    app._internal_log_update(f"✅ CONFIRMED: ID {pid} is SOLVED on server!", "bold green")
                else:
                    app._internal_log_update(f"❌ WARNING: ID {pid} still showing as unsolved on server.", "bold red")
        else:
            app.run_auto(pids, submit=args.submit, workers=min(args.workers, len(pids)), force=True)
    else:
        app.log_activity(">>> INITIATING INFINITE SOLVER LOOP <<<", "bold gold1")
        while True:
            # Tăng lên 2000 câu mỗi lượt để chạy liên tục lâu hơn
            pids = app.get_pending_ids(limit=2000)
            if not pids:
                app.log_activity("Database cleared. Scanning external resources...", "yellow")
                id_file = "../nonograms_auto_solving/puzzles_bw.txt"
                if os.path.exists(id_file):
                    with open(id_file, "r") as f:
                        pids = [line.strip() for line in f if line.strip() and not app.is_processed(line.strip())]
                    pids.reverse()
                    pids = pids[:500]
                
            if pids:
                app.log_activity(f"Batch Processing: {len(pids)} puzzles loaded. Target acquired.", "green")
                app.run_auto(pids, submit=args.submit, workers=args.workers)
                app.log_activity("Batch completed. Cooling down systems...", "cyan")
                time.sleep(5) # Nghỉ ngắn giữa các batch để tránh spam server quá đà
            else:
                app.log_activity("==================================================", "bold green")
                app.log_activity("VICTORY! All challenges solved. System Standby.", "bold green")
                app.log_activity("NOTICE: Current database is empty.", "bold gold1")
                app.log_activity("ACTION: Please run 'python3 ../nonograms_auto_solving/scan_ids.py' to harvest more puzzles!", "bold gold1")
                app.log_activity("==================================================", "bold green")
                break