# Các ví dụ có số liệu

Số liệu lấy từ biểu đồ trong tài liệu (đọc từ nhãn trên hình) hoặc do người soạn dựng để minh họa công thức. Mọi phép tính ở mục 1–6 và mục 11 đã được kiểm tra tự động: chạy `python scripts/chart_calc.py selftest`. Nhớ rằng các ví dụ trong tài liệu (mục 1–10) đều được chọn sau khi biết kết quả; mục 11 là dữ liệu thật tại một thời điểm, chạy bằng quy trình, không chọn kết quả.

## 1. Độ hồi: BTCUSDT H1 (tr.4–5)

- C1: giảm từ 10012.28 xuống 8965.60. C2: hồi lên 9365.43.
- `depth = (9365.43 − 8965.60) / (10012.28 − 8965.60) = 399.83 / 1046.68 = 38.2%` → **SHALLOW**.
- Kéo xuôi chiều xu thế (nhãn 0 ở 10012.28), mức 9365 mang nhãn 0.618. Đọc theo tài liệu: phe mua yếu; đà giảm có thể mạnh. Thực tế trong hình: đáy 8965.60 bị phá, giá về ≈8920.
- Kết luận đúng của skill: không xem 9365 là điểm mua; nhịp hồi nông cho một downtrend nghĩa là tiếp diễn giảm còn khỏe.

## 2. Độ hồi: ETHUSDT D1 (tr.6)

- C1: tăng từ 595.18 lên 843.10 (quãng 247.92). Nhịp giảm về vùng nhãn 0.5 ≈ 719.14.
- `depth = (843.10 − 719.14) / 247.92 = 50%` → ranh giới SHALLOW/DEEP. Nến ngày đóng cửa ngay tại vùng 0.5: phe bán chưa thắng thế, hai phe giằng co, đà giảm không mạnh.

## 3. Kịch bản hồi nông: ADAUSDT H1 (tr.7)

- C1 giảm từ 0.37407672 xuống 0.28850815. Nhãn 0.786 (kéo xuôi chiều) = `0.37407672 + 0.786 × (0.28850815 − 0.37407672) = 0.30682`.
- Độ hồi tại mức đó: `(0.30682 − 0.28850815) / 0.08556857 = 21.4%` → rất nông. Kịch bản của giảng viên: hồi lên ≈0.3068 rồi tiếp tục giảm. Đây là kịch bản, không phải bảo đảm.

## 4. Extension: NULSBTC (tr.67)

- Nhãn trên hình: 0 = 0.0002933 (đáy C2 = `P2`), 1 = 0.0003662, 1.618 = 0.00041125, 2.618 = 0.00048414, 3.618 = 0.00055703, 4.236 = 0.00060208.
- Từ đó `AB = P1 − P0 = 0.0000729` và `giá(L) = P2 + L × AB`: `0.0002933 + 1.618 × 0.0000729 = 0.00041125` ✓.
- Kế hoạch trên hình: vùng mua ≈0.00035, dừng lỗ dưới ≈0.000317 (cách ≈9.4%), TP1 ≈0.000411 (≈+17.5%, RR ≈1.9), TP2 ≈0.000484 (≈+38%, RR ≈4.1). Số tỷ lệ là ước tính từ hình.
- Kết quả trên hình: giá chạm 1.618, lùi, rồi vượt hẳn 2.618–4.236. **Bài học:** mức extension không phải điểm đảo chiều; chia phần để phần còn lại có cơ hội chạy tiếp.

## 5. Extension và kế hoạch trọn bộ: ONTBTC (tr.31)

- Nhãn trên hình: 0 = 0.0008156 (`P2`), 0.618 = 0.0009275, 1 = 0.0009967, 1.618 = 0.0011086, 2.618 = 0.0012897 → `AB = 0.0001811`.
- Kế hoạch trong tài liệu: vùng mua ≈0.00092–0.00094 (quanh EMA), dừng lỗ dưới ≈0.00082, TP1 ≈0.0011 (161.8), TP2 ≈0.00127 (261.8).
- Tính từ điểm vào giữa ≈0.00093: dừng lỗ cách ≈11.8%; RR tới TP1 ≈1.55; RR tới TP2 ≈3.1. Dừng lỗ xa như vậy nên phải giảm khối lượng (với 10.000$ và mức lỗ 50$: khối lượng ≈ 50 / 0.118 ≈ 424$).

