import sqlite3
import requests
import concurrent.futures
import threading
import logging
import time
import os
import multiprocessing
from itertools import islice

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s [%(processName)s] %(message)s')
logger = logging.getLogger(__name__)

# Paths
DB_PATH = "/home/light/Workspace/Project/nonograms/autono/puzzles.db"

def check_id_batch(ids, db_path):
    """
    Xử lý một lô ID.
    - Mỗi thread dùng connection và session riêng.
    - Kiểm tra tồn tại bằng 1 query duy nhất.
    - Ghi DB theo batch sau khi hoàn thành tất cả HTTP request.
    """
    # 1. Lấy danh sách ID đã có trong DB (chỉ một lần)
    conn = sqlite3.connect(db_path, timeout=30)
    conn.execute("PRAGMA journal_mode=WAL;")
    existing = set()
    try:
        # Tạo placeholders cho IN (...)
        placeholders = ','.join('?' for _ in ids)
        cur = conn.execute(f"SELECT id FROM puzzles WHERE id IN ({placeholders})", [str(i) for i in ids])
        existing = {row[0] for row in cur}
    except Exception as e:
        logger.error(f"Bulk SELECT failed: {e}")
    finally:
        conn.close()

    # Lọc ra những id cần kiểm tra
    to_check = [i for i in ids if str(i) not in existing]
    if not to_check:
        return 0, 0

    # 2. Tạo thread-local storage cho mỗi thread
    thread_local = threading.local()

    def get_session():
        if not hasattr(thread_local, 'session'):
            thread_local.session = requests.Session()
            thread_local.session.headers.update({
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
            })
            adapter = requests.adapters.HTTPAdapter(pool_connections=20, pool_maxsize=20)
            thread_local.session.mount('https://', adapter)
        return thread_local.session

    def check_single(pid):
        pid_str = str(pid)
        session = get_session()
        for attempt in range(3): # Tăng lên 3 lần thử
            try:
                # B&W
                resp = session.head(
                    f"https://www.nonograms.org/nonograms/i/{pid_str}",
                    timeout=10, # Tăng timeout
                    allow_redirects=True
                )
                if resp.status_code == 200 and f"/nonograms/i/{pid_str}" in resp.url:
                    return (pid_str, "bw")

                # Color
                resp = session.head(
                    f"https://www.nonograms.org/nonograms2/i/{pid_str}",
                    timeout=10, # Tăng timeout
                    allow_redirects=True
                )
                if resp.status_code == 200 and f"/nonograms2/i/{pid_str}" in resp.url:
                    return (pid_str, "color")
                break
            except Exception:
                if attempt == 2:
                    return None
                time.sleep(1) # Nghỉ lâu hơn khi lỗi
        time.sleep(0.05) # Nghỉ ngắn sau mỗi request thành công để tránh spam
        return None

    # Giảm số lượng threads xuống 10 để ổn định hơn
    results = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=10) as executor:
        futures = {executor.submit(check_single, pid): pid for pid in to_check}
        for future in concurrent.futures.as_completed(futures):
            res = future.result()
            if res:
                results.append(res)
    
    # 4. Ghi tất cả kết quả vào DB một lần (batch insert)
    if results:
        conn = sqlite3.connect(db_path, timeout=30)
        conn.execute("PRAGMA journal_mode=WAL;")
        try:
            conn.executemany(
                "INSERT OR IGNORE INTO puzzles (id, type, status) VALUES (?, ?, ?)",
                [(rid, rtype, "pending") for rid, rtype in results]
            )
            conn.commit()
        except Exception as e:
            logger.error(f"Batch insert failed: {e}")
        finally:
            conn.close()

    bw_count = sum(1 for _, t in results if t == "bw")
    color_count = sum(1 for _, t in results if t == "color")
    return bw_count, color_count

def main():
    START_ID = 1
    END_ID = 100000
    CHUNK_SIZE = 100  # Giảm thêm kích thước chunk để báo cáo progress nhanh hơn
    
    # 1. Lấy tất cả ID đã tồn tại trong DB để tránh quét lại
    logger.info("Fetching existing IDs from database to skip them...")
    existing_ids = set()
    if os.path.exists(DB_PATH):
        try:
            conn = sqlite3.connect(DB_PATH)
            cur = conn.execute("SELECT id FROM puzzles")
            existing_ids = {int(row[0]) for row in cur}
            conn.close()
        except Exception as e:
            logger.error(f"Failed to fetch existing IDs: {e}")
    
    logger.info(f"Found {len(existing_ids)} IDs already in DB.")

    # 2. Tạo danh sách các ID thực sự cần quét
    ids_to_scan = [i for i in range(START_ID, END_ID + 1) if i not in existing_ids]
    total_to_scan = len(ids_to_scan)
    
    if total_to_scan == 0:
        logger.info("All IDs in the target range are already indexed. Mission accomplished!")
        return

    logger.info(f"Preparing to scan {total_to_scan} new IDs...")
    
    # Chia danh sách IDs cần quét thành các chunk
    chunks = [ids_to_scan[i:i + CHUNK_SIZE] for i in range(0, total_to_scan, CHUNK_SIZE)]
    
    num_cpus = multiprocessing.cpu_count()
    start_time = time.time()
    
    bw_total = 0
    color_total = 0
    processed = 0
    
    with concurrent.futures.ProcessPoolExecutor(max_workers=num_cpus) as processes:
        future_to_chunk = {processes.submit(check_id_batch, chunk, DB_PATH): chunk for chunk in chunks}
        
        for future in concurrent.futures.as_completed(future_to_chunk):
            chunk = future_to_chunk[future]
            processed += len(chunk)
            try:
                bw, color = future.result()
                bw_total += bw
                color_total += color
                
                percent = (processed / total_to_scan) * 100
                logger.info(f"Progress: {percent:.1f}% | New BW: {bw_total} | New Color: {color_total}")
            except Exception as e:
                logger.error(f"Chunk failed: {e}")

    end_time = time.time()
    logger.info(f"Complete in {end_time - start_time:.2f}s. Added {bw_total} BW and {color_total} Color to the collection.")

if __name__ == "__main__":
    main()