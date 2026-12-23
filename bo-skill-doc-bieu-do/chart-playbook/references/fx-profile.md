# Hồ sơ FX: dùng bộ skill cho ngoại hối

Vàng giao ngay **XAUUSD** (từ 1.11) không phải cặp tiền và có hồ sơ riêng `gold`: xem mục 10.

**Nhãn nguồn:** [DOC tr.N] tài liệu gốc · [BASE] kiến thức nền · [ADD] bổ sung của người soạn. **Mọi điều dưới đây về FX là [ADD].** Tài liệu gốc dạy trên crypto và khuyên rõ "chưa vững crypto thì đừng sang forex" vì ký quỹ làm cháy tài khoản rất nhanh [DOC tr.54, 68]. Bộ skill mang cùng cách đọc biểu đồ sang FX theo yêu cầu của người dùng, nên kết luận cho FX là kịch bản chưa kiểm chứng, và kỷ luật vốn (mức lỗ cố định, dừng lỗ đặt sẵn, nghỉ sau 3 lần dính dừng lỗ) còn quan trọng hơn khi có đòn bẩy.

## 1. Chạy nhanh

**Bộ khung FX: 4h (bối cảnh) + 1h (chính) để đọc xu hướng chính; vào lệnh ở 15m hoặc ngay trên 1h.** Khác bộ khung của crypto (1d + 4h, vào lệnh ở 1h hoặc 4h): đừng dùng 1d, 4h, 1h cho cặp tiền khi người dùng không yêu cầu.

```
python scripts/fetch_fx.py EURUSD --out-dir du_lieu          # ghi m15.csv, h1.csv, h4.csv (h4 giữ toàn bộ, cho đầu chu kỳ)
python scripts/chart_calc.py analyze --dir du_lieu --symbol EURUSD --market margin --tz 7 --json > a.json
python scripts/render_chart.py auto --analysis a.json --dir du_lieu --headline "KẾT LUẬN: ..."
```

`--dir` tự chọn tệp theo bộ khung của hồ sơ (FX: `h1.csv` chính, `m15.csv` vào lệnh, `h4.csv` bối cảnh), nên không thể nhầm vai trò giữa crypto và FX; thêm `--entry-on-primary` để vào lệnh ngay trên 1h (dùng 1h làm khung vào lệnh). Truyền từng tệp cũng được: `analyze --primary du_lieu/h1.csv --entry-frame du_lieu/m15.csv --context du_lieu/h4.csv ...`. Nến 15m của Yahoo chỉ có 60 ngày gần nhất (mục 5).

- FX bán khống được như mua (bán cặp tiền), nên dùng `--market margin`; chỉ dùng `spot` khi người dùng nói rõ chỉ được mua.
- `analyze` tự nhận **hồ sơ `fx`** khi tên mã là cặp tiền (USDJPY, EUR/USD, OANDA:GBPUSD). Ép bằng `--asset-class fx` hoặc `--asset-class crypto`. Hồ sơ đã dùng được in ở dòng thứ hai của báo cáo, nằm trong JSON (`asset_class`, `params`) và ghi ở chân mỗi hình. Dữ liệu không có khối lượng mà vẫn chạy hồ sơ crypto thì `analyze` có cờ gợi ý chạy lại với `--asset-class fx`.
- Dữ liệu từ broker hoặc TradingView thay vì Yahoo: xuất CSV (cột `time, open, high, low, close`, nên có `closed`) và truyền `--exchange "tên nguồn"` cho `render_chart.py` để hình không ghi sai nguồn.

## 2. Giống và khác crypto

**Giống:** toàn bộ phương pháp (Dow hai thang, EMA 34/89 trên khung chính, Fibonacci, MACD, setup A/B/C, RR, chốt 50% rồi dời dừng lỗ, đọc xu hướng chính từ hai khung) và mọi ngưỡng đo theo ATR: hai thang ZigZag 3×ATR và 5×ATR, cờ quá xa EMA 6 ATR (EMA 89) và 4 ATR (EMA 34), dung sai test lại 0.5 ATR, đệm dừng lỗ 0.25 ATR. Phần 4 cho thấy các ngưỡng này dùng được trên ba khung của bộ khung FX.

**Khác, và chỉ khác bốn chỗ:**

| Chỗ khác | Hồ sơ crypto (mặc định) | Hồ sơ FX |
|---|---|---|
| Bộ khung nến | bối cảnh **1d** + chính **4h**; vào lệnh ở **1h** hoặc ngay trên 4h | bối cảnh **4h** + chính **1h**; vào lệnh ở **15m** hoặc ngay trên 1h (dịch xuống một bậc) |
| "EMA 89 phẳng" (bộ lọc xu hướng của từng khung) | đổi dưới **1%** giá trong 20 nến | đổi dưới **0.65 ATR(14)** của chính khung đó trong 20 nến |
| Trần khối lượng | 10% vốn mỗi lệnh (quy tắc spot) | không đặt trần; kiểm ký quỹ riêng (mục 6) |
| Dữ liệu | Binance, có khối lượng | Yahoo Finance (1h, 15m; 4h dựng lại), không có khối lượng, giá lệch vài pip giữa các nguồn; nến 15m chỉ 60 ngày (mục 5) |