## 6. Kế hoạch dựng minh họa (số tròn)

- Xu thế tăng: `P0 = 100`, `P1 = 140`, nhịp hồi về `P2 = 120`; giá đã đóng cửa trên 140.
- `AB = 40` → 0.618 = 144.72 · 1.0 = 160 · 1.618 = 184.72 · 2.618 = 224.72.
- Vào 138 (test lại mức 140), dừng lỗ 118 (14.5%): RR tới 160 = 1.10; tới 184.72 = 2.34; tới 224.72 = 4.34.
- Khối lượng với vốn 10.000$ và mức lỗ 50$: `50 / 0.1449 = 345$` (không vướng trần 10% = 1.000$). Chốt 50% ở 160 (hoặc 184.72), dời dừng lỗ về 138, phần còn lại tới 224.72.

## 7. Khối lượng (tr.59)

| Vốn | Mức lỗ | Dừng lỗ cách vào | Khối lượng |
|---|---|---|---|
| 10.000$ | 50$ | 5% | 1.000$ (bằng trần 10%) |
| 10.000$ | 50$ | 10% | 500$ |
| 10.000$ | 50$ | 12% | ≈ 417$ |
| 10.000$ | 50$ | 1% | 5.000$ theo công thức, bị chặn trần còn 1.000$ |

## 8. Bảng 10 lệnh và kỳ vọng (tr.58)

Thắng +100$, thua −50$ (RR 1:2), 10 lệnh: 6 thắng 4 thua = +400$; 3 thắng 7 thua = −50$. Hòa vốn ở tỷ lệ thắng 1/(1+2) ≈ 33%. Kỳ vọng với p = 60%: `0.6 × 2 − 0.4 = +0.8R` = +40$ mỗi lệnh. Nếu p = 45% và RR = 2: `0.45 × 2 − 0.55 = +0.35R`.

## 9. Đa khung (định tính): EOSBTC (tr.41)

H4: giá trên EMA 34/89 (EMA 89 là đường dày) → `UP`. M15: giá đang dưới EMA → đứng ngoài. Khi một nến M15 đóng cửa vượt lên trên cả hai EMA → `TRIGGER` của setup A; dừng lỗ ở khu vực mà giá nằm dưới EMA (đáy nhịp hồi).

## 10. Hai phản ví dụ phải nhớ

- **WANBTC H4 (tr.36):** có hội tụ giữa giá và MACD/RSI nhưng giá vẫn rơi mạnh → hội tụ chỉ là cảnh báo.
- **BTC tháng 6/2018 (tr.70):** học viên dựng kịch bản "hội tụ gom hàng" (cần ngoi lên vùng 8k); khi giá phá trendline ngay vùng 7.5k rồi 7.3k, kịch bản vỡ. Giảng viên: chỉ cần áp dụng vùng giá trị EMA là thấy hiểu hàng; quy tắc là không đánh ngược sóng.

## 11. Dữ liệu thật, hai thang: BTCUSDT (Binance), nến đã đóng đến 15/12/2026 11:00 UTC+7

Đây **không** phải ví dụ của tài liệu gốc: là lần đọc thật đầu tiên bằng bộ skill, dùng để phát hiện và sửa các chỗ chưa chặt (phiên bản 1.1). Dữ liệu đã lưu ở `evals/btc-two-scale-structure-real-data/files/` (H4 600 nến, H1 600 nến, D1 450 nến; tái tạo bằng `scripts/fetch_klines.py --until`). Chạy lại:

```
python scripts/chart_calc.py analyze --primary evals/btc-two-scale-structure-real-data/files/btcusdt_h4_2026-12-15.csv \
  --entry-frame evals/btc-two-scale-structure-real-data/files/btcusdt_h1_2026-12-15.csv \
  --context evals/btc-two-scale-structure-real-data/files/btcusdt_d1_2026-12-15.csv --symbol BTCUSDT --market margin --tz 7
```

