---
name: chart-fx-grid
description: "Vẽ biểu đồ cho TẤT CẢ các cặp FOREX và vàng XAUUSD rồi gói thành một file HTML dạng lưới: mỗi dòng một cặp, bốn ảnh 1d, 4h, 1h, 15m, bấm vào ảnh để xem toàn màn hình. Hình vẽ theo đúng kiểu của bộ skill chart-* (nến, EMA 34/89, MACD, thẻ nhận định, mũi tên). Dùng khi người dùng nói 'vẽ chart tất cả các cặp forex', 'vẽ biểu đồ cho tất cả cặp', 'bảng chart forex', 'trang html chart forex', 'xem chart các cặp dạng lưới', hoặc muốn xem nhiều khung của nhiều cặp trong một trang. Không dùng khi người dùng chỉ hỏi cặp nào vào lệnh được (dùng chart-fx-scan), tìm TPS (chart-tps-scan), hay một cặp riêng lẻ (chart-playbook). Không đặt lệnh. EN: render all FX pairs as an HTML chart grid."
metadata:
  version: "1.16.0"
  language: "vi"
  source: "Bộ skill chart-*; bố cục lưới do người dùng yêu cầu ngày 2026-12-25"
---

# Bảng biểu đồ FOREX và vàng: một trang HTML, mỗi cặp một dòng

**Nhãn nguồn:** skill này là [ADD] hoàn toàn. Nó chỉ trình bày lại hình và kết luận của bộ quy tắc sẵn có, không thêm quy tắc vào lệnh nào.

## Chạy

Chạy từ thư mục làm việc của người dùng (không phải thư mục skills), bằng Python có matplotlib:

```
python -B -I THU_MUC_SKILLS/chart-playbook/scripts/grid_fx.py
```

- Mặc định đủ 24 cặp tiền và vàng XAU/USD của bộ skill (danh sách `WATCHLIST` trong `chart-playbook/scripts/scan_fx.py`); vàng là dòng cuối.
- Chỉ vài cặp: `--pairs EUR/USD,NZDUSD`.
- Vẽ lại từ nến đã tải: `--out-dir THU_MUC_CU --no-fetch`.
- Kết quả: `bieu-do-fx/<ngày-giờ>/bieu-do.html`. Ảnh nhúng sẵn trong file nên chép riêng file HTML đi đâu cũng xem được. Cả lượt mất vài phút; thư mục cũ không tự xóa.

## Trang hiển thị gì

| Cột | Cặp tiền (4h + 1h, vào 15m) | Vàng XAU/USD (1d + 4h, vào 1h) |
|---|---|---|
| 1d | tham khảo | hình bối cảnh |
| 4h | hình bối cảnh | hình khung chính |
| 1h | hình khung chính | hình khung vào lệnh |
| 15m | hình khung vào lệnh | tham khảo |

Khung tham khảo vẽ theo kiểu hình bối cảnh, không kéo chu kỳ Fibo. Giá vàng là chỉ số XAUUSDT của Binance, không phải giá sàn, lệch vài USD: nói rõ và dặn đối chiếu.

Đường nét đứt trên hình khung chính là Down đang đọc (C1, C2). C2 hồi từ 80% quãng C1 (quy ước của người dùng) thì hình ghi thẻ đỏ "Down này không còn giá trị" và không vẽ kế hoạch trên nó.

Đầu mỗi dòng ghi nhóm và kết luận của cặp, giống bảng của `chart-fx-scan`. Bấm vào ảnh để xem toàn màn hình; ← → đổi khung, ↑ ↓ đổi cặp, Esc đóng.

## Khi trả lời người dùng

- Đưa đường dẫn file HTML, số hình vẽ được trên tổng số, và cặp hay khung nào lỗi (script in ra từng dòng). Đừng nói đủ hình khi còn ô trống.
- Nói giờ dữ liệu ghi ở đầu trang; cuối tuần và ngày lễ thì đó là dữ liệu cũ.
- Khung tham khảo (1d của cặp tiền, 15m của vàng) không tham gia kết luận. Hình tham khảo ngược hướng khung chính là thông tin, không đổi kết luận.
- Kết luận trên trang là kịch bản có điều kiện, không phải tín hiệu; backtest của bộ quy tắc chưa thấy lợi thế (`chart-playbook/references/backtest-summary.md`). Cặp tiền là dữ liệu Yahoo Finance, lệch vài pip so với sàn.
