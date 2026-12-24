# Backtest bộ skill chart-* v1.6.2

Chạy ngày 18/12/2026, nến đã đóng đến 17/12/2026. Đây là kiểm thử trên quá khứ, không phải lời khuyên đầu tư.

## Kết luận

**Chưa có bằng chứng bộ luật này có lợi thế.** Forex lỗ rõ. Crypto lãi trên giấy nhưng phần lãi phụ thuộc vào một đợt giá rơi.

| | Số lệnh | Thắng | Trung bình mỗi lệnh | Khoảng tin cậy 95% | Tổng | Đổi ra vốn ¹ | Sụt sâu nhất |
|---|---|---|---|---|---|---|---|
| Crypto: 6 mã, 10/2025 – 12/2026 | 143 | 46% | **+0,52R** | −0,01 đến +1,11 | +75R | +21% | −5% vốn |
| Forex: 9 cặp, 04/2025 – 12/2026 | 452 | 30% | **−0,22R** | −0,39 đến −0,03 | −100R | −50% | −78% vốn |

- **R** là lãi hoặc lỗ tính theo mức rủi ro của chính lệnh đó: dính dừng lỗ là −1R. Mọi số đã trừ phí.
- **Khoảng tin cậy** là vùng mà con số trung bình thật có thể nằm. Vùng chứa số 0 thì chưa biết là lãi hay lỗ.
- ¹ Rủi ro 0,5% vốn mỗi lệnh. Crypto áp trần 10% vốn mỗi lệnh của skill: 128/143 lệnh bị cắt khối lượng, rủi ro thật trung vị còn 0,25%.

![Lãi lỗ cộng dồn](lai-cong-don.png)

**Forex**
- Lỗ kể cả khi bỏ phí (−0,13R mỗi lệnh) và lỗ ở mọi biến thể đã thử.
- 7/9 cặp lỗ, nặng nhất là USDCHF (−38R).
- Khối lượng rất lớn so với vốn vì dừng lỗ sát: trung vị 2,5 lần, có lệnh 6,5 lần.

**Crypto**
- Toàn bộ lãi đến từ lệnh bán (+93R). Lệnh mua lỗ (−19R). Trong giai đoạn này BTC giảm 62%, ETH 68%, SOL 75%.
- Bỏ 7 lệnh lãi nhất (5% số lệnh) thì chỉ còn +13R trên +75R.
- **Nếu bạn chỉ giao dịch spot (chỉ mua), giai đoạn này lỗ (−19R).**

## Tín hiệu có hơn vào lệnh ngẫu nhiên không?

Giữ nguyên chiều, khoảng cách dừng lỗ và mục tiêu, nhưng chọn thời điểm vào ngẫu nhiên (cùng lúc xu hướng cho phép chiều đó), lặp 200 lượt.

| Nhóm | Theo tín hiệu | Ngẫu nhiên (trung bình) | Số lượt ngẫu nhiên đạt bằng hoặc hơn |
|---|---|---|---|
| Setup A, crypto (129 lệnh) | +0,44R | +0,13R | 5% |
| Setup B, crypto (14 lệnh) | +1,28R | +0,53R | 18% |
| Setup A, forex (351 lệnh) | −0,24R | −0,15R | 84% |
| Setup B, forex (101 lệnh) | −0,15R | −0,17R | 44% |

Không nhóm nào hơn ngẫu nhiên một cách rõ ràng. Gần nhất là setup A crypto (5%), nhưng tôi đã so nhiều nhóm nên con số đó vẫn có thể do may.

## Dính dừng lỗ nhiều có phải do giá đi ngang?

Không thấy bằng chứng. Tôi chia lệnh theo mức đi ngang lúc vào, đo trên 50 nến khung chính trước tín hiệu, bằng ba thước đo chốt trước khi xem kết quả. Bảng là **tỷ lệ dính dừng lỗ** của Forex (452 lệnh, mỗi nhóm khoảng 150 lệnh):

| Thước đo | Đi ngang nhất | Giữa | Có xu hướng nhất |
|---|---|---|---|
| Số lần giá đổi vùng quanh hai EMA (từ 8 lần là đi ngang nhất) | 65% | 73% | 73% |
| EMA 89 đổi bao nhiêu ATR trong 20 nến | 70% | 72% | 69% |
| Hiệu suất đường đi của Kaufman | 68% | 70% | 73% |