**Vì sao FX dịch xuống một bậc:** đó là cách đọc biểu đồ của người dùng bộ skill (crypto 1d + 4h, FX 4h + 1h), không phải kết luận từ số đo. Số đo (mục 3 và 4) chỉ cho thấy các tham số theo ATR dùng chung được trên ba khung 4h, 1h, 15m. Hệ quả cần nhớ: khung chính nhỏ hơn thì cấu trúc, dừng lỗ và mục tiêu đều nhỏ hơn; cùng mức lỗ cố định thì giá trị danh nghĩa lớn hơn (mục 6; ví dụ USDJPY ở `worked-examples.md` mục 13 và 13b).

## 3. Vì sao đổi cách đo "EMA 89 phẳng" (số đo ngày 17/12/2026)

Bộ lọc xu hướng chỉ cho phép mua (bán) khi giá nằm trên (dưới) cả hai EMA **và** EMA 89 đã dốc đủ rõ; dốc chưa đủ thì kết luận "đứng ngoài". Mốc cũ là 1% giá trong 20 nến, chọn theo crypto. Tài sản biến động nhỏ gần như không bao giờ đi quá 1% trong 20 nến, nên bộ lọc luôn bảo đứng ngoài dù xu hướng nhìn rất rõ (đã gặp ở USDJPY ngày 17/12/2026: EMA 89 H4 đổi +0.34% giá, tức +1.94 ATR, vượt p90 (1.87 ATR) của chính nó trong hai năm, vậy mà ra `STAND_ASIDE`).

**Dữ liệu đo:** 6 mã crypto (BTCUSDT, ETHUSDT, SOLUSDT, BNBUSDT, XRPUSDT, LINKUSDT; Binance) và 9 cặp tiền (USDJPY, EURUSD, GBPUSD, AUDUSD, USDCAD, USDCHF, NZDUSD, EURJPY, GBPJPY; Yahoo Finance, 4h và 1d dựng lại). Cùng giai đoạn 15/01/2025 đến 17/12/2026 (khoảng 23 tháng), chỉ nến đã đóng. Công cụ: `scripts/calibrate_flat.py`.

**Khung H4 (khung chính của crypto; khung bối cảnh của FX), từng mã:**

| Mã | Nến | ATR trung vị (% giá) | Tỷ lệ UNCLEAR, mốc 1% | Tỷ lệ UNCLEAR, mốc 0.65 ATR | Độ dốc EMA 89 trung vị (ATR/20 nến) | p90 |
|---|---|---|---|---|---|---|
| BTCUSDT | 4098 | 1.17% | 59% | 49% | 0.91 | 2.09 |
| ETHUSDT | 4098 | 1.88% | 48% | 49% | 1.00 | 2.16 |
| SOLUSDT | 4098 | 2.14% | 44% | 47% | 0.97 | 2.00 |
| BNBUSDT | 4098 | 1.32% | 56% | 50% | 0.90 | 1.92 |
| XRPUSDT | 4098 | 1.92% | 52% | 55% | 0.79 | 1.73 |
| LINKUSDT | 4098 | 2.29% | 47% | 52% | 0.86 | 1.82 |
| USDJPY | 2913 | 0.29% | **98%** | 58% | 0.76 | 1.87 |
| EURUSD | 2985 | 0.21% | **98%** | 52% | 0.91 | 2.37 |
| GBPUSD | 2986 | 0.22% | **100%** | 48% | 0.99 | 2.25 |
| AUDUSD | 2991 | 0.28% | **98%** | 51% | 0.95 | 2.24 |
| USDCAD | 2987 | 0.19% | **100%** | 48% | 0.96 | 2.14 |
| USDCHF | 2926 | 0.27% | **97%** | 56% | 0.82 | 1.87 |
| NZDUSD | 2991 | 0.29% | **98%** | 47% | 1.02 | 2.26 |
| EURJPY | 2987 | 0.24% | **100%** | 56% | 0.80 | 1.92 |
| GBPJPY | 2986 | 0.26% | **99%** | 58% | 0.75 | 1.70 |

"UNCLEAR" là tỷ lệ nến mà bộ lọc bảo đứng ngoài (giá giữa hai EMA hoặc EMA 89 phẳng).

**Ba kết luận từ số đo:**
1. **Mốc phần trăm không chuyển được sang FX:** gộp 9 cặp, bộ lọc H4 cho UP 1%, DOWN 1%, UNCLEAR 99% (crypto: UP 19%, DOWN 31%, UNCLEAR 51%).
2. **Đo bằng ATR thì crypto và FX giống nhau:** độ dốc trung vị của EMA 89 là 0.79 đến 1.00 ATR/20 nến ở crypto và 0.75 đến 1.02 ở FX; p90 là 1.7 đến 2.2 và 1.7 đến 2.4. Một mốc theo ATR dùng được cho cả hai loại tài sản, mốc theo phần trăm thì không.
3. **Chọn K = 0.65 ATR/20 nến** theo nguyên tắc: bộ lọc H4 của FX phải nghiêm ngặt như của crypto (cùng tỷ lệ đứng ngoài). Mốc 1% của crypto tương đương K = 0.67 ATR ở H4; K làm tỷ lệ đứng ngoài của 9 cặp tiền bằng 51% của crypto là 0.61. Lấy 0.65 (tròn đến 0.05, nằm giữa hai số): H4 gộp cho UNCLEAR 52% với FX (từng cặp 47% đến 58%) và 50% với crypto. Mốc suy ra từ phân bố của cả 15 mã theo nguyên tắc đó, **không** chỉnh theo kết luận mua hay bán của cặp nào (USDJPY, cặp làm lộ ra vấn đề, có độ dốc 1.94 ATR, gần gấp ba mốc, nên kết luận của nó không sát biên).

