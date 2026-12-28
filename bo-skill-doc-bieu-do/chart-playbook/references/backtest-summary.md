# Kết quả kiểm chứng trên quá khứ (backtest cơ học)

> **EN TL;DR.** Two mechanical backtests of this skill set exist (18 and 21 December 2026). They found **no evidence of a trading edge**: on 6 crypto symbols (10/2025-12/2026) setups A and B averaged +0.52R per trade over 143 trades (95% CI -0.01 to +1.11), all of it from short trades during a 62-75% bear market; on 9 FX pairs (1h entry, 04/2025-12/2026) they averaged -0.22R over 452 trades (CI -0.39 to -0.03). Neither beat random entries with the same stop/target geometry by a clear margin. The "compression then breakout" pattern seen in the user's example charts was tested separately and also showed no edge. Describe the skill as a disciplined way of reading charts, never as a profitable system.

**Vì sao có tệp này:** tài liệu gốc không có thống kê nào, và các bản trước của bộ skill chỉ ghi "chưa backtest". Tệp này ghi lại những gì đã đo để agent nói đúng về bằng chứng. Mã và báo cáo đầy đủ của backtest không nằm trong gói này; các con số dưới đây lấy từ báo cáo đó. Đây là kiểm thử trên quá khứ, không phải dự báo và không phải lời khuyên đầu tư.

## Cách làm

- Chạy đúng `chart_calc.py analyze` tại **mọi nến đã đóng** của khung vào lệnh, không nhìn trước (mỗi lần chỉ đưa các nến đã đóng đến lúc đó, cửa sổ 600 nến như khi tải thật), ghi lại tín hiệu setup A và B ở trạng thái `TRIGGER`.
- Vào ở giá mở cửa nến kế; dừng lỗ và mục tiêu theo kế hoạch của skill (phương án dừng lỗ từ 1 ATR khung chính, RR sau phí ≥ 1; mục tiêu là extension của chu kỳ, cản gần nhất hoặc điểm cuối C1); chốt 50% ở TP1 rồi dời dừng lỗ về điểm vào; giữ tối đa 30 ngày; nến chạm cả dừng lỗ lẫn mục tiêu tính là dừng lỗ; một lệnh mỗi mã; dính dừng lỗ 3 lần liên tiếp thì nghỉ tới khi `BIAS` đổi.
- Kèm các điều kiện của playbook: bỏ khi C2 hồi quá 76.4%, bỏ khi giá quá xa EMA, bỏ khi phân kỳ ngược hướng còn hiệu lực; setup B cần khung vào cùng phía hai EMA.
- Backtest này chạy với quy tắc trước 26/12/2026 (khung bối cảnh chưa rõ vẫn vào; setup B trên khung chính đòi khung vào cùng phía): quy tắc hiện tại chưa được backtest.
- Phí giả định: crypto 0.1% mỗi chiều, FX 2 pip khứ hồi. Không tính swap, phí funding, trượt giá.
- Đối chứng: vào ngẫu nhiên cùng chiều `BIAS` với cùng khoảng cách dừng lỗ và mục tiêu theo ATR (200 lượt).
- Dữ liệu: crypto 6 mã (BTC, ETH, BNB, LINK, SOL, XRP), 10/2025–12/2026, đọc xu hướng ở 1d + 4h và vào ở 1h; FX 9 cặp (AUDUSD, EURJPY, EURUSD, GBPJPY, GBPUSD, NZDUSD, USDCAD, USDCHF, USDJPY), 04/2025–12/2026, đọc xu hướng ở 4h + 1h và vào ngay trên 1h. Nến 15m của Yahoo chỉ có 60 ngày nên bộ khung FX đầy đủ (vào ở 15m) chỉ có 52 lệnh: quá ít để kết luận.

## Kết quả

| | Lệnh | Thắng | Trung bình mỗi lệnh | Khoảng tin cậy 95% | Ghi chú |
|---|---|---|---|---|---|
| Crypto (setup A và B) | 143 | 46% | **+0,52R** | −0,01 đến +1,11 | lãi đến từ lệnh bán (+93R trên 88 lệnh); lệnh mua −19R trên 55 lệnh; BTC giảm 62% cùng giai đoạn; bỏ 7 lệnh tốt nhất thì còn +13R |
| FX nến 1h (setup A và B) | 452 | 30% | **−0,22R** | −0,39 đến −0,03 | âm ở mọi biến thể thử, kể cả không tính phí (−0,13R) |