| Mục | Kết quả |
|---|---|
| H4: EMA | giá 45.191,16 dưới EMA 34 (47.463) và EMA 89 (50.270); EMA 89 dốc xuống 3,36%/20 nến → `DOWN` |
| Khoảng cách tới EMA (H4) | EMA 34: −2,5 ATR · EMA 89: −5,6 ATR → chưa quá xa (ngưỡng 4 và 6) |
| Thang chính (5×ATR) | `DOWNTREND` (đỉnh 81.196 → 64.603 → 51.100, đáy 75.736 → 55.130 → 40.833), khớp EMA (`AGREE`) |
| C1, C2 thang chính | C1 64.603 → 40.833 (giảm 36,8%) · C2 đỉnh 51.100 · độ hồi 43,2% → `SHALLOW` · chưa phá 40.833 bằng nến đóng cửa |
| Thang chi tiết (3×ATR) | `DOWNTREND` tạm thời (đáy tạm 45.055 thấp hơn đáy xác nhận 45.649) |
| C1, C2 thang chi tiết | C1 51.100 → 45.649 · C2 đỉnh 48.745 · độ hồi 56,8% → `DEEP` · **đã phá 45.649 bằng nến H4 đóng cửa 07:00** |
| Hai thang | nhãn khác nhau (NÔNG và SÂU) → dùng nhãn thận trọng `DEEP`, báo cả hai |
| Bối cảnh D1 | C1 87.396 → 40.833 (−53,3%, điểm cuối tạm thời) · độ hồi 22,1% → `SHALLOW` · giá thấp hơn EMA 89 là 6,2 ATR (quá xa) |
| H1 | dưới cả hai EMA; EMA 34 −4,1 ATR → **quá xa EMA**; setup A bản bán: `WAIT_PULLBACK` (31 nến liên tiếp dưới cả hai EMA) |
| Phân kỳ H4 (4 điểm xoay gần nhất) | không có |
| Phí (từ v1.6.2) | 0.1% mỗi chiều, giả định: mọi RR và khối lượng dưới đây đã trừ |
| Setup B bản bán (thang chi tiết) | `BROKEN`; neo gần P0 51.100, P1 45.649, P2 48.745; vùng test lại 45.199–46.100. Mục tiêu lấy từ **chu kỳ** giảm D1 (v1.6): đỉnh 87.396 (21/9) → đáy C1 55.130 (21/11) → đỉnh C2 64.603 (23/11), đã phá 3/12 → 100% = 32.337 · 161.8% = 12.397 (261.8% ra giá âm: bỏ) |
| Dừng lỗ rộng 48.970 (3,7 ATR) | RR: 100% = 3,87 · 161.8% = 9,72 → TP1 100% |
| Dừng lỗ chặt 46.325 (0,75 ATR) | RR 17,2 · 43,2, nhưng nhỏ hơn 1 ATR (901) nên dễ bị quét |
| Cản trên đường đi | đáy cũ 40.833 nằm trước TP1 100% → cân nhắc chốt một phần trước cản |
| Khối lượng (vốn 10.000, lỗ 50) với dừng lỗ rộng | 50 / (7,27% + 0,2% phí) ≈ 669 (không vướng trần 1.000) |

**Kết luận mẫu:** spot → `STAND_ASIDE`; bán khống được → `SHORT_ONLY`, setup B bản bán đã phá, nhưng H1 quá xa EMA nên chưa vào ở giá hiện tại: chờ hồi về vùng 45.199–46.100 và nến H1 đóng cửa giữ dưới 45.649. Vô hiệu nếu H4 đóng cửa trên 46.100 (phá hụt: lùi quá vùng test lại; phải đóng cửa dưới 45.649 lần nữa mới xét lại) hoặc trên 48.745. Cảnh báo: nhịp hồi lớn từ đáy 40.833 vẫn có thể quay lại; đây là kịch bản, không phải dự báo.