**Mọi khung (gộp các mã; UP / DOWN / UNCLEAR, %):**

| Khung | Crypto, mốc 1% | Crypto, 0.65 ATR | FX, mốc 1% | FX, 0.65 ATR |
|---|---|---|---|---|
| M15 (FX: khung vào lệnh; 59 ngày gần nhất, 35.588 nến) | chưa đo | chưa đo | 0 / 0 / 100 | 22 / 27 / 51 |
| H1 (FX: khung chính; 105.709 nến) | 11 / 15 / 73 | 20 / 25 / 54 | 0 / 0 / 100 | 27 / 22 / 51 |
| H4 (FX: khung bối cảnh; crypto: khung chính) | 19 / 31 / 51 | 19 / 30 / 50 | 1 / 1 / 99 | 27 / 20 / 52 |
| D1 (crypto: khung bối cảnh) | 24 / 43 / 34 | 20 / 36 / 44 | 10 / 5 / 85 | 32 / 18 / 50 |

**Kiểm lại ngày 18/12/2026 trên ba khung của bộ khung FX:** mốc 0.65 ATR cho tỷ lệ "đứng ngoài" 51% ở M15, 51% ở H1 và 52% ở H4, nên **một mốc dùng chung được cho cả ba khung**; mốc 1% cho 100%, 100% và 99%. Từng cặp (0.65 ATR; M15 chỉ 59 ngày nên một chế độ thị trường, dao động rộng hơn):

| Cặp | M15 nến | ATR M15 (% giá) | M15 UNCLEAR, mốc 1% | M15 UNCLEAR, 0.65 ATR | H1 nến | ATR H1 (% giá) | H1 UNCLEAR, mốc 1% | H1 UNCLEAR, 0.65 ATR |
|---|---|---|---|---|---|---|---|---|
| USDJPY | 3944 | 0.053% | 100% | 51% | 11663 | 0.139% | 100% | 51% |
| EURUSD | 3949 | 0.041% | 100% | 43% | 11747 | 0.098% | 100% | 49% |
| GBPUSD | 3958 | 0.040% | 100% | 42% | 11749 | 0.103% | 100% | 50% |
| AUDUSD | 3969 | 0.053% | 100% | 45% | 11783 | 0.133% | 100% | 48% |
| USDCAD | 3952 | 0.067% | 100% | 68% | 11788 | 0.111% | 100% | 53% |
| USDCHF | 3951 | 0.070% | 100% | 47% | 11689 | 0.135% | 100% | 54% |
| NZDUSD | 3960 | 0.057% | 100% | 44% | 11785 | 0.135% | 100% | 47% |
| EURJPY | 3956 | 0.057% | 100% | 56% | 11751 | 0.121% | 100% | 54% |
| GBPJPY | 3949 | 0.061% | 100% | 53% | 11754 | 0.132% | 100% | 57% |

Mốc 1% làm cả M15 lẫn H1 của mọi cặp thành "phẳng" (ATR của H1 chỉ 0.10-0.14% giá), nên với bộ khung FX dùng hồ sơ crypto thì bộ lọc không bao giờ cho vào lệnh. Độ dốc trung vị của EMA 89 trong 20 nến tính theo ATR: H1 0.72 đến 1.06, M15 0.51 đến 1.23 (p90: H1 1.8 đến 2.6, M15 1.4 đến 3.0): cùng cỡ H4 (0.75 đến 1.02), nên một mốc theo ATR hợp cho cả ba khung.

Mốc 1% của hồ sơ crypto tương đương 0.24 ATR ở D1, 0.67 ATR ở H4 và 1.18 ATR ở H1: nó nới ở khung lớn và siết ở khung nhỏ, một đặc điểm ngẫu nhiên của mốc phần trăm. Hồ sơ crypto vẫn giữ 1% để kết quả crypto đã dùng không đổi. **Hợp nhất hai hồ sơ trên mốc 0.65 ATR là một lựa chọn chưa làm**: H4 gần như không đổi, nhưng nhãn D1 và H1 của crypto sẽ đổi (D1 thêm 10 điểm phần trăm "đứng ngoài", H1 bớt 19). Cần người dùng quyết định.

**Tái hiệu chỉnh khi đổi mã hoặc giai đoạn:**

```
python scripts/calibrate_flat.py h4_a.csv h4_b.csv h4_c.csv --atr 0.65 --target-unclear 51
```

In từng tệp và dòng GỘP, kèm K làm tỷ lệ đứng ngoài bằng mục tiêu. Đổi mốc cho một lần chạy bằng `analyze --flat-atr K` (hoặc `--flat-pct X` để quay về cách đo phần trăm); hình tự ghi dòng "Tham số ghi đè" màu cảnh báo ở chân hình.

## 4. Các ngưỡng khác có dùng được cho FX không

Đo cùng dữ liệu, cùng giai đoạn:

