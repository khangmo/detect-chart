# Lấy giá XAUUSD từ Capital.com (từ 1.12.0)

Khi đã có thông tin đăng nhập, `fetch_gold.py` (và qua đó `analyze_gold.py`, `scan_fx.py`) lấy nến vàng thẳng từ sàn Capital.com thay cho giá chỉ số Binance. Script chỉ đọc giá, không đặt lệnh. Phần này là bổ sung [ADD].

## Tạo API key (người dùng tự làm)

Agent không tạo tài khoản, không nhận khóa hay mật khẩu qua chat, và không mở tệp chứa khóa.

1. Có tài khoản Capital.com (demo được).
2. Bật xác thực hai lớp (2FA).
3. Trên nền tảng: **Settings > API integrations > Generate API key**. Đặt tên, đặt **mật khẩu riêng cho key** (custom password), nên đặt ngày hết hạn (mặc định 1 năm), nhập mã 2FA. Khóa chỉ hiện một lần.
4. Tạo tệp `%USERPROFILE%\.capital.env` (Mac, Linux: `~/.capital.env`). Trên Windows PowerShell:

   ```powershell
   notepad "$env:USERPROFILE\.capital.env"
   ```

   Nội dung:

   ```
   CAPITAL_API_KEY=khóa vừa tạo
   CAPITAL_IDENTIFIER=email đăng nhập Capital.com
   CAPITAL_API_PASSWORD=mật khẩu riêng của key (không phải mật khẩu tài khoản)
   CAPITAL_ENV=demo
   ```

5. Thử đăng nhập (in đơn vị khối lượng của vàng trên sàn, không in khóa):

   ```
   python -B -I THU_MUC_SKILLS/chart-playbook/scripts/fetch_capital.py check
   ```

Biến môi trường cùng tên thắng tệp; `CAPITAL_ENV_FILE` đổi chỗ tệp; `CAPITAL_EPIC` đổi mã (mặc định `GOLD`, tìm bằng `fetch_capital.py search gold`).

## Rủi ro của khóa

Capital.com **chỉ có một loại API key, có quyền đặt lệnh**, không có khóa chỉ đọc (tài liệu API của Capital.com, đọc ngày 23/12/2026). Script chỉ đăng nhập, đọc giá, đọc thông tin mã và đăng xuất, mọi lệnh gọi khác bị chặn trong mã; nhưng ai đọc được tệp thì đặt được lệnh trên tài khoản của bạn. Nên dùng tài khoản chỉ có demo nếu được, đặt hạn cho khóa, tạm dừng khóa (Pause) khi không dùng, và không chép tệp vào repo hay thư mục chia sẻ.

## Khác gì so với chỉ số Binance

- **Nến:** nến gốc của Capital.com, giá BID. Nến 4h và 1d theo mốc của sàn, không gộp theo 17:00 New York như nguồn Binance. Lấy tối đa khoảng 600 nến 1h, 3000 nến 4h, 1000 nến 1d.
- **Phí:** spread trung vị đo từ nến của khung vào lệnh (báo cáo ghi "đo từ Capital.com"), thay cho giả định 0.005%/chiều. Truyền `--fee` hoặc `--spread-pips` thì dùng số của bạn. Phí qua đêm không tính.
- **Khối lượng:** bộ skill vẫn tính 1 lot = 100 oz, tối thiểu 0.01 (1 oz). Đơn vị khối lượng trên Capital.com có thể khác: chạy `fetch_capital.py check` để xem, và kiểm trên sàn trước khi đặt lệnh.
- **Đổi nguồn:** `--source binance` (analyze_gold.py, fetch_gold.py) hoặc `--gold-source binance` (scan_fx.py). Capital.com lỗi thì script báo lỗi, không tự đổi sang Binance vì mức giá hai nguồn lệch nhau.
