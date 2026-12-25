---
name: chart-fx-grid
description: "Vẽ biểu đồ cho TẤT CẢ các cặp FOREX và gói thành một file HTML dạng lưới: mỗi dòng một cặp, bốn ảnh 1d, 4h, 1h, 15m, bấm vào ảnh để xem toàn màn hình. Hình vẽ theo đúng kiểu của bộ skill chart-* (nến, EMA 34/89, MACD, thẻ nhận định, mũi tên). Dùng khi người dùng nói 'vẽ chart tất cả các cặp forex', 'vẽ biểu đồ cho tất cả cặp', 'bảng chart forex', 'trang html chart forex', 'xem chart các cặp dạng lưới', hoặc muốn xem nhiều khung của nhiều cặp trong một trang. Không dùng khi người dùng chỉ hỏi cặp nào vào lệnh được (dùng chart-fx-scan), tìm TPS (chart-tps-scan), hay một cặp riêng lẻ (chart-playbook). Không đặt lệnh. EN: render all FX pairs as an HTML chart grid."
metadata:
  version: "1.12.4"
  language: "vi"
  source: "Bộ skill chart-*; bố cục lưới do người dùng yêu cầu ngày 2026-12-25"
---

# Bảng biểu đồ FOREX: một trang HTML, mỗi cặp một dòng

**Nhãn nguồn:** skill này là [ADD] hoàn toàn. Nó chỉ trình bày lại hình và kết luận của bộ quy tắc sẵn có, không thêm quy tắc vào lệnh nào.

## Chạy

Chạy từ thư mục làm việc của người dùng (không phải thư mục skills), bằng Python có matplotlib:

```
python -B -I THU_MUC_SKILLS/chart-playbook/scripts/grid_fx.py
```

- Mặc định đủ 24 cặp tiền của bộ skill (danh sách `FX_PAIRS` trong `chart-playbook/scripts/scan_fx.py`), không gồm vàng XAU/USD vì không phải cặp tiền.
- Chỉ vài cặp: `--pairs EUR/USD,NZDUSD`.
- Vẽ lại từ nến đã tải: `--out-dir THU_MUC_CU --no-fetch`.
- Kết quả: `bieu-do-fx/<ngày-giờ>/bieu-do.html`. Ảnh nhúng sẵn trong file nên chép riêng file HTML đi đâu cũng xem được. Cả lượt mất vài phút; thư mục cũ không tự xóa.

## Trang hiển thị gì

| Cột | Hình | Giống hình nào của bộ skill |
|---|---|---|
| 1d | nến ngày, chỉ để tham khảo | kiểu hình bối cảnh, không kéo chu kỳ Fibo |
| 4h | bối cảnh | hình bối cảnh |
| 1h | khung chính | hình khung chính |
| 15m | vào lệnh | hình khung vào lệnh |

Đầu mỗi dòng ghi nhóm và kết luận của cặp, giống bảng của `chart-fx-scan`. Bấm vào ảnh để xem toàn màn hình; ← → đổi khung, ↑ ↓ đổi cặp, Esc đóng.

## Khi trả lời người dùng

- Đưa đường dẫn file HTML, số hình vẽ được trên tổng số, và cặp hay khung nào lỗi (script in ra từng dòng). Đừng nói đủ hình khi còn ô trống.
- Nói giờ dữ liệu ghi ở đầu trang; cuối tuần và ngày lễ thì đó là dữ liệu cũ.
- Khung 1d không tham gia kết luận: FX đọc xu hướng từ 4h + 1h. Hình 1d ngược hướng khung chính là thông tin, không đổi kết luận.
- Kết luận trên trang là kịch bản có điều kiện, không phải tín hiệu; backtest của bộ quy tắc chưa thấy lợi thế (`chart-playbook/references/backtest-summary.md`). Dữ liệu là Yahoo Finance, lệch vài pip so với sàn.