- **Cờ quá xa EMA (6 ATR với EMA 89, 4 ATR với EMA 34):** FX cho cờ bật ở 1.4% đến 6.1% số nến H4 với EMA 89 (trung bình 3.6%) và 0.9% đến 4.3% với EMA 34 (2.5%); D1: 0.7%-6.8% và 0%-4.3%; H1: 0.7%-10.0% và 0.3%-6.0%. Crypto cùng giai đoạn: H4 0.9%-4.2% và 1.3%-2.9%; D1 0.8%-4.2% và 1.0%-4.6%; H1 1.6%-3.5% và 1.9%-3.0%. Cờ vẫn chỉ bật ở một thiểu số nhỏ nến → giữ nguyên hai ngưỡng.
- **Cờ quá xa EMA trên ba khung của bộ khung FX (đo lại ngày 18/12/2026, 9 cặp gộp):** cờ (EMA 89 hoặc EMA 34) bật ở 4.7% số nến H4, 6.1% số nến H1 và 8.9% số nến M15; riêng EMA 89 là 3.7%, 5.1% và 7.2% (từng cặp M15 0.1% đến 16.3%, vì M15 chỉ có 59 ngày nên một vài cặp trong giai đoạn chạy một chiều). Crypto cùng giai đoạn: 3.4% (H4), 3.6% (H1), 3.8% (D1). Cờ vẫn chỉ bật ở thiểu số nến → giữ nguyên hai ngưỡng.
- **Hai thang ZigZag (3×ATR, 5×ATR):** số điểm xoay mỗi 100 nến trên H4 (cửa sổ 600 nến, trung vị): FX 1.9 (thang chính, mục tiêu 1.5-3.5) và 4.9 (thang chi tiết, mục tiêu 4-8), nằm trong mục tiêu ở 86% và 89% cửa sổ; crypto 2.0 và 5.2, 92% và 89%. **H1 (khung chính của FX, đo lại 18/12/2026, cửa sổ 600 nến, 171 cửa sổ FX):** FX 1.9 và 5.1 điểm xoay/100 nến, trong mục tiêu ở 80% và 84% cửa sổ (cửa sổ 1000 nến: 1.9 và 5.2, 81% và 87%); crypto H1 2.0 và 5.1, 93% và 91%. FX H1 hơi ít lần nằm trong mục tiêu hơn crypto nhưng cùng trung vị, nên giữ nguyên hệ số; nếu thấy cờ "ngoài khoảng" xuất hiện thường xuyên thì chỉnh hệ số ATR bằng tay và ghi lại. M15 (khung vào lệnh) không đọc cấu trúc nên không cần đo. D1 (cửa sổ 250 nến, mẫu nhỏ): FX 2.1 và 4.7 (100% và 56% trong mục tiêu), crypto 1.9 và 4.9 (67% và 75%) → giữ nguyên.
- Dung sai test lại, đệm dừng lỗ, mọi ngưỡng đo bằng ATR khác: đều tính theo biến động của chính khung đó nên không phụ thuộc loại tài sản; chưa có số đo riêng.

## 4b. Fibo extension trên FX: cùng quy tắc với crypto

Quy tắc neo giống hệt crypto (`chart-fib-extension`): vẽ một lần từ đầu chu kỳ trên khung bối cảnh (FX: **4h**), và kế hoạch chỉ lấy mức khi đỉnh hoặc đáy gần trên 1h cũng đã phá. Hai điểm khác khi chạy:

- **Phải giữ toàn bộ nến 4h** (khoảng 3.000, `fetch_fx.py` làm sẵn). Đo ngày 18/12/2026 trên 9 cặp, 276 mốc hằng tuần có hướng: chỉ 600 nến thì 14 mốc (USDJPY, EURJPY) ra điểm neo khác toàn bộ dữ liệu. Sóng 4h của cặp tiền có thể kéo dài nhiều tháng. Dữ liệu từ broker hay TradingView cũng nên xuất dài như vậy; thiếu thì `analyze` ghi cảnh báo đầu chu kỳ có thể sớm hơn.
- **Cỡ sóng và độ ổn định tương đương crypto:** C1 đầu chu kỳ trung vị 32 nến 4h, 7.4 ATR (crypto 1d: 28 nến, 6.0 ATR); giữa hai mốc liền nhau cùng hướng, điểm neo không đổi lần nào ở cả hai thị trường. Ở các mốc đã xác nhận, giá đã vượt 161.8% tại 55% và vượt 261.8% tại 28% (crypto 68% và 30%): vì vậy gặp trường hợp đã qua hết mức là bình thường, chốt theo cản. Đây là số đo độ ổn định, không phải backtest; cách tìm đầu chu kỳ vẫn là [ADD].

## 5. Dữ liệu FX

`scripts/fetch_fx.py` (chỉ đọc, không khóa API, không thông tin người dùng) lấy nến **1h** (khoảng 730 ngày) và nến **15m** (chỉ **60 ngày** gần nhất) từ điểm cuối biểu đồ công khai của Yahoo Finance (mã dạng `USDJPY=X`) rồi dựng 4h (và 1d nếu chọn `--frames`). Mặc định ghi bộ khung FX: `m15.csv`, `h1.csv`, `h4.csv`.

- **Nến 15m chỉ có 60 ngày:** Yahoo trả lỗi (HTTP 422) nếu hỏi xa hơn. Hệ quả: `--until` quá 56 ngày về trước thì không tái tạo được khung 15m (script báo lỗi, không im lặng bỏ qua); dữ liệu 15m cũ hơn thì nhờ người dùng xuất CSV. Mỗi cặp có khoảng 4.050 nến 15m (2 đến 30 nến phẳng, 1 đến 8 khe hở 15 phút đến 3 giờ trong phiên).
- Nến 1h và 15m lấy thẳng từ Yahoo (không dựng lại); nến 4h và 1d gộp từ nến 1h.
- Còn lại như dưới đây:

- **Ngày FX mở lúc 17:00 giờ New York** (có đổi giờ mùa hè của Mỹ: 22:00 UTC mùa đông, 21:00 UTC mùa hè). Nến 4h bắt đầu ở 17:00, 21:00, 01:00, 05:00, 09:00, 13:00 giờ New York; nến 1d dài 24 giờ từ 17:00. Gốc 17:00 là quy ước phổ biến của các nền tảng FX.
- **Mới đối chiếu nến 1d**, chưa đối chiếu nến 4h, 1h và 15m với biểu đồ của sàn nào (nến 15m cuối cùng đối chiếu nội bộ: giá đóng cửa nến 15m mở 02:45 UTC ngày 17/12/2026 là 162.108, bằng giá đóng cửa nến 1h mở 02:00 UTC cùng ngày). Ngày 17/12/2026, chú giải biểu đồ OANDA khung 1D của người dùng cho EMA 34/89 là 160.158/159.276, tự tính 160.155/159.246; giá cuối 162.115 trùng. Lệch ở số lẻ thứ hai là bình thường vì mỗi nguồn có giá hơi khác nhau (thường vài pip) và EMA phụ thuộc cách khởi tạo. Cần khớp từng nến 4h với một sàn cụ thể thì kiểm tra giờ mở nến 4h của sàn đó, hoặc dùng CSV xuất từ chính sàn.
- **Không có khối lượng** (cột `volume` = 0): bộ skill không dùng khối lượng nên kết luận không đổi; hình ghi chú ở ô khối lượng. Cờ trong `analyze` nêu rõ khi mọi nến có volume 0.
- **Giới hạn của nguồn:** chỉ có khoảng 730 ngày nến 1h và 60 ngày nến 15m; vàng, bạc và chỉ số không có (Yahoo trả 404 với `XAUUSD=X`): vàng XAUUSD lấy bằng `fetch_gold.py` (mục 10), bạc và chỉ số nhờ người dùng xuất CSV; điểm cuối này không chính thức, có thể đổi hoặc chặn mà không báo trước → khi đó cũng nhờ xuất CSV. Đã thử với 9 cặp ở mục 3.
- Tuần mở lúc 17:00 New York Chủ nhật; cuối tuần không có nến. Khe hở trong phiên (thiếu 1 đến 2 nến 1h liên tiếp) rất hiếm, 1 đến 6 chỗ trong khoảng 700 ngày mỗi cặp; `fetch_fx.py` báo số khe hở và số nến phẳng (O=H=L=C, do thanh khoản mỏng hoặc dữ liệu điền).

## 6. Khối lượng lệnh FX

Công thức: `giá trị danh nghĩa = mức lỗ / (khoảng cách dừng lỗ (%) + spread (%))`, với khoảng cách = `|vào − dừng lỗ| / vào` và spread (%) = `số pip × 1 pip / vào` (1 pip = 0.01 với cặp có JPY hoặc HUF, còn lại 0.0001). Hồ sơ FX **bỏ trần 10% vốn**, vì trần đó là quy tắc spot: với FX ký quỹ, cùng một mức lỗ cố định cần giá trị danh nghĩa lớn hơn nhiều so với vốn.

Ví dụ USDJPY (kế hoạch minh họa, bộ khung FX): vốn 10.000, mức lỗ 50 (0.5%), vào 162.00, dừng lỗ 161.60 (40 pip = 0.247%), spread 2 pip (giả định): giá trị danh nghĩa = 50 / (0.247% + 0.012%) = **19.286** (1.9 lần vốn). Trần 10% sẽ chặn còn 1.000 và chỉ mất 2.59 thay vì 50 khi dính dừng lỗ, tức hỏng mục đích của mức lỗ cố định. Cùng thị trường đọc bằng bộ khung crypto (4h chính, dừng lỗ 140 pip) chỉ cần 5.662 (xem `worked-examples.md` mục 13b): **khung chính càng nhỏ, dừng lỗ càng ngắn, giá trị danh nghĩa càng lớn** cho cùng một mức lỗ, nên đòn bẩy, ký quỹ và spread (chiếm tỷ lệ lớn của dừng lỗ ngắn) càng cần kiểm.

**Đổi ra lot** (1 lot chuẩn = 100.000 đơn vị tiền cơ sở; tài khoản tính bằng USD):

| Loại cặp | Đơn vị tiền cơ sở | Ví dụ |
|---|---|---|
| USD là tiền cơ sở (USDJPY, USDCAD, USDCHF) | bằng giá trị danh nghĩa | USDJPY: 19.286 USD = 0.19 lot (bộ khung FX); 5.662 USD = 0.057 lot (dừng lỗ 140 pip của bộ khung crypto) |
| USD là tiền định giá (EURUSD, GBPUSD, AUDUSD, NZDUSD) | giá trị danh nghĩa / giá vào | EURUSD vào 1.0680, dừng lỗ 1.0600 (80 pip), spread 2 pip: 50 / (0.749% + 0.019%) = 6.512 USD = 6.098 EUR = 0.061 lot |
| Cặp chéo (EURJPY, GBPJPY) | mức lỗ / (\|vào − dừng lỗ\| × giá trị một đơn vị tiền định giá tính bằng USD) | cần tỷ giá USD của tiền định giá (JPY) |

