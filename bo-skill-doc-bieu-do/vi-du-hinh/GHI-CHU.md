# Hình ví dụ

Tám hình PNG do `chart-playbook/scripts/render_chart.py` vẽ, để người đọc thấy định dạng đầu ra của bộ skill: ba hình crypto (LINKUSDT, bộ khung 1d, 4h, 1h), ba hình ngoại hối (USDJPY, hồ sơ FX, bộ khung 4h, 1h, 15m) và hai hình kế hoạch của mẫu TPS (EURJPY mua, AUDUSD bán, từ 1.10).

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

## Mẫu TPS (v1.10): hai hình kế hoạch `..._15m_tps.png`

Hai hình do `chart-playbook/scripts/scan_tps.py --render` (lệnh `render_chart.py plan` với khóa `tps`) vẽ từ nến 15m thật đã lưu, **cắt đúng ở nến kích hoạt** (chỉ dùng nến đã đóng tới đó). Cả hai là ca CÓ TPS · CÓ KẾ HOẠCH; hình vẽ đường xu hướng và các điểm chạm (chấm đỏ), nến phá (tam giác), hộp test lại (vùng xám), cực trị test (chấm xanh đậm), mức Dow (đường tím nét đứt), nến kích hoạt (dải tím), điểm vào (1), mục tiêu 1 = đỉnh neo (2), hai dừng lỗ sát và rộng (3) kèm ATR khung 1h. Thẻ chú thích đặt ngược phía thường lệ (mua: ở dưới; bán: ở trên) để không che đường xu hướng. TPS không có trong tài liệu gốc: định nghĩa và mọi ngưỡng là [ADD], chưa có thống kê; hai ca là ví dụ minh họa chọn sau khi biết chúng thỏa mẫu, không phải bằng chứng.

- **`EURJPY_20261103-1500_15m_tps.png` (MUA):** 4h trên cả hai EMA; đường giảm từ đỉnh neo 177.26 qua hai đỉnh thấp dần (3 điểm chạm); nến phá và vượt EMA34 đóng cửa 14:30, test hộp 14:45, nến đóng cửa 15:00 vượt mức Dow 176.763. Vào ≈ 176.776; dừng lỗ sát 176.664 (0.7 ATR 1h: dưới quy tắc 1 ATR của bộ skill, ghi rõ trên hình) và rộng 176.494 (1.7 ATR 1h); mục tiêu 1 là đỉnh neo 177.258, RR ≈ 3.5 và 1.5 sau spread 2 pip. Cờ: nhịp hồi trước TPS sâu 81% đợt đi trước. Dữ liệu: `chart-setup-tps/evals/eurjpy-tps-from-real-candles/files/`.
- **`AUDUSD_20261210-1430_15m_tps.png` (BÁN):** 4h dưới cả hai EMA; đường tăng qua ba đáy cao dần; nến kích hoạt đóng cửa 14:30 thủng mức Dow 0.65872. Vào ≈ 0.65841; dừng lỗ sát 0.65948 (1.0 ATR 1h) và rộng 0.66061 (2.1 ATR 1h); mục tiêu 1 là đáy neo 0.65548, RR ≈ 2.15 và 1.14. Cờ: bộ skill chính (4h + 1h) đứng ngoài cặp này vì 1h chưa rõ hướng (TPS chỉ đòi 4h), nhịp hồi trước TPS sâu 85%.

Chân hai hình ghi bản 1.10.0 của bộ skill. Vẽ lại với dữ liệu của bạn: `python chart-playbook/scripts/scan_tps.py --out-dir quet-tps/x --render`.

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