**Sửa ở 1.6:** bản 1.5 trở về trước lấy mức extension từ neo gần (43.294 · 39.925 · 34.474); tài liệu dạy vẽ từ đầu chu kỳ (tr.21), nên mục tiêu nay lấy từ chu kỳ D1. Lỗi (4) bên dưới vẫn đúng: mức có RR < 1 phải bỏ.

**Các lỗi lộ ra khi dùng thật (đã sửa trong 1.1):** (1) một thang xoay duy nhất chọn nhịp hồi 6,8% làm C1 (độ hồi 119%) hoặc, ở thang thô hơn, chọn C1 hướng lên; (2) điểm đáy đang chạy bị tính là "đáy cao dần" khi nhịp giảm chưa kết thúc; (3) sau cú sập ATR phình ra nên đáy 40.833 chưa được xác nhận ở D1; (4) mức extension 100% có RR 0,71 vẫn được dùng làm TP1; (5) mức extension tính từ C1 quá lớn ra giá âm; (6) các phân kỳ từ tháng 9–10 bị báo như cảnh báo hiện tại; (7) dừng lỗ chặt có RR rất cao nhưng nhỏ hơn 1 ATR.

## 12. Dữ liệu thật, chiều bán và kiểm tra RR của setup A: LINKUSDT (Binance), nến đã đóng đến 16/12/2026 (H4 11:00, H1 14:00, D1 07:00, UTC+7)

Ví dụ minh họa một thời điểm, không phải khuyến nghị. Cả ba khung giảm; giá sát đáy 6.737. Hình minh họa của ví dụ này nằm ở `vi-du-hinh/` (gốc bộ skill), do `scripts/render_chart.py` vẽ.

| Mục | Kết quả |
|---|---|
| EMA H4 | giá 7.041 < EMA34 7.161 < EMA89 7.614 (dốc −3.9%/20 nến); cách EMA 0.7 / 3.3 ATR → chưa quá xa |
| BIAS | `SHORT_ONLY` (spot: `STAND_ASIDE`); EMA và chuỗi đỉnh-đáy đồng thuận một phần (`PARTIAL`) |
| Cấu trúc | thang chính: C1 9.718 → 6.737 (−30.7%), C2 đỉnh 7.190, độ hồi 15.2% → `SHALLOW`; thang chi tiết: C1 7.353 → 6.737, độ hồi 73.5% → `DEEP`; hai nhãn khác nhau nên dùng `DEEP` |
| Setup A (bán, H1) | `TRIGGER`: nến H1 13:00 đóng cửa 6.973 dưới cả hai EMA H1 sau nhịp hồi 4 nến (đỉnh 7.087); mốc hủy là đỉnh swing trước nhịp hồi 7.190 |
| RR của A tới 6.908 / 6.858 / 6.737 | sau phí 0.1%/chiều: dừng lỗ sát 7.111 (0.8 ATR H4): 0.34 / 0.67 / 1.46 · dừng lỗ rộng 7.234 (1.5 ATR H4): 0.19 / 0.37 / 0.81 → **không đạt chuẩn**, bỏ qua |
| Setup B (thang chi tiết) | `WAIT_BREAK`: P0 7.353 · P1 6.737 · P2 7.190; vô hiệu nếu đóng cửa vượt 7.190; vùng test lại 6.650–6.824 |
| Extension | **chưa kéo**: chưa có nến H4 đóng cửa dưới 6.737 (C1 gần chưa tái diễn); ngoài ra chu kỳ giảm D1 (đỉnh 15.777 ngày 29/9) chưa có C1 hoàn tất, nên phá xong vẫn chốt theo cản. Khối lượng nếu bán khi test lại 6.737, dừng lỗ 7.234, lỗ 50 (đã gồm phí): 660 |
| Kịch bản 1 (hồi rồi bán lại) | chờ giá hồi vào 7.004–7.190, nến H1 đóng cửa lại dưới cả hai EMA H1; ví dụ vào ≈7.004, dừng lỗ 7.234 (1.3 ATR H4), mục tiêu 6.737: RR ≈ 1.0 sau phí (vừa chạm mức tối thiểu, sát ranh) |
| Cảnh báo | MACD H4 đo bằng cột histogram không có hội tụ; đo bằng đường MACD thì đáy 6.737 (−0.10) cao hơn đáy 6.908 (−0.14) và 6.858 (−0.46). D1: nến 14/12 đóng cửa 6.891, dưới điểm cuối C1 6.996; 6.737 là mức thấp nhất trong 999 nến D1 (từ 22/03/2024); cụm đáy 6.737–7.150 đã bị thử 5 lần |