Tổng quát: `đơn vị tiền cơ sở = mức lỗ (tiền tài khoản) / ((|vào − dừng lỗ| + spread theo giá) × giá trị một đơn vị tiền định giá theo tiền tài khoản)`. Sàn của bạn có thể làm tròn lot khác nhau.

**Kiểm tra riêng, ngoài công thức:**
- **Ký quỹ:** ký quỹ cần = giá trị danh nghĩa (theo tiền tài khoản) / đòn bẩy của sàn. Ví dụ 19.286 USD với đòn bẩy 30 cần khoảng 643 USD ký quỹ (5.662 USD thì khoảng 189 USD). Ký quỹ cộng các lệnh đang mở phải nhỏ hơn nhiều vốn khả dụng, vì giá có thể đi ngược một đoạn dài trước khi chạm dừng lỗ.
- **Trượt giá và khe giá:** dừng lỗ có thể bị khớp xấu hơn quanh tin lớn và khi mở tuần mới; mức lỗ thực có thể lớn hơn mức đã định.
- **Spread và hoa hồng:** có trong công thức qua số pip. `analyze` mặc định 2 pip khứ hồi, là **giả định** thận trọng cho tiền chính (cặp chéo có thể cao hơn): hỏi số thật của sàn rồi truyền `--spread-pips`. Dừng lỗ càng ngắn (vài pip) thì spread chiếm tỷ lệ càng lớn trong mức lỗ.
- **Swap (phí qua đêm):** không có trong công thức.
- **Nhiều cặp cùng chiều USD** (hoặc cùng chiều JPY) là một vị thế gộp, không phải các lệnh độc lập; mức lỗ mỗi lệnh không còn bảo vệ được tổng rủi ro.
- Đừng tăng đòn bẩy để vào lệnh to hơn: đòn bẩy chỉ làm ký quỹ nhỏ lại, không đổi mức lỗ cố định [DOC tr.72-73, 76: không tăng đòn bẩy].

## 7. Ngoài phạm vi (nói rõ bằng nhãn [NGOÀI PHẠM VI] khi người dùng hỏi)

Chính sách lãi suất và phát biểu của ngân hàng trung ương; dữ liệu kinh tế và lịch tin; can thiệp tỷ giá của chính phủ hoặc ngân hàng trung ương (đã từng xảy ra ở cặp JPY, và bộ skill không nhìn thấy nguyên nhân kiểu này); phiên giao dịch (Á, Âu, Mỹ) và thanh khoản theo giờ; swap và trượt giá (spread thì đã tính theo giả định, xem mục 6); đòn bẩy và quy định ký quỹ của từng sàn; tương quan giữa các cặp. Có thể nêu một nhận xét chung nhưng gắn nhãn đó và không dùng nó để đổi `BIAS`.

## 8. Hạn chế và việc chưa làm

- **Hiệu chỉnh trong mẫu:** 23 tháng, một chế độ thị trường, 9 cặp tiền chính (15 cặp chéo của danh sách quét 24 cặp được đo thêm ngày 21/12/2026: mục 9). Số đo cho thấy bộ lọc **không còn luôn bảo đứng ngoài**; chúng không chứng minh bộ skill có lợi thế giao dịch trên FX. Chưa backtest, chưa kiểm tiến tới; spread chỉ được trừ theo giả định và swap không tính.
- **Cặp ngoài 8 tiền chính** (SEK, NOK, TRY, ZAR, MXN, ...): `analyze` vẫn tự nhận là FX nhưng ghi rõ ngưỡng chưa được kiểm trên cặp đó. **Vàng XAUUSD:** hồ sơ riêng ở mục 10. **Bạc, chỉ số, cổ phiếu (và hợp đồng vàng kiểu XAUUSDT):** chưa hiệu chỉnh, chưa có nguồn dữ liệu trong gói; nếu người dùng đưa CSV thì chạy `calibrate_flat.py` trước rồi mới tin kết luận.
- **Nguồn Yahoo không chính thức** và giá FX lệch vài pip giữa các nguồn: đối chiếu giá cuối và EMA với biểu đồ của người dùng.
- **Chưa làm:** hợp nhất hai hồ sơ trên mốc theo ATR (mục 3); chạy tình huống eval FX bằng một agent độc lập và đối chứng sạch; kiểm chứng tiến tới theo `validation-protocol.md`.
- **Mẫu thực tế:** ví dụ đầy đủ có số liệu ở `worked-examples.md` mục 13 (USDJPY, bộ khung FX, nến đã đóng đến 17/12/2026 10:00 UTC+7) và mục 13b (cùng dữ liệu đọc bằng bộ khung crypto), dữ liệu lưu ở `evals/usdjpy-fx-profile-real-data/files/` (H4, H1, M15 và D1), ba hình PNG `USDJPY_20261217-1000_{4h,1h,15m}.png` ở `vi-du-hinh/` (gốc bộ skill).
- **Bộ khung FX là cách đọc của người dùng, chưa được kiểm chứng là tốt hơn bộ khung khác.** Số đo chỉ cho thấy các tham số theo ATR dùng chung được trên 4h, 1h, 15m; khung 15m chỉ có 59 ngày dữ liệu nên số đo ở đó dao động mạnh giữa các cặp (UNCLEAR 42% đến 68%).
- **Khung bối cảnh ngược khung chính thì đứng ngoài** (xung đột tầng 1) là quy tắc [ADD] áp dụng cho cả crypto lẫn FX từ 1.4; chưa đo xem nó chặn bao nhiêu phần trăm nến hay có lợi hay không. Muốn quay về cách của 1.3 (chỉ cảnh báo): `--context-warn-only`.

