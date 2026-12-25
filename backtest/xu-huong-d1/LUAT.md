# Luật thử: theo xu hướng trên D1, thoát bằng dừng lỗ kéo theo

Chốt ngày 25/12/2026, **trước khi tải dữ liệu và trước khi xem bất kỳ kết quả nào**. Không sửa sau khi đã chạy; nếu buộc phải sửa lỗi thì ghi rõ ở cuối tệp.

## Luật người dùng đã đồng ý
- Thị trường: 24 cặp forex, vàng, 6 đồng crypto (BTC, ETH, BNB, LINK, SOL, XRP).
- Mua: nến D1 đóng cửa cao hơn mọi giá đóng cửa của 100 nến trước, vào ở giá mở cửa nến kế. Bán: ngược lại.
- Dừng lỗ ban đầu: 3 ATR(20). Không đặt mục tiêu.
- Dừng kéo theo: cách giá đóng cửa tốt nhất từ lúc vào 3 ATR, chỉ dời theo hướng có lợi.
- Rủi ro 0,5% mỗi lệnh, tổng rủi ro đang mở tối đa 5% (10 lệnh).
- Phí: spread 2 pip (forex), 0,1% mỗi chiều (crypto). Swap/funding theo mức giả định, báo cả có và không.

## Chi tiết cài đặt (tôi chọn, chốt trước khi chạy)
- ATR(20) làm mượt kiểu Wilder. Khoảng dừng lỗ ban đầu dùng ATR của nến tín hiệu; dừng kéo theo dùng ATR của nến vừa đóng.
- Mức dừng tính ở cuối ngày t chỉ có hiệu lực từ ngày t+1. Giá mở cửa đã vượt mức dừng (khoảng trống) thì thoát ở giá mở cửa.
- Mỗi mã tối đa một lệnh. R = khoảng dừng lỗ ban đầu.
- Hết dữ liệu mà lệnh còn mở thì tính theo giá đóng cửa cuối.
- Nhiều tín hiệu cùng ngày mà hết chỗ: ưu tiên theo thứ tự danh sách mã (forex, vàng, crypto).
- Phí vàng: 0,005% mỗi chiều (như hồ sơ gold của bộ skill).
- Swap giả định: forex và vàng 2%/năm trên giá trị vị thế, tính cả hai chiều (cố ý bất lợi). Funding crypto 0,03%/ngày, cả hai chiều. **Kết quả chính là kết quả đã trừ swap/funding.**
- Dữ liệu: forex và vàng (hợp đồng tương lai GC=F) từ Yahoo Finance D1; crypto D1 từ Binance spot. Chỉ dùng nến đã đóng (trước ngày 25/12/2026).
- Làm sạch: bỏ nến thiếu giá; nới high/low cho bao được open và close; forex và vàng: cực trị lệch quá 10% so với giá đóng cửa thì kéo về bằng thân nến. Đếm và báo số nến bị sửa.

## Tiêu chí đậu
Đo trên các lệnh danh mục nhận (có trần 5%), **vào lệnh từ 01/01/2022 trở đi**:
1. Trung bình R mỗi lệnh sau phí và swap dương, và cận dưới khoảng tin cậy 95% lớn hơn 0 (lấy mẫu lại theo khối tháng vào lệnh).
2. Cao hơn phân vị 95 của 1000 lượt vào ngẫu nhiên (cùng số lệnh theo từng mã và chiều, ngày vào ngẫu nhiên trong cùng giai đoạn, cùng dừng lỗ, cách thoát và phí).

Cả hai đạt thì đậu. Không đạt thì ghi không đậu; **không đổi 100, 20 hay 3 để thử lại**.

Giai đoạn trước 2022 chỉ để tham khảo.

## Sửa khi chuẩn bị dữ liệu (25/12/2026, trước khi chạy mô phỏng, chưa thấy kết quả lãi lỗ)
- Nến D1 forex của Yahoo có "close" bằng giá đầu ngày (rõ từ khoảng 2011), còn high/low đúng ngày. Sửa cho cả 24 cặp: close của ngày d = open của nến kế tiếp; open, high, low giữ nguyên rồi nới cho bao được close; bỏ nến cuối. Đối chiếu với nến ngày dựng từ nến 1h (2025-2026). Hệ quả: giá vào (open nến kế) trùng close của nến tín hiệu.
- Ngày của nến = giờ mở cộng 2 giờ (London mùa hè mở lúc 23:00 UTC).
