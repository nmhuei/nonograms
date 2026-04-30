# 🧩 Nonogram Auto-Solver Master Guide
> **The ultimate automated pipeline for conquering nonograms.org**

![Status](https://img.shields.io/badge/Status-Optimized-emerald)
![Version](https://img.shields.io/badge/Version-2.1.0-blue)
![Python](https://img.shields.io/badge/Python-3.10+-yellow)

Chào mừng bạn đến với hệ thống giải đố Nonogram tự động mạnh mẽ nhất. Công cụ này không chỉ giải mã các câu đố phức tạp trong chớp mắt mà còn tự động hóa toàn bộ quy trình nộp bài, giúp bạn nâng hạng tài khoản trên `nonograms.org` một cách thông minh và an toàn.

---

## 🚀 Tính Năng Cốt Lõi

-   ⚡ **Neural Engine Solver**: Sử dụng thuật toán Dynamic Programming (DP) kết hợp Backtracking, giải quyết các ô đố cực lớn (100x100) chỉ trong vài miligiây.
-   🎭 **Smart Session Handshake**: Giả lập hoàn hảo hành vi trình duyệt, thực hiện quy trình nộp bài 2 bước (`save` -> `solve`) giúp vượt qua các lớp kiểm tra của server.
-   🎯 **Sniper Mode**: Tập trung hỏa lực để giải quyết duy nhất một ID cụ thể.
-   ♾️ **Infinite Loop**: Tự động lấy danh sách từ database và giải liên tục không ngừng nghỉ.
-   📊 **Live Dashboard**: Giao diện console trực quan, hiển thị tốc độ giải, tỷ lệ thành công và trạng thái từng luồng (worker) theo thời gian thực.
-   🗃️ **SQLite Persistence**: Tự động lưu trữ và đánh dấu các bài đã giải để tránh lặp lại.

---

## 🛠️ Cài Đặt (Quick Start)

### 1. Yêu cầu hệ thống
*   **Hệ điều hành**: Linux (Khuyến khích) hoặc macOS/Windows.
*   **Ngôn ngữ**: Python 3.10 trở lên.

### 2. Cài đặt thư viện hỗ trợ
Mở terminal và chạy lệnh sau:
```bash
pip install requests beautifulsoup4 rich
```

### 3. Cấu hình Session (Quan trọng)
Để công cụ có thể nộp bài dưới danh nghĩa tài khoản của bạn, bạn cần lấy `PHPSESSID`:
1. Đăng nhập vào `nonograms.org` trên trình duyệt.
2. Nhấn `F12` -> Application -> Cookies.
3. Tìm giá trị của `PHPSESSID` và dán vào biến `SESSION_COOKIE` ở dòng 34 trong file `autono/autono.py`.

---

## 🎮 Hướng Dẫn Sử Dụng

### 🎯 Chế độ "Sniper" (Giải 1 bài cụ thể)
Dùng khi bạn muốn giải nhanh một câu đố đang bị tắc hoặc muốn kiểm tra kết quả nộp bài của một ID nhất định.
```bash
python3 autono/autono.py --submit --id <Mã_ID>
```
*Ví dụ: `python3 autono/autono.py --submit --id 9`*

### ♾️ Chế độ "Tận Diệt" (Infinite Solver)
Tự động quét database và giải hàng nghìn bài liên tục. Phù hợp để chạy qua đêm.
```bash
python3 autono/autono.py --submit --workers 15
```
*Trong đó: `--workers 15` là số lượng bài giải song song cùng lúc.*

### 🔍 Quét ID mới (Ingestion)
Nếu database cạn kiệt, bạn có thể quét thêm các ID mới từ trang web:
```bash
python3 nonograms_auto_solving/scan_ids.py
```

---

## 📝 Lưu Ý Cho Newbie

1.  **Ô trắng là Dấu X**: Thuật toán của chúng ta cực kỳ "kỹ tính". Để server chấp nhận bài giải, mọi ô trống không tô màu sẽ được tự động điền dấu X. Đừng ngạc nhiên nếu bạn thấy trang web hiện toàn dấu X sau khi nộp.
2.  **Tốc độ giải**: Mặc định hệ thống được cấu hình giải với tốc độ "siêu thanh". Nếu bạn muốn giảm bớt để tránh bị server nghi ngờ, hãy giảm số lượng `--workers`.
3.  **File Log**: Mọi hoạt động được ghi lại tại `autono/autono.log`. Nếu có lỗi xảy ra, đây là nơi đầu tiên bạn nên kiểm tra.
4.  **Database**: Mọi trạng thái được lưu trong `autono/puzzles.db`. Bạn có thể dùng `sqlite3` để kiểm tra hoặc reset trạng thái các bài giải.

---

## 🛠️ Xử Lý Sự Cố (Troubleshooting)

*   **Lỗi "Guest Mode"**: Do `PHPSESSID` đã hết hạn. Hãy đăng nhập lại trên trình duyệt và cập nhật ID mới vào code.
*   **Lỗi "Network Error"**: Kiểm tra lại kết nối mạng hoặc server `nonograms.org` có thể đang bảo trì.
*   **Server Reject**: Nếu server từ chối kết quả, hãy kiểm tra xem bạn đã cập nhật phiên bản code mới nhất (có bước `save.php`) chưa.

---

## ⚖️ Tuyên Bố Miễn Trừ
Công cụ này được phát triển cho mục đích nghiên cứu và học tập về thuật toán. Vui lòng sử dụng có chừng mực để tôn trọng cộng đồng giải đố và tài nguyên máy chủ của `nonograms.org`.

---
**Chúc bạn có những trải nghiệm giải đố đỉnh cao! 🚀**
