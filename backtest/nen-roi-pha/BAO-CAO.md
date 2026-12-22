# Backtest mô-típ "nén rồi phá"

Chạy ngày 21/12/2026, nến đã đóng đến 17/12/2026. Đây là kiểm thử trên quá khứ, không phải lời khuyên đầu tư.

## Kết luận

**Trên dữ liệu có sẵn, mô-típ "nén rồi phá" không cho thấy lợi thế.** Trước phí, kết quả quanh mức hòa vốn; sau phí hơi âm; vào ngẫu nhiên với cùng cấu hình dừng lỗ và mục tiêu cho kết quả tương đương hoặc tốt hơn.

| Thị trường | Lệnh | Thắng | Dính SL | Trung bình mỗi lệnh | Khoảng tin cậy 95% | Trước phí | Vào ngẫu nhiên, cùng cấu hình |
|---|---|---|---|---|---|---|---|
| Forex 1h, 9 cặp, 04/2025–12/2026 | 442 | 62% | 36% | **−0,05R** | −0,14 đến +0,03 | −0,01R | −0,04R |
| Forex 15m, 9 cặp, chỉ khoảng 2 tháng | 154 | 55% | 40% | **−0,10R** | −0,20 đến +0,01 | 0,00R | −0,07R |
| Crypto 1h, 6 mã, 10/2025–12/2026 | 264 | 62% | 37% | **−0,10R** | −0,21 đến +0,01 | −0,03R | −0,01R |

*R là mức lỗ của một lệnh dính dừng lỗ. Mọi số đã trừ phí (crypto 0,1% mỗi chiều, Forex 2 pip, đều là giả định).*

- **Tỷ lệ thắng 62% không phải lợi thế.** RR dự kiến tới TP1 chỉ khoảng 0,68 (dừng lỗ ở biên đối diện của hộp, TP1 bằng đúng bề cao hộp). Vào ngẫu nhiên với cùng cấu hình cũng thắng 61% (Forex) và 65% (crypto). Một hệ thống có tỷ lệ thắng cao vì RR dưới 1 vẫn có kỳ vọng bằng 0 hoặc âm sau phí.
- **Sau nến phá, giá không đi theo hướng phá nhiều hơn ngẫu nhiên.** Xác suất chạm +1 ATR trước −1 ATR trong 24 nến: Forex 1h 48,9% so với 49,4% của các nến ngẫu nhiên cùng chiều (p = 0,57); crypto 47,5% so với 52,0% (p = 0,94).
- **"Nén" không làm điểm phá tốt hơn.** Hộp rộng (không nén) cũng cho 48,8% ở Forex 1h. Chia mọi điểm phá thành ba nhóm theo độ nén thì không có xu hướng: Forex 1h 50,1% / 51,6% / 49,4% (nén nhất, giữa, rộng nhất), nhóm nén nhất ở crypto và Forex 15m còn kém nhất.
- **Biên độ có mở rộng không?** Forex 1h: 4,9 ATR trong 24 nến sau, bằng đúng mức nền 4,9. Crypto 5,5 so với 4,8 và Forex 15m 5,4 so với 5,0: mở rộng nhẹ nhưng không có hướng ưu tiên.

## Định nghĩa (chốt trước khi chạy, rút từ các ảnh EXPECTED và First–Later)

- **Hộp** = 16 nến đã đóng liền trước nến tín hiệu. **Nén** = bề cao hộp ≤ 3 ATR. **Dán biên** = nến đóng cửa liền trước nằm trong 35% bề cao hộp tính từ biên sắp bị phá. **Biên được thử** = ít nhất 2 nến có cực trị trong 15% bề cao hộp tính từ biên đó.
- **Phá** = nến tín hiệu đóng cửa vượt biên **theo hướng BIAS của skill** (BIAS giảm thì phá biên dưới để bán). Chỉ lấy nến phá đầu tiên.
- **Giao dịch:** vào ở giá mở cửa nến kế; dừng lỗ = biên đối diện ∓ 0,25 ATR (bỏ nếu nhỏ hơn 1 ATR); TP1 = 1,0 × bề cao hộp, TP2 = 1,618 × bề cao hộp tính từ biên bị phá; chốt 50% ở TP1 rồi dời dừng lỗ về điểm vào; giữ tối đa 5 ngày; một lệnh mỗi mã; thua 3 lần liên tiếp thì nghỉ tới khi BIAS đổi.
- Khung: Forex 1h (đọc xu hướng 4h + 1h), Forex 15m, crypto 1h (đọc xu hướng 1d + 4h). Dữ liệu và tín hiệu BIAS như backtest setup A/B.

Từ 2.813 nến phá đầu tiên theo BIAS ở Forex 1h, 591 nến đạt mô-típ, còn 442 lệnh sau luật một lệnh mỗi mã và nghỉ sau 3 lần thua.

## Kết quả chi tiết

- **Crypto mua:** −0,21R (85 lệnh, khoảng tin cậy −0,39 đến −0,03), thua rõ. **Crypto bán:** −0,05R (179 lệnh), dù giai đoạn này BTC giảm 62%.
- **Forex 1h:** mua −0,04R (278 lệnh), bán −0,08R (164 lệnh). Theo mã: 8/9 cặp âm (nặng nhất EURJPY −11R), chỉ USDCAD dương (+8R).
- **Thoát (Forex 1h):** 159 dính dừng lỗ, 131 hòa vốn sau khi chốt nửa, 141 chạm TP2, 9 hết hạn. Giữ trung vị 14 nến.
- Chi tiết từng lệnh: [lenh_chinh.csv](ket-qua/lenh_chinh.csv); mọi bảng: [tong_hop.txt](ket-qua/tong_hop.txt).