## 9. Danh sách 24 cặp và số đo trên 15 cặp chéo (21/12/2026)

Từ 1.8, skill `chart-fx-scan` rà soát 24 cặp của người dùng (danh sách ở `chart-fx-scan/SKILL.md`). Chỉ 9 cặp (EUR/USD, GBP/USD, USD/JPY, AUD/USD, USD/CAD, USD/CHF, NZD/USD, EUR/JPY, GBP/JPY) nằm trong mẫu hiệu chỉnh ở các mục trên; 15 cặp chéo còn lại (EUR/GBP, EUR/AUD, EUR/CAD, EUR/CHF, EUR/NZD, GBP/AUD, GBP/CAD, GBP/CHF, GBP/NZD, AUD/JPY, AUD/CAD, AUD/CHF, AUD/NZD, NZD/JPY, NZD/CAD) thì chưa. Ngày 21/12/2026 đã tải nến cả 24 cặp bằng `fetch_fx.py` (khoảng 3.100 nến 4h và 600 nến 1h mỗi cặp) và đo bằng `calibrate_flat.py --atr 0.65` và `calibrate_extended.py`, cùng cách đo như mục 3 và 4:

| Số đo trên khung 4h | 9 cặp đã hiệu chỉnh | 15 cặp chéo |
|---|---|---|
| Số nến 4h dùng | 26.751 | 44.842 |
| UNCLEAR (EMA 89 phẳng dưới 0.65 ATR/20 nến) | 52% (UP 28%, DOWN 20%) | 60% (UP 22%, DOWN 18%) |
| Cờ quá xa EMA 34 (4 ATR): thấp nhất đến cao nhất, trung bình | 0.9% đến 4.3%, 2.5% | 0.2% đến 2.1%, 0.9% |
| Cờ quá xa EMA 89 (6 ATR) | 1.4% đến 6.1%, 3.6% | 0.0% đến 2.4%, 1.0% |

Khung 1h (chỉ 600 nến cuối, khoảng 25 ngày mỗi cặp): UNCLEAR 50% ở 9 cặp (4.419 nến) và 58% ở 15 cặp chéo (7.365 nến).

Đọc: mốc EMA phẳng theo ATR dùng được trên cặp chéo (40% số nến 4h vẫn có hướng, bộ lọc không luôn bảo đứng ngoài), nhưng cặp chéo đi ngang nhiều hơn nên bảng quét sẽ bảo đứng ngoài nhiều hơn so với 9 cặp chính; cờ quá xa EMA hiếm hơn vì cặp chéo ít chạy xa EMA tính theo ATR. Không đổi tham số nào. Chưa đo hai thang ZigZag và độ ổn định điểm neo chu kỳ trên cặp chéo, và như mọi nơi khác chưa backtest riêng cho chúng. Spread của cặp chéo (nhất là GBP/NZD, EUR/NZD) thường rộng hơn 2 pip giả định: dùng `--spread-map` của `scan_fx.py` khi có số thật của sàn.

## 10. Vàng XAUUSD: hồ sơ `gold` (từ 1.11)

Tài liệu gốc chỉ có vài ví dụ vàng nhìn lại, không dạy cách giao dịch vàng: **mọi điều ở mục này là [ADD]**. `analyze` tự nhận `XAUUSD` (kể cả `OANDA:XAUUSD`, `XAU/USD`, `XAUUSDm`) và dùng hồ sơ `gold`; `XAUUSDT` và `PAXGUSDT` là hợp đồng crypto, không tính là vàng giao ngay.

**Một lệnh** (tải giá, phân tích, xếp nhóm, tính lot, vẽ hình), chạy từ thư mục làm việc của người dùng:

```
python scripts/analyze_gold.py --out-dir du_lieu_xau --equity 10000 --risk 50 --render
```

Thêm `--frame-set fx` để đọc bằng bộ khung 4h + 1h, vào 15m; `--entry-on-primary` để vào ngay trên khung chính; `--until` để đọc một thời điểm cũ; `--no-fetch` để dùng CSV xuất từ sàn đặt tên `h4.csv`, `h1.csv`, `d1.csv` trong `--out-dir`. Chỉ cần dữ liệu: `scripts/fetch_gold.py --out-dir du_lieu_xau`. Đầu ra trong `--out-dir`: CSV, `a.json`, `bao-cao.txt`, `ke-hoach.json`; hình vào `nhận định/XAUUSD/`.

