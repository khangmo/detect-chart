# Theo xu hướng trên D1, thoát bằng dừng lỗ kéo theo: kết quả

Chạy ngày 25/12/2026. Luật và tiêu chí chốt trước trong [LUAT.md](LUAT.md). Đây là kiểm thử trên quá khứ, không phải lời khuyên đầu tư.

## Kết luận: KHÔNG ĐẬU

Giai đoạn kiểm (vào lệnh 01/2022 – 12/2026), danh mục trần 10 lệnh:

| | Số lệnh | Thắng | R mỗi lệnh | Khoảng 95% | Tổng | Vốn (0,5%/lệnh) | Sụt sâu nhất |
|---|---|---|---|---|---|---|---|
| Luật thử | 508 | 31% | **−0,125** | −0,250 đến +0,020 | −63,5R | −28% | −34% |

- Tiêu chí 1 (dương, cận dưới trên 0): **không đạt**.
- Tiêu chí 2 (hơn phân vị 95 của vào ngẫu nhiên): **không đạt**. Ngẫu nhiên trung bình −0,077R, phân vị 95 là +0,001R; luật thật chỉ hơn 15,9% số lượt.
- Không phải do phí giả định: bỏ swap còn −0,049R, bỏ hết phí vẫn −0,039R.
- Không phải do trần 10 lệnh: lấy mọi tín hiệu cũng âm (709 lệnh, −0,143R).

![Lãi lỗ cộng dồn](ket-qua/lai-cong-don.png)

## Tách nhỏ (chỉ để tham khảo, không dùng để chọn lại)

| Nhóm, từ 2022 | Số lệnh | R mỗi lệnh | Khoảng 95% |
|---|---|---|---|
| Forex | 381 | −0,198 | −0,320 đến −0,079 |
| Vàng | 17 | +0,284 | −0,315 đến +0,961 |
| Crypto | 110 | +0,066 | −0,290 đến +0,522 |
| Mua | 283 | −0,012 | −0,183 đến +0,197 |
| Bán | 225 | −0,268 | −0,411 đến −0,116 |

Cả năm năm 2022–2026 đều âm nhẹ đến âm rõ. Trước 2022: forex −0,076R, vàng +0,472R (58 lệnh), crypto +0,578R (73 lệnh).

Vàng và crypto dương ở cả hai giai đoạn, nhưng ở giai đoạn kiểm khoảng sai số chứa số 0. Chọn riêng hai nhóm này sau khi đã xem kết quả là chọn theo quá khứ. Muốn theo hướng đó thì phải kiểm trên dữ liệu chưa dùng (ví dụ ghi lệnh giả từ nay).

## Dữ liệu và chỗ đã sửa

- Forex và vàng từ Yahoo Finance (vàng là hợp đồng tương lai GC=F), crypto từ Binance spot.
- Nến ngày forex của Yahoo có "close" bằng giá đầu ngày. Đã sửa (close = open nến kế) **trước khi chạy**; sau sửa lệch trung vị khoảng 1–18 pip so với nến ngày dựng từ nến 1h trong 2025–2026 (`doi_chieu.py`).
- Sửa này khiến giá vào trùng giá đóng cửa của nến tín hiệu.

## Giới hạn

- Swap và funding là giả định, không phải bảng của sàn. Chưa tính trượt giá.
- Sáu đồng crypto được chọn vì hiện còn lớn, nên kết quả crypto có thể đẹp hơn thực tế.
- Chỉ thử một bộ luật. Kết quả không nói rằng mọi cách theo xu hướng đều không dùng được.
- Không có chỉ số, trái phiếu, hàng hóa ngoài vàng.

## Chạy lại

```powershell
cd C:\ONEEMPOWER\DRAW_CHART\backtest\xu-huong-d1
```

```powershell
..\..\.venv\Scripts\python.exe -B tai_du_lieu.py
```

```powershell
..\..\.venv\Scripts\python.exe -B kiem.py
```

```powershell
..\..\.venv\Scripts\python.exe -B chay.py
```

| Tệp | Nội dung |
|---|---|
| `LUAT.md` | luật và tiêu chí đậu |
| `mo_phong.py`, `nen.py`, `chay.py` | mô phỏng, làm sạch nến, chạy |
| `kiem.py` | tự kiểm: ca dựng tay, không nhìn trước, tính lại độc lập (đều đạt) |
| `ket-qua/` | `tom_tat.txt` (mọi số), `lenh.csv` (từng lệnh), biểu đồ |
| `du-lieu/` | nến đã dùng |