## Độ nhạy và biến thể: kết luận không đổi

Trung bình R mỗi lệnh khi đổi N (số nến của hộp) và K (độ nén); chỉ để xem kết luận có đổi không, không dùng để chọn tham số:

| | K = 2,5 | K = 3,0 | K = 4,0 |
|---|---|---|---|
| Forex 1h, N = 10 | −0,03 (683 lệnh) | −0,05 (943) | −0,06 (1109) |
| Forex 1h, N = 16 | −0,07 (201) | **−0,05 (442)** | −0,07 (759) |
| Forex 1h, N = 24 | −0,04 (14) | +0,01 (109) | −0,01 (381) |
| Crypto 1h, N = 10 | −0,07 (374) | −0,05 (498) | −0,02 (585) |
| Crypto 1h, N = 16 | −0,15 (123) | **−0,10 (264)** | 0,00 (443) |
| Crypto 1h, N = 24 | +0,08 (13) | −0,04 (71) | +0,03 (254) |

Chỉ ba ô dương (+0,08 với 13 lệnh, +0,03 với 254 lệnh, +0,01 với 109 lệnh), đều nằm trong sai số. Các biến thể khác (mỗi dòng đổi một thứ, Forex 1h / crypto 1h): dừng lỗ giữa hộp −0,06 / −0,12; thoát một lần ở 1R −0,04 / −0,09; thoát ở 2R −0,07 / −0,01; giữ 30 ngày −0,06 / −0,10; bỏ luật nghỉ sau 3 lần thua −0,05 / −0,10; chỉ cần nén −0,07 / −0,08; **không tính phí −0,01 / −0,03**; phí bằng một nửa −0,03 / −0,06.

**Bộ lọc xu hướng đơn giản thay cho BIAS** (giá ngoài cả hai EMA và EMA 34 đúng phía EMA 89, như trong ảnh): Forex 1h −0,05R (765 lệnh), Forex 15m −0,10R, crypto −0,07R; cùng kết luận, nên BIAS của skill không phải nguyên nhân.

## Giới hạn

- **Khung thời gian:** các ví dụ của bạn chủ yếu là M5–M15. Dữ liệu 15m của Yahoo chỉ có 60 ngày (154 lệnh) và chưa có M5, nên phần dài nhất là Forex 1h. Kết quả Forex 15m chỉ để tham khảo.
- **Chọn lọc bằng mắt:** người trong ảnh chọn con đẹp nhất trong 25 mã, tôi chỉ có 9 cặp tiền và 6 mã crypto, không có vàng. Phần chọn lọc này không mô phỏng được.
- **Hộp vẽ tay** được xấp xỉ bằng quy tắc "biên của 16 nến". Chưa thử: TPS (phá trendline, test lại hộp rồi chạy tiếp), vào ở test lại, hộp nhiều biên vẽ bằng mắt, giờ giao dịch và tin tức.
- **Crypto** chỉ có một giai đoạn giảm mạnh (BTC −62%). Phí giả định; không tính trượt giá, swap, funding.
- Các phép thử bổ sung (liều lượng theo độ nén, biên độ sau phá, bộ lọc xu hướng đơn giản, độ nhạy) được thêm sau khi thấy kết quả chính, để loại trừ các lời giải thích khác. Chúng không dùng để chọn lại tham số.

## Đã kiểm

- **Dữ liệu dựng tay:** hộp nén và nến phá (bán và gương mua), chuỗi nến phá không sinh sự kiện lặp, hộp không dán biên bị loại, BIAS = 0 không có sự kiện, dừng lỗ và mục tiêu đúng công thức, thoát TP1/TP2 và thoát 1R.
- **Không nhìn trước:** cắt bỏ dữ liệu tương lai rồi chạy lại ở cả ba thị trường; sự kiện và lệnh trước điểm cắt y hệt từng số.
- **Tính lại độc lập** 860 lệnh bằng thuật toán khác: khớp lý do thoát và R.
- BIAS tạo lại bằng `tin_hieu.run` khớp bản lưu (thử trên USDJPY 15m).
- Kết quả đầy đủ: [kiem_tra.txt](ket-qua/kiem_tra.txt) (30 phép đạt).

## Chạy lại

```powershell
cd D:\MCP_CLAUDE\Connect-WhatApp\jesse-livermore-fibo\backtest\nen-roi-pha
```

```powershell
..\..\.venv\Scripts\python -B -I chay_nen_pha.py
```

```powershell
..\..\.venv\Scripts\python -B -I kiem_tra_nen_pha.py
```

| Tệp | Nội dung |
|---|---|
| `nen_pha.py` | định nghĩa mô-típ, mô phỏng lệnh, nghiên cứu sự kiện |
| `chay_nen_pha.py` | chạy mọi bảng trong báo cáo (khoảng 10 giây) |
| `kiem_tra_nen_pha.py` | bộ tự kiểm; thêm `--bias` để tạo lại BIAS từ đầu (khoảng 30 giây) |
| `cache/` | BIAS từng nến của 24 bộ dữ liệu (tạo bởi `tin_hieu.py` ở thư mục cha) |