**Kết luận mẫu:** `SHORT_ONLY` · A đã `TRIGGER` nhưng RR không đạt, B chờ phá 6.737 · CHỜ. Vô hiệu nếu H4 đóng cửa trên EMA 34 (bias bán tạm thành đứng ngoài), trên 7.190 (B hết hiệu lực) hoặc trên 7.353 (phá cấu trúc thang nhỏ). Đây là kịch bản, không phải dự báo.

## 13. Dữ liệu thật, FX và hồ sơ `fx`, bộ khung FX (4h bối cảnh, 1h chính, 15m vào lệnh): USDJPY (Yahoo Finance), nến đã đóng đến 17/12/2026 10:00 (UTC+7)

Ví dụ minh họa một thời điểm, không phải khuyến nghị, và **mọi thứ về FX là [ADD]** (xem `fx-profile.md`). Dữ liệu đã lưu ở `evals/usdjpy-fx-profile-real-data/files/` (H4, H1, M15, mỗi khung 600 nến; nến cuối còn đang chạy nên `closed = 0`); ba hình `USDJPY_20261217-1000_{4h,1h,15m}.png` ở `vi-du-hinh/` (gốc bộ skill). Chạy lại (hồ sơ `fx` tự nhận vì tên mã là cặp tiền; khung chính là H1, khung vào lệnh là M15, khung bối cảnh là H4):

```
python scripts/chart_calc.py analyze --primary evals/usdjpy-fx-profile-real-data/files/usdjpy_h1_2026-12-17.csv \
  --entry-frame evals/usdjpy-fx-profile-real-data/files/usdjpy_m15_2026-12-17.csv \
  --context evals/usdjpy-fx-profile-real-data/files/usdjpy_h4_2026-12-17.csv --symbol USDJPY --market margin --tz 7 \
  --entry 162.0 --stop 161.60 --equity 10000 --risk 50
```