**Hai nguồn giá (từ 1.12.0).** Người dùng đã đặt API key thì lấy nến của sàn **Capital.com** (`capital-com.md`: giá bid, nến gốc của sàn, phí bằng spread đo được). Chưa có thì lấy **giá chỉ số `XAUUSDT` của Binance Futures** (`indexPriceKlines`, công khai, không khóa API). Chỉ số này **không phải giá của sàn hay broker** và không giao dịch được: ngày 23/12/2026 thấp hơn hợp đồng tương lai GC=F khoảng 10 USD và cao hơn PAXGUSDT khoảng 20 USD; chưa đối chiếu được với tick giao ngay. Báo cáo và hình ghi rõ nguồn. Đối chiếu giá cuối với biểu đồ của người dùng rồi dịch các mức theo phần lệch; muốn khớp sàn thì dùng CSV của sàn (`--no-fetch`). Chỉ số có từ 10/12/2025 (khoảng một năm) nên đầu chu kỳ Fibo trên 1d có thể còn sớm hơn dữ liệu (`analyze` ghi cảnh báo).

**Giờ nghỉ (nguồn chỉ số):** chỉ số vẫn ra nến gần phẳng khi vàng giao ngay nghỉ, nên `fetch_gold.py` bỏ cuối tuần (thứ Sáu 17:00 đến Chủ nhật 18:00 giờ New York), 17:00-18:00 mỗi ngày, và cả phiên 1/1, 25/12, Thứ Sáu Tuần Thánh; phiên đóng sớm (24/12, 31/12, Lễ Tạ ơn) chưa xử lý. 4h và 1d gộp theo ngày FX mở 17:00 giờ New York như mục 5.

**Tham số:** như hồ sơ `fx` (EMA 89 phẳng khi đổi dưới **0.65 ATR/20 nến**, không trần 10% vốn, mọi ngưỡng ATR giữ nguyên) nhưng **bộ khung 1d + 4h, vào ở 1h hoặc 4h** (người dùng yêu cầu vàng đọc 1d, 4h, 1h). Số đo trên giá chỉ số 10/12/2025 đến 23/12/2026, chỉ nến đã đóng (`calibrate_flat.py`, `calibrate_extended.py`):

| Khung | Số nến đo | ATR trung vị (% giá) | UNCLEAR, mốc 1% | UNCLEAR, 0.65 ATR (UP / DOWN) | Cờ quá xa EMA 89 / EMA 34 | Điểm xoay /100 nến (5×, 3×ATR) |
|---|---|---|---|---|---|---|
| 1d (bối cảnh) | 159 | 2.32% | 28% | 40% (0 / 60) | 0.6% / 1.1% | 3.0 / 4.9 |
| 4h (chính) | 1493 | 0.86% | 68% | **52%** (17 / 31) | 5.9% / 4.8% | 1.7 / 5.4 |
| 1h (vào lệnh) | 6029 | 0.41% | 88% | 48% (25 / 27) | 7.6% / 4.9% | 2.2 / 5.0 |
| 15m (chỉ 60 ngày) | 3773 | 0.21% | 99% | 49% (19 / 32) | 10.6% / 6.7% | 2.1 / 5.0 |

Mốc theo ATR cho vàng tỷ lệ "đứng ngoài" như FX (mục 3: 52% ở 4h); mốc 1% thì không dùng được ở khung nhỏ. Cờ quá xa EMA và hai thang ZigZag vẫn nằm trong khoảng mục tiêu (15m hơi dày). Một năm dữ liệu với một giai đoạn giảm mạnh là mẫu hẹp: số đo chỉ cho thấy bộ lọc hoạt động được, không chứng minh có lợi thế. Đo lại khi có thêm dữ liệu.

**Phí:** giả định **0.005% mỗi chiều** (khoảng 0.36 USD/oz khứ hồi ở giá 3600, gộp spread và hoa hồng). Số thật của sàn: `--fee`, hoặc `--spread-pips` với **1 pip vàng = 0.10 USD/oz** (1 "giá" = 1 USD = 10 pip), ví dụ spread 30 cent là `--fee 0 --spread-pips 3`. Swap qua đêm của vàng có thể đáng kể và không được tính.

**Lot:** 1 lot = **100 oz**, tối thiểu và bước **0.01 lot = 1 oz** (quy ước phổ biến; sàn khác thì đổi theo sàn). `số oz = mức lỗ / (khoảng cách dừng lỗ + phí)`, làm tròn xuống 0.01 lot. Khi dừng lỗ xa hơn `mức lỗ − phí` (với mức lỗ 50 USD là khoảng 49.6 USD), ngay lot tối thiểu đã mất nhiều hơn mức lỗ: báo cáo, hình và `analyze_gold.py` nói **không đủ cho lot tối thiểu**; đừng tự làm tròn lên, đừng kéo dừng lỗ lại gần cho vừa lot. Ví dụ ngày 23/12/2026, giá 3603: dừng lỗ sát cách 35.3 USD (1.32 ATR 4h) → 0.01 lot, mất 35.67; dừng lỗ rộng cách 126.6 USD → lot tối thiểu mất khoảng 126.9, không vào được với mức lỗ 50.

**Chưa làm:** đối chiếu giá và giờ mở nến với một sàn vàng cụ thể; backtest riêng cho vàng; eval bằng agent.

**Trong lượt quét (từ 1.11.1):** theo yêu cầu của người dùng (23/12/2026), `chart-fx-scan` quét thêm XAUUSD sau 24 cặp tiền, giữ nguyên hồ sơ, bộ khung, phí và lot ở mục này. `--spread-pips` của cặp tiền không áp cho vàng (spread thật: `--spread-map XAUUSD=N`, thay cho phí giả định); `--risk` để bảng ghi lot của từng dừng lỗ. Quét TPS không có vàng.