- Tỷ lệ gần như phẳng quanh 70%, chênh lệch không có ý nghĩa thống kê (p từ 0,18 trở lên).
- Lệnh vào lúc có xu hướng rõ nhất lãi lỗ tốt hơn khoảng 0,2 đến 0,3R mỗi lệnh (về quanh 0R, so với −0,2 đến −0,4R), nhưng chênh lệch cũng chưa có ý nghĩa thống kê và nhóm tốt nhất vẫn chưa có lãi.
- Crypto (143 lệnh) không ủng hộ giả thuyết đi ngang: nhóm đi ngang nhất không thua hơn.

**Giải thích hợp lý hơn là khoảng cách dừng lỗ và mục tiêu.** TP1 thường xa gấp 1,9 lần dừng lỗ (trung vị). Với tỷ lệ đó, nếu giá đi ngẫu nhiên không có xu hướng thì khoảng 67% lệnh chạm dừng lỗ trước. Vào ngẫu nhiên (cùng chiều, cùng khoảng cách, 100 lượt) cho 67% dính dừng lỗ (90% số lượt trong 64–71%), thắng 32%, −0,16R mỗi lệnh. Tín hiệu thật: 70%, 30%, −0,22R. Vậy tỷ lệ dính dừng lỗ cao là hệ quả của cấu hình này, và tín hiệu chưa tăng được xác suất đúng hướng.

Giới hạn: chỉ thử ba thước đo, đo trạng thái trước khi vào (thị trường có thể đổi sau đó), và mỗi nhóm chỉ khoảng 150 lệnh nên chênh lệch dưới khoảng 10 điểm phần trăm khó thấy.

**Lệch giữa chữ và mã (đã sửa ở v1.7):** lúc chạy backtest, `chart-trend-filter/SKILL.md` ghi giá cắt qua lại EMA liên tục là `UNCLEAR` nhưng `chart_calc.py` chỉ đo EMA 89 phẳng. Từ v1.7 `analyze` đếm số lần giá đổi phía và cảnh báo (không tự đổi BIAS), chữ và mã đã khớp.

## Đổi giả định thì sao (trung bình mỗi lệnh)

| Biến thể | Crypto | Forex |
|---|---|---|
| **Luật gốc** | **+0,52R** | **−0,22R** |
| Không tính phí | +0,66 | −0,13 |
| Phí bằng một nửa | +0,53 | −0,19 |
| Chốt hết ở TP1 (không chia đôi) | +0,09 | −0,11 |
| Giữ tối đa 10 ngày | +0,30 | −0,15 |
| Giữ tối đa 60 ngày | +0,53 | −0,19 |
| Chỉ dùng dừng lỗ sát | +0,36 | −0,23 |
| Chỉ dùng dừng lỗ rộng | +0,39 | −0,26 |
| Không lọc phân kỳ | +0,50 | −0,17 |
| Không nghỉ sau 3 lần thua | +0,51 | −0,22 |
| Vẫn vào khi C2 hồi quá 76,4% | +0,43 | −0,22 |
| Setup B không xét khung vào | +0,52 | −0,22 |
| Chỉ vào khi C2 hồi ≤ 50% | +0,84 | −0,08 |
| Giả định xấu nhất trong nến chạm TP1 | +0,52 | −0,22 |

- **Lãi crypto đến từ việc giữ lâu.** 24 lệnh giữ đủ 30 ngày mang về +119R. Chốt hết ở TP1 thì trung bình chỉ còn +0,09R.
- **Hướng đáng thử tiếp:** chỉ vào khi C2 hồi ≤ 50% (crypto 96 lệnh, khoảng tin cậy +0,09 đến +1,62). Tôi thấy nó sau khi đã so nhiều biến thể trên cùng dữ liệu, nên phải kiểm trên dữ liệu khác rồi mới tin.

## Cách làm

Chạy đúng `chart_calc.analyze` của bộ skill tại **mỗi nến đã đóng**. Crypto đọc 1d + 4h và vào ở 1h; forex đọc 4h + 1h và vào ở 1h.