R là mức lỗ của một lệnh đã định; khoảng tin cậy lấy mẫu lại theo tuần.

- **Không hơn vào ngẫu nhiên một cách rõ ràng.** Gần nhất là setup A của crypto (chỉ 5% số lượt ngẫu nhiên đạt bằng hoặc hơn), nhưng đã so nhiều nhóm nên con số đó vẫn có thể do may.
- **Tỷ lệ dính dừng lỗ cao ở FX (khoảng 70%) là hệ quả của cấu hình dừng lỗ và mục tiêu**, không phải của thị trường đi ngang: RR kế hoạch trung vị tới TP1 khoảng 1,9, nên nếu giá đi ngẫu nhiên thì khoảng 67% lệnh chạm dừng lỗ trước (vào ngẫu nhiên cùng cấu hình cho 67%, tín hiệu thật 70%). Chia lệnh theo mức đi ngang lúc vào (đo ba cách, chốt trước khi xem kết quả) thì tỷ lệ dính dừng lỗ vẫn quanh 70% ở cả ba nhóm.
- **Mẫu "nén rồi phá"** (giá co hẹp sát một hộp trong xu hướng của hai EMA rồi phá; xuất hiện nhiều trong ví dụ của người dùng): thử bằng quy tắc cơ học theo hướng `BIAS`, vào ở nến kế sau nến phá đầu tiên. Forex 1h: 442 lệnh, −0,05R; Forex 15m: 154 lệnh (chỉ 2 tháng), −0,10R; crypto 1h: 264 lệnh, −0,10R. Trước phí quanh 0; vào ngẫu nhiên cùng cấu hình cho −0,04R, −0,07R và −0,01R; độ nén không làm điểm phá tốt hơn (xác suất chạm +1 ATR trước −1 ATR trong 24 nến không khác mức nền). Tỷ lệ thắng 62% chỉ do RR dưới 1.

## Mẫu TPS theo luật của người dùng (25/12/2026): đo trên luật v1.13.0, luật này không còn trong bản gộp 28/12

24 cặp tiền, nến 15m và 1h từ 27/10 đến 24/12/2026, spread 1.5 pip, vào ở giá đóng cửa nến phá Dow, dừng lỗ sau đáy (đỉnh) 3, chốt 2R; đối chứng là vào ngẫu nhiên ở các nến cũng thỏa điều kiện EMA với cùng dừng lỗ và chốt lời. Đủ 3/3 điều kiện phụ: 15m 316 ca, chạm 2R 33%, **−0.08R** mỗi ca (ngẫu nhiên −0.06R: không hơn); 1h 105 ca, 41%, **+0.17R** (ngẫu nhiên +0.02R). Con số 1h quá ít để kết luận (khoảng tin cậy 95% cỡ ±0.27R), được đo sau khi đã thử hai bộ luật, trong một giai đoạn hai tháng. Phía bán thuận lợi hơn phía mua trong giai đoạn đó, cả với vào ngẫu nhiên. Đỉnh neo thường quá gần để làm mục tiêu (trung vị khoảng 0.55R). Bảng đầy đủ: `chart-setup-tps/SKILL.md`.

## Chưa kiểm

- Đường xu hướng và test lại (mẫu TPS trong ví dụ của người dùng), vào ở test lại của hộp, khung M5/M15 dài hạn (cần nến xuất từ sàn hoặc nguồn khác), vàng và chỉ số.
- Giai đoạn thị trường khác: mẫu crypto chỉ có một giai đoạn giảm mạnh; FX chỉ khoảng 21 tháng.
- Setup C (gom hàng), kế hoạch có khối lượng thật, swap, funding và trượt giá.
- Các tình huống eval cho agent (xem `README.md`): phần lớn chưa chạy.

## Khi viết nhận định

- Không nói hay ngầm ý rằng bộ skill, một setup hay một mức Fibo có lợi thế. Nói đúng: đây là cách đọc biểu đồ có kỷ luật, hiệu quả giao dịch **chưa được chứng minh**; kết quả thử trên quá khứ ở mẫu hẹp là không thấy lợi thế.
- Đừng dùng 46% hay 30% ở trên như xác suất thắng của kèo đang xét: chúng là kết quả gộp của một mẫu cụ thể.
- Muốn tin một setup, kiểm chứng theo `validation-protocol.md` trên mã, khung và giai đoạn của chính người dùng.
