# Hình ví dụ

Sáu hình PNG do `chart-playbook/scripts/render_chart.py` vẽ, để người đọc thấy định dạng đầu ra của bộ skill: ba hình crypto (LINKUSDT, bộ khung 1d, 4h, 1h) và ba hình ngoại hối (USDJPY, hồ sơ FX, bộ khung 4h, 1h, 15m).

Sáu hình này vẽ bằng bản 1.6.2 (chân hình ghi v1.6.2) và không vẽ lại cho bản 1.7. Bản 1.7 chỉ đổi cách vẽ thẻ RR của setup A khi nến kích hoạt đã đóng cửa vượt điểm cuối C1; các hình ở đây không thuộc trường hợp đó (hình LINKUSDT 1h có điểm cuối C1 còn phía trước, hình USDJPY 15m chưa kích hoạt). Ảnh chụp biểu đồ thật làm ví dụ cho thời điểm vào lệnh (không phải hình do script vẽ) nằm ở `chart-playbook/references/examples/`, giải thích ở `chart-playbook/references/entry-timing.md`.

## Ngoại hối: USDJPY (`USDJPY_20261217-1000_*.png`), bộ khung FX: 4h bối cảnh, 1h chính, 15m vào lệnh

- **Mã và dữ liệu:** USDJPY, nến công khai của Yahoo Finance (nến 4h dựng lại từ nến 1h theo ngày FX mở 17:00 giờ New York; nến 1h và 15m lấy thẳng), chỉ dùng nến đã đóng: H4 đến 17/12/2026 09:00, H1 và M15 đến 10:00 (UTC+7). Dữ liệu nằm ở `chart-playbook/evals/usdjpy-fx-profile-real-data/files/`. Phân tích chạy với `--market margin`; hồ sơ `fx` tự nhận theo tên mã (chân mỗi hình ghi rõ: EMA 89 phẳng khi đổi dưới 0.65 ATR/20 nến, bộ khung 4h + 1h, vào lệnh 15m, không đặt trần % vốn). Xu hướng chính đồng thuận: 4h `UP` và 1h `UP`.
- **`..._1h.png` (khung chính):** `LONG_ONLY`; kịch bản 2: đã phá đỉnh C1 162.140 và giá đang quay lại vùng test 162.073–162.207; vô hiệu nếu 1h đóng cửa dưới 162.073 (phá hụt) hoặc dưới 161.661. Mục tiêu lấy từ chu kỳ 4h: mức 100% (162.227, đã đạt) bị loại vì RR 0.13; TP1 166.031 (RR 7.27) và TP2 172.186 (RR 18.83) với dừng lỗ rộng 161.628 (RR đã trừ spread 2 pip, giả định), đều nằm ngoài khung hình.
- **`..._15m.png` (khung vào lệnh):** setup A (mua) đang hồi: một nến 15m đóng cửa giữa hai EMA, cực trị nhịp hồi 162.086; chờ một nến 15m đóng cửa lại trên cả hai EMA mới kích hoạt; hủy nếu đóng cửa dưới 161.818 (đáy swing trước nhịp hồi).
- **`..._4h.png` (khung bối cảnh):** bối cảnh tăng và điểm neo của cả chu kỳ: đáy 152.881 (8/9) → đỉnh C1 159.036 (24/9) → đáy C2 156.072 (23/10); mức 100% = 162.227 đã đạt, 161.8% và 261.8% quá xa nên chỉ ghi trong thẻ; cụm đỉnh bị thử 3 lần; cùng hướng với khung chính. Các thẻ ở khung nhỏ hơn 1 ngày ghi ngày kèm giờ.
- Ô khối lượng ghi chú vì FX không có dữ liệu khối lượng. Đây là kịch bản chưa kiểm chứng ngoài mẫu, không phải lời khuyên đầu tư; chính sách ngân hàng trung ương, can thiệp tỷ giá và swap nằm ngoài bộ skill.

```
python chart-playbook/scripts/fetch_fx.py USDJPY --out-dir du_lieu          # m15.csv, h1.csv, h4.csv
python chart-playbook/scripts/chart_calc.py analyze --dir du_lieu --symbol USDJPY --market margin --tz 7 --json > a.json
python chart-playbook/scripts/render_chart.py auto --analysis a.json --dir du_lieu --headline "KẾT LUẬN: ..."
```

(Bản 1.3 vẽ USDJPY bằng bộ khung crypto 4h, 1h, 1d; ví dụ đó nay ở `worked-examples.md` mục 13b để so sánh. Nến 15m của Yahoo chỉ có 60 ngày gần nhất nên lệnh trên cho dữ liệu hiện tại, không tái tạo được đúng thời điểm của hình này.)

## Crypto: LINKUSDT (`LINKUSDT_20261216-1400_*.png`)

Ba hình PNG do `chart-playbook/scripts/render_chart.py` vẽ.

- **Mã và dữ liệu:** LINKUSDT, nến công khai của Binance (thị trường spot), chỉ dùng nến đã đóng: H4 đến 16/12/2026 11:00, H1 đến 14:00, D1 đến 07:00 (UTC+7). Phân tích chạy với `--market margin`, tức là coi như bán khống được.
- **`..._4h.png` (khung chính):** hai kịch bản có điều kiện (1: hồi rồi bán lại; 2: phá đáy rồi test lại) và các mức dừng lỗ. Giá chưa đóng cửa dưới đáy C1 6.737 nên hình không có mức Fibo extension hay RR nào từ nó; mũi tên 2 ghi "chưa kéo Fibo extension".
- **`..._1h.png` (khung vào lệnh):** setup A đã kích hoạt nhưng RR không đạt chuẩn, nên bỏ qua và chờ nhịp hồi kế tiếp.
- **`..._1d.png` (khung bối cảnh):** đỉnh đầu chu kỳ giảm 15.777 (29/9), C1 của chu kỳ chưa hoàn tất nên chưa kéo extension; nhịp giảm lớn kèm phần trăm, cụm đáy đã bị thử nhiều lần.

Cách vẽ lại với dữ liệu của bạn:

```
python chart-playbook/scripts/fetch_klines.py LINKUSDT --out-dir du_lieu     # d1.csv, h4.csv, h1.csv
python chart-playbook/scripts/chart_calc.py analyze --dir du_lieu --symbol LINKUSDT --market margin --tz 7 --json > a.json
python chart-playbook/scripts/render_chart.py auto --analysis a.json --dir du_lieu --headline "KẾT LUẬN: ..."
```

Đây là ví dụ minh họa tại một thời điểm. Mũi tên là kịch bản có điều kiện, không phải dự báo và không phải lời khuyên đầu tư. Ví dụ vào lệnh trong hình (≈7.004, RR ≈ 1.0 sau phí 0.1% mỗi chiều) lấy ở EMA gần giá nhất của khung vào, và sẽ khác khi giá hoặc EMA đã dịch chuyển.