| Mục | Kết quả |
|---|---|
| Hồ sơ và bộ khung | `fx` (tự nhận), bộ khung khớp (H4 + H1, vào lệnh M15): EMA 89 phẳng khi đổi dưới 0.65 ATR/20 nến, không đặt trần % vốn; dữ liệu không có khối lượng |
| Xu hướng chính, hai khung | H4 `UP` (EMA 89 +0.336% giá = **+1.94 ATR**) và H1 `UP` (+0.109% = **+1.32 ATR**) → **đồng thuận**; EMA và chuỗi đỉnh-đáy của H1 `AGREE` |
| Cùng dữ liệu, hồ sơ crypto (`--asset-class crypto`) | mốc 1% giá: H1 chỉ đổi 0.109% (< 1%) nên EMA 89 "phẳng" → `UNCLEAR` → `STAND_ASIDE`, khối lượng bị trần 10% chặn còn 1.000; có cờ "khác bộ khung của hồ sơ crypto". Kết luận đảo ngược chỉ vì mốc đo, đúng là lý do có hồ sơ `fx` |
| H1 (khung chính) | giá 162.108 trên EMA 34 (162.034) và EMA 89 (161.804); EMA 34 +0.6 ATR · EMA 89 +2.3 ATR → chưa quá xa (ngưỡng 4 và 6); ATR(14) = 0.134 yen (0.08% giá) |
| H1 thang chính (5×ATR) | `UPTREND` (1.7 điểm xoay/100 nến); C1 160.142 → 161.682 (+1.0%, 8/12 07:00 đến 10/12 02:00), C2 đáy 160.730 (10/12 08:00), độ hồi 61.8% → `DEEP`; đã phá 161.682 bằng nến H1 đóng cửa 10/12 22:00 |
| H1 thang chi tiết (3×ATR) | `UPTREND` (3.9 điểm xoay/100 nến); C1 160.956 → 162.140 (11/12 16:00 đến 15/12 21:00), C2 đáy 161.661 (16/12 01:00), độ hồi 40.5% → `SHALLOW`; **đã phá 162.140 bằng nến H1 đóng cửa 16/12 23:00** (10 nến trước) |
| Hai thang | nhãn khác nhau (`DEEP` so với `SHALLOW`) → dùng nhãn thận trọng `DEEP` và nói rõ cả hai số |
| H4 (khung bối cảnh) | `UP`: giá 162.106 trên EMA 34 (161.617) và EMA 89 (160.913); EMA 34 +1.7 ATR · EMA 89 +4.3 ATR (chưa quá xa). Thang chính `UPTREND`: C1 156.072 → 160.188 (+2.6%, 23/10 đến 13/11), C2 đáy 158.408 (21/11), độ hồi 43.2% `SHALLOW`, đã phá bằng nến đóng cửa 1/12 21:00. Thang chi tiết: C1 158.408 → 161.478, C2 đáy 160.142 (8/12), độ hồi 43.5% `SHALLOW` |
| Khung vào M15 | giá 162.108 nằm giữa EMA 34 (162.127) và EMA 89 (162.083) → `BETWEEN`; EMA 89 M15 chỉ đổi +0.012% = +0.31 ATR (phẳng) |
| Setup A (mua, M15) | `PULLED_BACK`: 1 nến M15 đóng cửa lệch phía, cực trị nhịp hồi 162.086; chờ một nến M15 đóng cửa trên cả hai EMA → `TRIGGER`; vô hiệu nếu đóng cửa dưới 161.818 (đáy swing trước nhịp hồi) trước khi kích hoạt |
| Setup B (thang chi tiết, H1) | `RETEST_IN_ZONE` (đã phá 10 nến trước); neo gần P0 160.956 · P1 162.140 · P2 161.661; vùng test lại 162.073–162.207 (giá 162.108 nằm trong vùng). Mục tiêu từ **chu kỳ** tăng H4 (v1.6): 152.881 (8/9) → 159.036 (24/9) → 156.072 (23/10), đã phá 11/11 → 100% = 162.227 (đã đạt) · 161.8% = 166.031 · 261.8% = 172.186 |
| Phí (từ v1.6.2) | spread 2 pip khứ hồi, giả định: mọi RR và khối lượng dưới đây đã trừ |
| Dừng lỗ rộng 161.628 (3.8 ATR H1, 0.32%) | RR: 100% = 0.13 (**bỏ**) · 161.8% = 7.27 · 261.8% = 18.83 → TP1 161.8%, TP2 261.8% |
| Dừng lỗ chặt 162.040 (0.75 ATR H1) | RR 0.56 (bỏ) · 32.2 · 83.3, nhưng nhỏ hơn 1 ATR nên dễ bị quét |
| Kế hoạch ví dụ (vào 162.00, dừng lỗ 161.60 = 0.247%) | 100% = 162.227 chỉ có RR 0.49 nên bỏ; TP1 161.8% = 166.031 (RR 9.55), TP2 261.8% = 172.186 (RR 24.20). Mục tiêu của chu kỳ rất xa so với dừng lỗ ngắn trên H1 nên RR trên giấy lớn bất thường: cân nhắc chốt một phần ở đỉnh cũ gần nhất [ADD]. Khối lượng (vốn 10.000, lỗ 50): 50 / (0.247% + 0.012% spread) = **19.286 USD ≈ 0.19 lot** (USD là tiền cơ sở nên đơn vị cơ sở bằng giá trị danh nghĩa), gấp 1.9 lần vốn: bắt buộc kiểm ký quỹ (đòn bẩy 30 cần ≈ 643 USD); spread 2 pip bằng 5% dừng lỗ ngắn 40 pip |
| Cảnh báo | phân kỳ giảm H1 (11/12 → 15/12) đã `FAILED` (giá đi tiếp); hội tụ tăng H4 17 đến 21/11 còn `STANDING` (cũ); thang chi tiết H1 có 3.9 điểm xoay/100 nến, sát cận dưới của khoảng 4-8; độ hồi hai thang khác nhau. Đỉnh 162.264 (16/12) vừa chạm; chưa có cản lớn nào của thang chính nằm giữa giá và mục tiêu |
| [NGOÀI PHẠM VI] | chính sách ngân hàng trung ương, can thiệp tỷ giá (cặp JPY từng bị can thiệp; bộ skill không nhìn thấy nguyên nhân kiểu này), lịch tin, swap, trượt giá, phiên giao dịch |