Luật mô phỏng, chốt theo tài liệu skill:
- Chỉ vào theo chiều xu hướng (cả mua lẫn bán). Giá vào là giá mở cửa nến kế tiếp.
- Dừng lỗ: thử phương án sát rồi rộng, lấy phương án đầu tiên cách giá vào từ 1 ATR khung chính và có mục tiêu RR ≥ 1 sau phí.
- Mục tiêu: Fibo extension của chu kỳ; chưa được thì cản gần nhất hoặc điểm cuối C1.
- Chốt 50% ở TP1 rồi dời dừng lỗ về điểm vào.
- Bỏ tín hiệu khi giá quá xa EMA, có phân kỳ ngược, C2 hồi quá 76,4%, hoặc (setup B) khung vào ngược phía.
- Mỗi mã, mỗi setup chỉ một lệnh mở. Thua 3 lần liên tiếp thì nghỉ.
- Phí: crypto 0,1% mỗi chiều, forex 2 pip. Đây là giả định, chưa phải phí thật của bạn.

Những điểm tài liệu không quy định, tôi tự chọn:
- Giữ lệnh tối đa 30 ngày.
- Nến chạm cả dừng lỗ lẫn mục tiêu thì tính dính dừng lỗ.
- Mốc "cách từ 1 ATR" áp cho cả setup B.
- Nghỉ sau 3 lần thua kéo dài tới khi xu hướng đổi.

Đã kiểm:
- **Không nhìn trước:** cắt bỏ dữ liệu tương lai rồi chạy lại, mọi quyết định trước điểm cắt giữ nguyên (thử trên ETHUSDT và EURUSD).
- **Tính lại độc lập** 647 lệnh (gồm cả mẫu forex 15m): giá vào, lý do thoát và R khớp hết.
- **Chạy lại được:** chạy lại từ nến đã lưu trong `du-lieu/` ra đúng từng lệnh.
- Lượt chạy đầu bỏ sót hai luật (76,4% và khung vào cho setup B). Thêm vào thì kết luận không đổi.

## Lỗi trong bộ skill phát hiện được (đã sửa ở v1.7)

Lúc chạy backtest (v1.6.2), ở hình khung vào lệnh, khi điểm cuối C1 đã nằm **sau** giá vào, `render_chart.py` vẫn tính RR tới đó như một mục tiêu. Ví dụ tín hiệu mua BNBUSDT ở 946,79 mà hình ghi "đỉnh C1 923,93 · RR 3.65".

- Xảy ra ở 247/3768 tín hiệu setup A (7%).
- Trong đó 24 lần hình còn ghi **đạt chuẩn**.
- `chart_calc.py` tính đúng, nên số liệu backtest không bị ảnh hưởng.
- Từ v1.7 điểm cuối C1 đã bị vượt thì không còn được lấy làm mục tiêu; `render_chart.py selftest` kiểm đúng ca BNBUSDT này.

![Ví dụ lỗi](loi-muc-tieu-sau-gia.png)

## Chưa kiểm được

- Trượt giá, funding, lãi vay khi bán, swap. Dừng lỗ sát làm trượt giá ảnh hưởng mạnh.
- Chỉ một giai đoạn, và crypto là thị trường giảm. Các mã crypto thường đi cùng nhau nên 6 mã không phải 6 mẫu độc lập.
- Binance còn nến nhiều năm trước, có cả giai đoạn giá tăng. Chưa tải và chưa thử.
- Forex vào ở 15m chỉ có 2 tháng dữ liệu: setup A 44 lệnh (+0,67R), setup B 8 lệnh. Quá ít để kết luận.
- Setup C (mua sau khi gom hàng) và phần đánh giá bằng mắt của người đọc biểu đồ chưa được mô phỏng.
- Không tối ưu tham số nào.

## Chạy lại

Ngày 24/12/2026, tín hiệu và lệnh của luật gốc được tính lại bằng mã v1.12.2: trùng khớp 595/595 lệnh, nên các con số ở trên vẫn đúng với bản hiện tại.

```powershell
cd D:\MCP_CLAUDE\SKILL_CHART\backtest
```

```powershell
..\.venv\Scripts\python -B -I chay_tat_ca.py
```

```powershell
..\.venv\Scripts\python -B -I kiem_tra_backtest.py du-lieu
```

| Tệp | Nội dung |
|---|---|
| `ket-qua/lenh_goc.csv` | từng lệnh của luật gốc (mỗi biến thể một tệp `lenh_*.csv`) |
| `ket-qua/thong_ke.txt`, `tien.txt` | bảng đầy đủ theo setup, mã, nửa năm; quy đổi ra % vốn |
| `tin_hieu.py`, `mo_phong.py` | trích tín hiệu; mô phỏng lệnh |
| `du-lieu/` | nến đã dùng (Binance, Yahoo) |