**Kết luận mẫu:** hồ sơ `fx`, bộ khung FX → `LONG_ONLY` (H4 và H1 cùng tăng) · B đã phá và đang test lại vùng 162.073–162.207, A đang hồi (1 nến M15 giữa hai EMA) · CHỜ nến M15 đóng cửa lại trên cả hai EMA (khi đó A `TRIGGER`), rồi kiểm tra RR trước khi vào. Vô hiệu nếu M15 đóng cửa dưới 161.818 (đáy swing trước nhịp hồi) trước khi kích hoạt, hoặc H1 đóng cửa dưới 162.073 (phá hụt: lùi quá vùng test lại) hay dưới 161.661 (P2). H1 đóng cửa dưới EMA 34 (khoảng 162.03) thì BIAS mua tạm thành đứng ngoài; H4 chuyển `DOWN` thì hai khung ngược nhau, cũng đứng ngoài. Đây là kịch bản, không phải dự báo hay lời khuyên đầu tư; kết quả chưa được kiểm chứng ngoài mẫu.

### 13b. Cùng dữ liệu, bộ khung crypto đặt cho FX (H4 chính, H1 vào lệnh, D1 bối cảnh): vì sao FX có bộ khung riêng

Bản 1.3 đọc USDJPY ở cùng thời điểm bằng bộ khung của crypto. Dữ liệu D1 vẫn lưu ở cùng thư mục (`usdjpy_d1_2026-12-17.csv`), nên chạy lại được; `analyze` nay ghi cờ "khác bộ khung của hồ sơ fx". Kết quả của cách đọc đó: H4 `UP` (+1.94 ATR) và D1 `UP` (+0.99 ATR) đồng thuận → `LONG_ONLY`; thang chi tiết H4 có C1 158.408 → 161.478, C2 đáy 160.142, độ hồi 43.5% `SHALLOW`, đã phá 26 nến H4 trước, lần phá đó hụt (đóng cửa 161.202 dưới vùng) rồi phá lại 17 nến trước; setup A (H1) `WAIT_PULLBACK` (12 nến H1 liên tiếp trên cả hai EMA); setup B `BROKEN`, vùng test lại 161.338–161.618, mục tiêu từ chu kỳ tăng D1 100% = 162.227 (đã đạt) · 161.8% = 166.031 · 261.8% = 172.186; dừng lỗ rộng 160.072 cách 5.0 ATR H4 (140.6 pip, 0.871%) cho RR sau spread 2 pip 0.51 (bỏ) · 3.18 · 7.49, khối lượng 50 / (0.871% + 0.012%) = 5.662 USD ≈ 0.057 lot. Cùng một thị trường, cùng giá 162.11, hai bộ khung cho hai kế hoạch khác hẳn về cỡ: dừng lỗ 140 pip và 0.057 lot so với 40 pip và 0.19 lot ở mục 13. Bộ khung FX (4h + 1h, vào 15m) là nhịp giao dịch ngắn hơn bộ khung crypto (1d + 4h, vào 1h), kéo theo dừng lỗ ngắn hơn và giá trị danh nghĩa lớn hơn cho cùng mức lỗ cố định, nên kiểm ký quỹ và spread càng quan trọng. Hai kết quả không mâu thuẫn nhau: chúng trả lời hai câu hỏi ở hai nhịp khác nhau.
