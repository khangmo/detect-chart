---
name: chart-playbook
description: "Quy trình đọc biểu đồ giá crypto, ngoại hối (FX) và vàng XAUUSD từ trên xuống theo Dow + EMA 34/89 + Fibonacci + phân kỳ MACD + kế hoạch vốn (từ tài liệu 'Jesse Livermore Fibo', 2018). Dùng bất cứ khi nào người dùng nhờ đọc hoặc phân tích biểu đồ, nến OHLCV, xác định xu hướng, tìm điểm và thời điểm vào lệnh, dừng lỗ, chốt lời, lập kế hoạch, tính lot, kiểm tra một ý tưởng trade, hoặc hỏi 'nên mua/bán chưa', 'vàng giờ thế nào', kể cả khi họ không nhắc tên hệ thống. Điều phối các skill chart-*. Mọi nhận định kèm hình (nến, EMA, mũi tên kịch bản). Khung nến: crypto 1d + 4h (vào 1h hoặc 4h), FX 4h + 1h (vào 15m hoặc 1h), XAUUSD 1d + 4h (vào 1h). Không đặt lệnh, không bảo đảm lợi nhuận, không bao phủ mẫu nến. EN: top-down chart reading for crypto, FX and gold (Dow, EMA 34/89, Fibonacci, MACD divergence, risk plan); use for any chart-analysis or trade-planning request."
compatibility: "Không cần công cụ riêng. Đầu vào: dữ liệu nến OHLCV hoặc ảnh biểu đồ có EMA. Tùy chọn: Python 3 để chạy scripts/chart_calc.py (lệnh analyze chạy trọn quy trình), scripts/fetch_klines.py (nến crypto công khai của Binance, chỉ đọc), scripts/fetch_fx.py (nến FX 15m, 1h, 4h công khai của Yahoo Finance, chỉ đọc; nến 15m chỉ có 60 ngày gần nhất), scripts/fetch_gold.py và scripts/analyze_gold.py (vàng XAUUSD từ giá chỉ số XAUUSDT công khai của Binance, chỉ đọc) và scripts/render_chart.py (vẽ hình minh họa, cần thêm thư viện matplotlib)."
metadata:
  version: "1.16.0"
  language: "vi, kèm tóm tắt EN"
  source: "Jesse Livermore Fibo.pdf (76 trang, chat lớp học Telegram 05-06/2018)"
---

# Chart playbook: quy trình đọc biểu đồ từ trên xuống

> **EN TL;DR.** A top-down workflow for reading crypto and FX price charts, distilled from a 2018 Vietnamese crypto trading course (FX support is an add-on with its own parameter profile, see `references/fx-profile.md`; so is spot gold XAUUSD from 1.11, section 10 of that file, fetched and analyzed with `scripts/analyze_gold.py`). (1) Read market structure with Dow theory (primary trend C1 vs secondary trend C2). (2) Read the main trend from two frames with EMA 34/89 (crypto and gold: 1d + 4h; FX: 4h + 1h), stand aside when they disagree, and require the entry frame (crypto: 1h or 4h; FX: 15m or 1h) to agree. (3) Pick one of three setups: EMA value-zone re-close, breakout and retest, confirmed accumulation. (4) Put the stop at the nearest support and size the position from a fixed money risk. (5) Set targets with trend-based Fibonacci extension and take profit in parts. (6) Treat MACD divergence and lower-high/lower-low structure as warning lights. Standing aside is a valid answer. This skill never places orders, never promises profit, and does not cover candlestick patterns. Every full assessment on candle data comes with annotated chart images (`scripts/render_chart.py`) so the reader sees where price is and where each scenario would go.

**Nhãn nguồn** (dùng trong mọi skill của bộ này): **[DOC tr.N]** = có trong tài liệu gốc, trang N · **[BASE]** = kiến thức nền chuẩn mà tài liệu giả định người đọc đã biết · **[ADD]** = bổ sung của người soạn bộ skill (tham số khởi điểm, cần hiệu chỉnh và kiểm chứng).

## Phạm vi và vì sao giới hạn như vậy

Bộ skill này truyền đạt **một cách đọc biểu đồ**, không phải một cỗ máy sinh lời. Tài liệu gốc là chat lớp học năm 2018: các ví dụ đều được chọn sau khi đã biết kết quả và không có thống kê nào. Vì vậy mọi đầu ra phải là kịch bản có điều kiện, có điểm vô hiệu, và nói rõ chỗ nào là quy tắc của tài liệu, chỗ nào là tham số do người soạn thêm.

- **Có bao phủ:** cấu trúc Dow, EMA 34/89 đa khung, Fibonacci retracement/extension, phân kỳ-hội tụ MACD, nhận diện gom-xả bằng cấu trúc giá, kế hoạch vốn và kỷ luật. **Ngoại hối (FX)** qua một hồ sơ tham số riêng: đây là phần mở rộng [ADD] chưa kiểm chứng, vì tài liệu gốc chỉ dạy crypto và còn khuyên chưa vững thì đừng sang forex (ký quỹ, cháy tài khoản) [DOC tr.54, 68]; xem `references/fx-profile.md`. **Vàng giao ngay XAUUSD** (từ 1.11) qua hồ sơ `gold` [ADD], đo trên một năm giá chỉ số, chưa backtest; xem `references/fx-profile.md` mục 10.
- **Không bao phủ:** mẫu nến (doji, nhấn chìm, pin bar…), phân tích khối lượng giao dịch, chỉ báo khác, tin tức và cơ bản, đòn bẩy và ký quỹ, swap, phí funding và trượt giá (FX còn có chính sách ngân hàng trung ương, can thiệp tỷ giá); phí sàn và spread thì tính được. Bạc, chỉ số, cổ phiếu và hợp đồng vàng kiểu XAUUSDT chưa được hiệu chỉnh. Nếu người dùng hỏi, nói thẳng là nằm ngoài bộ skill; có thể góp nhận xét chung nhưng gắn nhãn **[NGOÀI PHẠM VI]**.
- **Cách dùng "nến" đúng như tài liệu:** xác nhận bằng nến *đóng cửa* trên/dưới EMA hoặc mức cản [DOC tr.6, 40]; bỏ qua râu nến bất thường (flash pump/dump) khi kéo Fibo, phân vân thì vẽ cả hai [DOC tr.21, 31]; điểm xoay lấy từ đỉnh/đáy cây nến; cùng một logic áp dụng ở mọi khung nhưng đã chọn khung nào thì chỉ đọc khung đó [DOC tr.9].

## Bộ khung nến theo loại tài sản [ADD, theo cách đọc biểu đồ của người dùng bộ skill]

Mỗi loại tài sản dùng một bộ ba khung. **Xu hướng chính đọc từ hai khung** (bối cảnh + chính); vào lệnh ở khung vào lệnh, hoặc ngay trên khung chính khi muốn vào kiểu swing.

| Vai trò | Crypto | FX | Vàng XAUUSD | Làm gì |
|---|---|---|---|---|
| Khung bối cảnh | 1d | 4h | 1d | cùng khung chính đọc xu hướng chính; hai khung ngược hướng thì đứng ngoài |
| Khung chính | 4h | 1h | 4h | EMA 34/89 lọc xu hướng, cấu trúc Dow hai thang, C1/C2, độ hồi, setup B, dừng lỗ, mục tiêu |
| Khung vào lệnh | 1h, hoặc ngay trên khung chính (4h) | 15m, hoặc ngay trên khung chính (1h) | 1h, hoặc ngay trên khung chính (4h) | setup A: nến đóng cửa lại phía thuận xu thế sau nhịp hồi |

- **Vàng XAUUSD** dùng bộ khung 1d + 4h, vào 1h (theo cách người dùng đọc vàng); muốn bộ khung FX (4h + 1h, vào 15m) thì `--frame-set fx` (`analyze_gold.py`) hoặc `--asset-class fx`.
- **Cách đọc các skill:** FX dịch mỗi khung xuống một bậc so với crypto. Mọi ví dụ trong các skill chart-* ghi H4, H1, D1 là **bộ khung crypto**; với FX đọc theo vai trò (khung chính = H1, bối cảnh = H4, vào lệnh = M15). Tài liệu gốc chỉ có H4 làm khung lọc và M15/H1 để vào lệnh [DOC tr.37, 40]; việc đọc hai khung và bộ khung FX là [ADD].
- **Xu hướng chính từ hai khung:** cùng hướng (cùng UP hoặc cùng DOWN) → xu hướng chính rõ, BIAS theo khung chính. **Ngược hướng** (một UP, một DOWN) → xung đột tầng 1: `STAND_ASIDE`. **Khung bối cảnh chưa rõ hướng** (UNCLEAR) → chưa đồng thuận: `STAND_ASIDE` (người dùng, 26/12/2026: không đồng thuận thì bỏ qua). Thiếu khung bối cảnh thì `analyze` vẫn chạy bằng một khung và có cờ nhắc. `--context-warn-only` đưa về cách của v1.3 (ngược hướng chỉ cảnh báo).
- **Vào lệnh ngay trên khung chính** (crypto 4h, FX 1h): truyền cùng một tệp CSV cho `--primary` và `--entry-frame`. Dừng lỗ xa hơn và khối lượng nhỏ hơn so với vào ở khung nhỏ. BIAS chỉ có hướng khi một nến khung chính đã đóng lại phía thuận xu thế, nên trong lúc giá còn hồi giữa hai EMA kết luận là đứng ngoài (hình vào lệnh có đuôi `_vao-lenh` ở tên tệp).
- **Truyền khung khác bộ khung của hồ sơ:** `analyze` vẫn chạy nhưng có cờ nêu bộ khung đúng, vì các ngưỡng [ADD] chỉ được đo trên bộ khung đó (`references/fx-profile.md` mục 4). Đừng dùng bộ khung crypto cho cặp tiền (và ngược lại) khi người dùng không yêu cầu.
- **Nến 15m của FX** từ Yahoo chỉ có 60 ngày gần nhất, nên không tái tạo được thời điểm cũ hơn khoảng 56 ngày cho khung vào lệnh; cần thì nhờ người dùng xuất CSV.

## Đầu vào cần có (hỏi người dùng nếu thiếu)

1. **Dữ liệu giá:** OHLCV theo bộ khung của loại tài sản: crypto và vàng 1d, 4h và khung vào lệnh (1h, hoặc dùng luôn 4h); FX 4h, 1h và khung vào lệnh (15m, hoặc dùng luôn 1h). Mỗi khung khoảng 200 nến trở lên để EMA 89 ổn định (khung chính nên từ 300). Khung chu kỳ (crypto 1d, FX 4h) cần dài để tìm đúng đầu chu kỳ: crypto 600 nến 1d, FX toàn bộ nến 4h (khoảng 3.000; `fetch_fx.py` làm sẵn). Nếu chỉ có ảnh: ảnh phải thấy EMA 34 và EMA 89; nếu không, nhờ người dùng bật hai EMA (kiểu EMA, giá close) hoặc cung cấp giá trị. Số đọc từ ảnh phải ghi là *ước lượng từ ảnh*.
2. **Thị trường:** spot (không bán khống) hay có bán khống/ký quỹ. Quyết định việc "giá dưới EMA" nghĩa là đứng ngoài hay canh bán. FX bán khống được như mua (bán cặp tiền): dùng `margin`, trừ khi người dùng nói rõ chỉ được mua.
3. **Thông số rủi ro:** vốn và mức lỗ chấp nhận mỗi lệnh. Nếu chưa có, dùng 0.5% vốn làm ví dụ minh họa (suy ra từ ví dụ 50$/10.000$ ở tài liệu tr.57–59) và nói rõ đó chỉ là ví dụ.
4. **Mã, khung, thời điểm của nến cuối cùng.** Chỉ dùng thông tin có tại thời điểm đó; không mượn diễn biến sau đó.
5. **Loại tài sản:** crypto, FX hay vàng XAUUSD. Tên mã là cặp tiền (USDJPY, EUR/USD, kể cả có đuôi của sàn như EURUSDm, EURUSD.r) thì `analyze` tự dùng hồ sơ FX, XAUUSD thì dùng hồ sơ gold; mã khác (bạc, chỉ số, cổ phiếu, XAUUSDT) chưa được hiệu chỉnh: `analyze` gắn cờ ở đầu và không đoán phí; nói rõ với người dùng và chạy `scripts/calibrate_flat.py` trước khi tin kết luận.
6. **Phí giao dịch:** phí sàn mỗi chiều (%) hoặc spread tính bằng pip. Chưa có thì `analyze` dùng giả định (crypto 0.1%/chiều, cặp tiền 2 pip, XAUUSD 0.005%/chiều ≈ 0.36 USD/oz) và phải ghi là giả định.

## Nguồn dữ liệu và chạy nhanh (khi chạy được Python)

- **Chỉ dùng nến đã đóng.** Nến đang chạy có thể đổi chiều trước khi đóng, nên mọi quy tắc "đóng cửa trên/dưới" sai nếu tính cả nó. CSV có cột `closed` thì script tự bỏ nến chưa đóng; không có cột đó thì thêm `--drop-last` khi nến cuối đang chạy.
- **Các khung phải tải cùng lúc.** `analyze` báo `LỆCH THỜI ĐIỂM` khi một khung dừng sớm hơn khung khác: tải lại mọi khung rồi chạy lại, không kết luận trên bộ nến đó.
- **Người dùng chỉ mở sẵn một biểu đồ** (ví dụ TradingView): biểu đồ web vẽ bằng canvas nên chỉ đọc được chú giải (giá, EMA, MACD), không đọc được từng nến; khung đang mở cũng có thể không nằm trong bộ khung (đã gặp: biểu đồ đang ở D1 khi cần H4). **Không tự đổi mã, khung, chỉ báo hay lưu layout của người dùng** khi chưa được phép: đó là không gian làm việc của họ. Thay vào đó lấy nến của bộ khung bằng `scripts/fetch_klines.py SYMBOL --out-dir THU_MUC` (crypto: d1.csv, h4.csv, h1.csv; nguồn công khai, chỉ đọc) hoặc `scripts/fetch_fx.py CẶP --out-dir THU_MUC` (FX: m15.csv, h1.csv, h4.csv), hoặc nhờ họ xuất CSV, rồi đối chiếu giá cuối và EMA với chú giải trên biểu đồ (lệch nhỏ do nến đang chạy và cách khởi tạo EMA là bình thường).
- **Ngoại hối (FX):** Binance không có cặp tiền. Lấy nến bằng `scripts/fetch_fx.py CẶP --out-dir THU_MUC` (Yahoo Finance, chỉ đọc; ghi `m15.csv`, `h1.csv`, `h4.csv` đúng bộ khung FX; 4h dựng lại từ 1h theo ngày FX mở 17:00 giờ New York; nến 15m chỉ có 60 ngày; không có khối lượng; giá lệch vài pip giữa các nguồn) hoặc nhờ người dùng xuất CSV. **Dùng bộ khung FX (4h, 1h, 15m), không dùng 1d, 4h, 1h của crypto** trừ khi người dùng yêu cầu. `analyze` tự dùng **hồ sơ `fx`** khi tên mã là cặp tiền (hoặc `--asset-class fx`): EMA 89 "phẳng" khi đổi dưới 0.65 ATR/20 nến thay vì 1% giá (mốc 1% làm 97–100% nến H4 của 9 cặp tiền thành "phẳng", nên bộ lọc luôn bảo đứng ngoài), và không đặt trần 10% vốn mỗi lệnh. **Đọc `references/fx-profile.md` trước khi viết nhận định FX**: số đo, cách đổi ra lot, kiểm ký quỹ, các thứ nằm ngoài phạm vi. Nếu `analyze` báo STAND_ASIDE cho một cặp tiền mà hồ sơ in ra là `crypto`, chạy lại với `--asset-class fx`.
- **Vàng XAUUSD (một lệnh):** Yahoo không có `XAUUSD=X` và Binance spot không có vàng. Chạy `python scripts/analyze_gold.py --out-dir THU_MUC --equity VỐN --risk MỨC_LỖ --render` từ thư mục làm việc của người dùng: tải **giá chỉ số XAUUSDT của Binance** (bỏ giờ vàng nghỉ), `analyze` hồ sơ gold, xếp nhóm bằng đúng quy tắc của bộ skill, tính lot (1 lot = 100 oz, tối thiểu 0.01) và vẽ hình; in cả báo cáo và tóm tắt, ghi `bao-cao.txt`, `a.json`, `ke-hoach.json`. **Luôn nói đây là giá chỉ số, không phải giá sàn** (lệch vài USD): người dùng đối chiếu rồi mới đặt mức, hoặc đưa CSV của sàn và chạy với `--no-fetch`. Nếu mức lỗ không đủ cho lot tối thiểu thì nói rõ, không tự tăng mức lỗ hay kéo dừng lỗ lại cho vừa. Chi tiết: `references/fx-profile.md` mục 10.
- **Một lệnh:** `python scripts/chart_calc.py analyze --dir THU_MUC --symbol X --market spot|margin --tz 7` tự chọn tệp khung theo loại tài sản (crypto và vàng: `h4.csv` chính, `h1.csv` vào lệnh, `d1.csv` bối cảnh; FX: `h1.csv` chính, `m15.csv` vào lệnh, `h4.csv` bối cảnh); thêm `--entry-on-primary` để vào lệnh ngay trên khung chính. Hoặc truyền từng tệp: crypto `--primary H4.csv --entry-frame H1.csv --context D1.csv`, FX `--primary H1.csv --entry-frame M15.csv --context H4.csv` (thêm `--asset-class auto|crypto|fx|gold` nếu cần ép hồ sơ). Lệnh in ra BIAS, xu hướng chính từ hai khung, trạng thái EMA từng khung, cấu trúc Dow hai thang, C1/C2 và độ hồi, cờ "quá xa EMA", trạng thái setup A và B, bảng RR với mục tiêu đã lọc. Thêm `--entry GIÁ --stop GIÁ [--equity VỐN --risk MỨC_LỖ]` để kiểm tra một kế hoạch cụ thể; `--fee` và `--spread-pips` đặt phí thật (RR và khối lượng tính sau phí); `--json` cho agent khác. Script chỉ cho **dữ kiện**; viết kịch bản và quyết định chờ hay đứng ngoài vẫn theo các skill.

## Bản đồ hệ thống

| Lớp | Công cụ | Câu hỏi nó trả lời | Skill |
|---|---|---|---|
| 1. Cấu trúc | Dow: C1/C2, điểm xoay | Xu hướng chính là gì? Nhịp hồi đã kết thúc chưa? | `chart-dow-structure` |
| 2. Bộ lọc | EMA 34/89 khung chính + khung bối cảnh + khung vào | Được phép mua, bán hay đứng ngoài? | `chart-trend-filter` |
| 3. Sức mạnh | Fibo retracement | Nhịp hồi mạnh hay yếu? | `chart-fib-retracement` |
| 4. Vào lệnh | Setup A, B, C (và mẫu TPS của người dùng, đường xu hướng) | Vào ở đâu, khi nào? | `chart-setup-ema-value-zone`, `chart-setup-breakout-retest`, `chart-divergence-accumulation`, `chart-setup-tps`, `chart-trendline` |
| 5. Thoát lệnh | Fibo extension, cản | Chốt lời ở đâu? | `chart-fib-extension` |
| 6. Cảnh báo | Phân kỳ MACD, cấu trúc gom/xả | Có nên tin đà này không? | `chart-divergence-accumulation` |
| 7. Vốn | Kế hoạch vốn, kỷ luật | Vào bao nhiêu? Khi nào nghỉ? | `chart-risk-plan` |

## Quy trình 6 bước

1. **Đọc cấu trúc và lọc xu hướng trên khung chính, đối chiếu khung bối cảnh** (`chart-dow-structure`, `chart-trend-filter`) → `BIAS` ∈ {`LONG_ONLY`, `SHORT_ONLY`, `STAND_ASIDE`}. Xu hướng chính đọc từ hai khung (crypto 1d + 4h; FX 4h + 1h): cùng hướng thì BIAS theo khung chính, ngược hướng thì `STAND_ASIDE`. Đọc cấu trúc ở **hai thang**: thang chính (5×ATR) cho biết C1 lớn và phe nào đang chiếm ưu thế; thang chi tiết (3×ATR) cho các điểm neo của setup. C1 phải **cùng hướng với EMA khung chính**: nhịp gần nhất ngược xu thế là C2, không phải C1. Lý do: đánh ngược xu thế của khung lọc là nguồn thua lỗ lớn nhất mà tài liệu cảnh báo [DOC tr.40]; còn một thang duy nhất thì C1 dễ bị chọn sai (đã gặp trên BTCUSDT H4: nhịp hồi 6,8% bị coi là C1, độ hồi ra 119%).
2. **Chọn khung vào lệnh: khung nào kích hoạt thì vào ở khung đó** (crypto 4h hoặc 1h; FX 1h hoặc 15m) [ADD, cách của người dùng]:
   - **Vào ở khung chính** (FX 1h): cần khung bối cảnh và khung chính đồng thuận; **không xét khung nhỏ hơn**.
   - **Vào ở khung nhỏ** (FX 15m): cần cả ba khung đồng thuận (4h, 1h, 15m; 15m đóng cửa cùng phía hai EMA). Ngược nhau thì bỏ qua [DOC tr.40].
   - **Trendline và phá Dow vẽ, đo ngay trên khung vào lệnh:** vào ở 1h thì xét trên 1h, vào ở 15m thì xét trên 15m.
   Giá đã **quá xa EMA** (xem công thức) thì không đuổi: chờ hồi về vùng giá trị hoặc test lại.
3. **Chọn kịch bản vào lệnh** và chấm sức mạnh nhịp hồi: A `chart-setup-ema-value-zone`, B `chart-setup-breakout-retest`, C `chart-divergence-accumulation`; dùng `chart-fib-retracement` để biết xu thế cũ còn khỏe không (đo ở hai thang; nhãn khác nhau thì lấy nhãn thận trọng). Không có kịch bản nào đủ điều kiện thì báo "chưa có setup" kèm điều kiện cần theo dõi.
4. **Dừng lỗ và khối lượng** (`chart-risk-plan`): dừng lỗ ở hỗ trợ gần nhất; khối lượng suy ra từ mức lỗ cố định (đã gồm phí và spread), dừng lỗ xa thì giảm khối lượng [DOC tr.37, 59]. Dừng lỗ nhỏ hơn 1 ATR của khung chính dễ bị quét bởi nhiễu: nói rõ khi chọn.
5. **Chốt lời**: chưa phá đỉnh/đáy C1 thì dùng cản (điểm cuối C1, đỉnh đáy cũ); đã phá (C1 tái diễn) mới kéo extension (`chart-fib-extension`). Extension neo **từ đầu chu kỳ** và vẽ một lần trên khung lớn (crypto 1d, FX 4h) [DOC tr.16, 21, 22]; kế hoạch chỉ lấy mức đó khi đỉnh/đáy gần của setup đã phá và chu kỳ đã tái diễn C1. RR tối thiểu 1:1 **sau phí**, ưu tiên 1:2; mục tiêu nào có RR < 1 thì **bỏ**, hết mục tiêu đạt chuẩn thì kèo chưa đạt chuẩn; chia phần, chốt 50% rồi dời dừng lỗ về điểm vào [DOC tr.36–37, 62–63].
6. **Cảnh báo và kỷ luật:** phân kỳ/cấu trúc xả (`chart-divergence-accumulation`), dính dừng lỗ 3 lần liên tiếp thì nghỉ, ghi nhật ký (`chart-risk-plan`).

## Thời điểm vào lệnh (tóm tắt; ví dụ có hình ở `references/entry-timing.md`)

Cả quy trình trên chỉ để trả lời một câu: **nến nào được phép mở lệnh.** Nến đó luôn là một nến **đã đóng cửa** ở khung vào lệnh (hoặc khung chính khi vào kiểu swing) [DOC tr.6, 40]; râu nến, nến đang chạy và giá chạm một mức chưa phải tín hiệu. Trước khi nói "vào", trả lời bốn câu theo thứ tự:

1. **Được phép theo hướng nào?** `BIAS` có hướng, khung vào cùng phía hai EMA, chưa dính 3 dừng lỗ liên tiếp, giá không đi ngang quanh EMA. Không thì đứng ngoài.
2. **Đang chờ cái gì?** A: giá hồi về vùng hai EMA, rồi đóng cửa lại phía xu thế. B: nến đóng cửa vượt P1, rồi giá quay lại vùng test (P1 ± 0.5 ATR). Nêu mức giá cụ thể.
3. **Nến nào kích hoạt?** Trạng thái `TRIGGER` trên nến đã đóng. Vào ở giá đóng cửa của nến đó hoặc giá mở cửa nến kế, hoặc đặt lệnh chờ trong vùng test [thời điểm vào: ADD]. `analyze` ghi dòng "thời điểm vào" khi `TRIGGER`.
4. **Còn chỗ để vào không?** RR sau phí ≥ 1 tới mục tiêu đầu, dừng lỗ từ 1 ATR khung chính, giá không quá xa EMA, chưa phá hụt. Không đạt thì bỏ kèo này và chờ nhịp kế tiếp; không bù lệnh.

Chưa có nến kích hoạt thì không có lệnh. Giá chạy luôn không quay lại test thì không đuổi (một số kèo tốt sẽ bị bỏ lỡ; đó là cái giá của kỷ luật). Báo cáo ghi thời điểm vào ở mục 4 và 5 (nến nào, đóng cửa lúc nào, hoặc đang chờ nến nào ở mức giá nào).

## Ba loại breakout: phân biệt trước khi hành động

Người dùng hỏi "đây là phá gì", "phá thế này đã vào được chưa", hay biểu đồ vừa phá một đường hoặc một mức: nói rõ là loại nào trong ba loại. "Sớm" hay "muộn" là thứ tự xuất hiện thường gặp, không phải xếp hạng lãi lỗ (chưa có thống kê).

| | Phá trendline (đường chéo) | Phá hỗ trợ, kháng cự (mức ngang) | Phá theo Dow |
|---|---|---|---|
| Cái bị phá | đường nối ít nhất 3 đỉnh (đáy) của nhịp hồi | vùng giá đã nhiều lần chặn giá | điểm cuối C1 (`P1`), sau khi đã có nhịp C2: cấu trúc C1 → C2 → C1 |
| Thường xuất hiện | sớm nhất | tùy vị trí của mức | muộn hơn |
| Nói được gì | nhịp hồi có thể đã hết | phe kia yếu đi ở mức đó, có thể đảo chiều | xu thế tiếp diễn được xác nhận (C1 tái diễn) |
| Chưa nói được gì | chưa xác nhận xu hướng | chưa xác nhận xu hướng nếu không đủ cấu trúc C1 → C2 → C1 | không bảo đảm giá đi tiếp; vẫn có phá hụt |
| Làm gì | chỉ dùng theo hướng bộ lọc xu hướng cho phép; không dùng một mình để vào | dùng làm mục tiêu, mốc vô hiệu, hoặc điểm phá của setup C (sau gom); không vào chỉ vì vừa thủng một mức | setup B: chờ quay lại test `P1` |
| Đọc thêm | `chart-trendline`, `chart-setup-tps` | `chart-divergence-accumulation` | `chart-setup-breakout-retest` |

- Cả ba đều tính bằng **nến đóng cửa** vượt, không tính râu.
- Một mức ngang trùng đúng `P1` thì đó là phá theo Dow.
- Ba cách trùng nhau là ca TPS (mục TPS bên dưới).
- Nguồn: phá cản và phá trendline là các cách vào lệnh [DOC tr.25, 37, 40]; cách đặt ba loại cạnh nhau tham khảo video "Phân biệt các loại breakout" của HEALER Financial (11/2021, đọc qua phụ đề tự động) và được người soạn bổ sung quy tắc của bộ skill [ADD]. Khác video: bộ skill không dùng phá trendline để đánh đảo chiều ngược khung lọc, và đòi ít nhất 3 điểm chạm (riêng mẫu TPS chấp nhận 2).

## Rà soát nhiều cặp FX (từ 1.8)

Người dùng nhờ rà soát cả danh sách forex của họ (24 cặp và vàng XAUUSD) để tìm cơ hội vào lệnh: dùng skill `chart-fx-scan`. Script `scripts/scan_fx.py` tải nến từng cặp, chạy đúng quy trình trên cho mỗi cặp, xếp loại (CÓ KẾ HOẠCH, SẮP KÍCH HOẠT, THEO DÕI, KÍCH HOẠT NHƯNG KHÔNG VÀO ĐƯỢC, ĐỨNG NGOÀI) rồi bạn làm nhận định đầy đủ cho cặp đáng chú ý theo báo cáo 8 mục bên dưới, kèm hình kế hoạch (điểm vào, dừng lỗ, mục tiêu bằng đường thẳng có mũi tên) cho cặp có thể vào lệnh, kể cả phải chờ (từ 1.9; cả nhóm THEO DÕI từ 1.9.1, chưa phá P1 thì chưa có mục tiêu). Chỉ một cặp thì làm thẳng theo quy trình ở trên.

## Mẫu TPS (Thùng Phá Sảnh, từ 1.10)

Người dùng nhắc **TPS** hoặc nhờ kiểm một biểu đồ 15m theo mẫu đó: dùng `chart-setup-tps` (định nghĩa, trạng thái, hai dừng lỗ, mục tiêu; bộ dò `scripts/tps.py`, lệnh `explain` cho biết vì sao có hoặc không có). Nhờ rà soát cả danh sách forex tìm TPS ("rà soát các cặp FOREX xem có cặp nào theo mô hình TPS không"): `chart-tps-scan` (`scripts/scan_tps.py`). Vẽ hoặc kiểm một đường xu hướng: `chart-trendline`. TPS là ca hiếm khi phá Dow, phá trendline và vùng giá trị EMA trùng nhau, do người dùng đặt tên: tài liệu gốc không có, định nghĩa và mọi ngưỡng là [ADD], chưa có thống kê. TPS trên 15m đòi 4h và 1h cùng chiều, TPS trên 1h chỉ đòi 4h nên vẫn có thể báo khi BIAS của bộ skill chính (4h + 1h) đang đứng ngoài: nêu cả hai và nói rủi ro cao hơn. Các quy tắc chung vẫn áp dụng: nến đã đóng, dừng lỗ từ 1 ATR khung chính, RR sau phí, không đuổi giá xa EMA, chưa phá đỉnh neo thì chưa có Fibo extension.

## Khảo sát từng kỹ thuật trên nhiều cặp (từ 1.15)

Người dùng hỏi riêng một kỹ thuật cho nhiều cặp (kẻ trendline, phá trendline, phá Down, Fibo hồi, Fibo mở rộng) hoặc nhờ tìm điểm vào mà **không đòi đủ mọi yếu tố**:

```
python -B -I THU_MUC_SKILLS/chart-playbook/scripts/quet_ky_thuat.py [--loai trendline,pha-trendline,pha-down,fibo-hoi,fibo-mo-rong] [--pairs ...] [--frames 1h,15m]
```

Một bộ đo chung (`scripts/ky_thuat.py`) dùng đúng điểm xoay và cách dựng đường của TPS. Kết quả: bảng điểm vào, bảng khảo sát từng cặp và hình trong `ky-thuat/<ngày-giờ>/index.html`. Phân biệt: `chart-tps-scan` đòi đủ mọi yếu tố TPS; `chart-fx-scan` theo setup A, B của bộ skill; lệnh này báo mọi cú phá và chỉ ghi chú thuận hay ngược xu hướng, người dùng tự quyết; riêng cú phá sau nhịp hồi từ 80% đợt đi trước bị loại và liệt kê riêng. Luôn nói: kịch bản có điều kiện, chưa backtest, quét nhiều cặp càng dễ gặp tín hiệu ngẫu nhiên.

## Công thức cốt lõi (đủ dùng khi chỉ nạp được file này)

- **Độ hồi C2** = phần trăm quãng C1 đã bị lấy lại = `|C2_extreme − C1_end| / |C1_start − C1_end|`. Phân loại: ≤50% nông · 50–76.4% sâu · >76.4% rủi ro đảo chiều (C2 có thể thành C1 mới) [DOC tr.5–8]. **Từ 80% thì Down đó không còn giá trị** (quy ước của người dùng, 28/12/2026): bỏ mọi kế hoạch dựng trên đỉnh, đáy của nó, ở mọi cỡ sóng (`chart-dow-structure`).
- **Giá mức Fibo extension** = `P2 + L × (P1 − P0)`; `P0` đầu chu kỳ (đỉnh cao nhất khi giảm, đáy thấp nhất khi tăng), `P1` cuối C1 đầu tiên, `P2` cuối C2 đầu tiên, `L` ∈ {0.618, 1, 1.618, 2.618}. Chỉ dùng sau khi giá đã đóng cửa vượt `P1` (C1 tái diễn); chưa phá thì không ghi mức hay RR nào từ extension, kể cả trong kịch bản "nếu phá" [DOC tr.10, 15, 21; công thức kiểm chứng với biểu đồ tr.31, 67].
- **Khối lượng** = `mức_lỗ_tiền / (|vào − dừng_lỗ| / vào + phí_khứ_hồi_%)`; trần mặc định 10% vốn mỗi lệnh [DOC tr.57–59; trần: ADD]. Hồ sơ FX và gold không đặt trần (trần là quy tắc spot, sẽ chặn kế hoạch ký quỹ): khối lượng là giá trị danh nghĩa, đổi ra lot và kiểm ký quỹ theo `references/fx-profile.md` mục 6 [ADD].
- **Lot vàng XAUUSD** = `mức_lỗ / (|vào − dừng_lỗ| + phí USD/oz) / 100`, làm tròn xuống 0.01 (1 lot = 100 oz, tối thiểu 0.01 = 1 oz). Ra dưới 0.01 thì **không vào được với mức lỗ đó** (lot tối thiểu mất hơn mức đã định) [ADD; `references/fx-profile.md` mục 10].
- **EMA 89 "phẳng"** (bộ lọc xu hướng của từng khung): `|EMA89[t] − EMA89[t−20]|` nhỏ hơn 1% giá (hồ sơ crypto) hoặc nhỏ hơn 0.65 × ATR(14) (hồ sơ FX và gold); phẳng thì `UNCLEAR` và đứng ngoài. Đo bằng ATR thì crypto và FX có độ dốc trung vị giống nhau (khoảng 0.9 ATR/20 nến), đo bằng phần trăm thì không; mốc 0.65 ATR cho FX giữ tỷ lệ "đứng ngoài" quanh 51–52% ở cả ba khung 4h, 1h, 15m [ADD, số đo ở `references/fx-profile.md`].
- **Xu hướng chính từ hai khung** = trạng thái (UP / DOWN / UNCLEAR) của khung bối cảnh và khung chính, tính bằng cùng một quy tắc: cùng UP hoặc cùng DOWN → rõ; một UP một DOWN → `STAND_ASIDE`; khung bối cảnh UNCLEAR → `STAND_ASIDE` [ADD].
- **RR** = `(|mục_tiêu − vào| − phí) / (|vào − dừng_lỗ| + phí)`, phí khứ hồi tính bằng đơn vị giá = `vào × 2 × phí_mỗi_chiều + spread` [ADD: công thức có phí; RR tối thiểu 1:1 là của tài liệu].
- **Kỳ vọng mỗi lệnh (đơn vị R)** = `p × RR − (1 − p)`; tỷ lệ thắng hòa vốn `p* = 1 / (1 + RR)` [ADD, suy từ bảng tr.58].
- **Quá xa EMA** = `|close − EMA89| > 6 × ATR(14)` hoặc `|close − EMA34| > 4 × ATR(14)` của chính khung đó. Tài liệu chỉ nói giá xa MA sẽ quay lại [DOC tr.23]; hai ngưỡng là [ADD], hiệu chỉnh ngày 15/12/2026 trên BTC và ETH ở H1, H4, D1 (vượt ngưỡng ở khoảng 2–9% số nến với EMA89 và 3–5% với EMA34; mẫu chủ yếu là một giai đoạn giảm mạnh, nên cần hiệu chỉnh lại trên mã và giai đoạn của bạn bằng `scripts/calibrate_extended.py`). Đã đo thêm trên 9 cặp tiền (17-18/12/2026): cờ (EMA89 hoặc EMA34) bật ở 4.7% số nến 4h, 6.1% số nến 1h và 8.9% số nến 15m (crypto cùng giai đoạn: 3.4–3.8%), vẫn là thiểu số nến nên giữ nguyên hai ngưỡng cho FX.
- **Lọc mục tiêu theo RR** = với điểm vào và dừng lỗ đã chọn, chỉ giữ mức extension có `RR ≥ 1`; TP1 là mức gần nhất còn phía trước và đạt chuẩn trong {100%, 161.8%, 261.8%}, TP2 là 261.8% nếu đạt chuẩn và khác TP1; mức nào cũng đã qua thì chốt theo cản; mức đã nằm sau điểm vào hoặc có giá ≤ 0 thì loại [DOC tr.36; cách chọn TP1/TP2: ADD].

## Bảng tình huống → hành động

| Tình huống | Hành động | Nguồn |
|---|---|---|
| Khung chính (crypto 4h, FX 1h) giá trên EMA 34 và 89, khung bối cảnh cùng hướng, khung vào cũng trên | Tìm điểm vào theo A hoặc B | [DOC tr.37, 40; đọc hai khung: ADD] |
| Khung chính trên EMA nhưng khung vào dưới EMA | Đứng ngoài; chờ nến khung vào đóng cửa lại trên cả hai EMA | [DOC tr.40] |
| Khung bối cảnh ngược hướng khung chính (crypto: 1d giảm, 4h tăng; FX: 4h giảm, 1h tăng, và ngược lại) | Đứng ngoài (xung đột tầng 1); chờ hai khung cùng hướng | [ADD] |
| Khung bối cảnh chưa rõ hướng (đi ngang hoặc giá giữa hai EMA), khung chính có hướng | Hai khung chưa đồng thuận: `STAND_ASIDE` | [ADD] |
| Khung chính giá dưới EMA 34 và 89 | Không mua. Spot: đứng ngoài, theo dõi dấu hiệu gom (C). Có bán khống: canh bán theo gương của A | [DOC tr.23, 25, 40] |
| Giá nằm giữa EMA 34 và 89 | Đứng ngoài; chờ đóng cửa vượt lên trên cả hai | [DOC tr.37; tổng quát hóa: ADD] |
| EMA đi ngang, giá cắt EMA liên tục | Sideway: đứng ngoài | [DOC tr.23] |
| Dính dừng lỗ 3 lần liên tiếp trên một mã | Coi là sideway: nghỉ, quan sát | [DOC tr.25, 42, 57] |
| Giá đổi phía so với hai EMA từ 3 lần trong 13 nến đóng cửa cuối (`analyze` ghi một dòng cảnh báo) | Dấu hiệu đi ngang quanh EMA: chưa phải lúc vào theo EMA, cân nhắc đứng ngoài; cờ này không tự đổi `BIAS` | [DOC tr.23, 25; ngưỡng: ADD] |
| Nến đang chạy hoặc râu đâm qua một mức nhưng chưa đóng cửa vượt | Chờ nến đóng cửa; râu không tính | [DOC tr.6, 40] |
| Giá phá rồi chạy luôn, không quay lại vùng test | Không đuổi; chờ nhịp hồi hoặc lần test kế tiếp (có thể không có: chấp nhận bỏ lỡ) | [ADD] |
| Đã phá rồi một nến đóng cửa lùi quá vùng test lại (mua: dưới `P1 − 0.5 ATR`; bán: trên `P1 + 0.5 ATR`) | Phá hụt: bỏ kèo; nến đóng cửa vượt `P1` lần nữa mới là lần phá mới | [ADD] |
| Nhịp hồi ở khung vào đóng cửa qua đáy swing gần nhất trước nó (bán: đỉnh swing) | Setup A hủy; chờ cấu trúc mới | [ADD] |
| Mã không phải crypto, cặp tiền hay XAUUSD (bạc, chỉ số, cổ phiếu, XAUUSDT) | Nói rõ chưa hiệu chỉnh, kết quả chỉ tham khảo | [ADD] |
| Hỏi vàng XAUUSD | `analyze_gold.py`; nói rõ giá chỉ số không phải giá sàn, hồ sơ gold [ADD] chưa backtest | [ADD] |
| Vàng: dừng lỗ xa hơn mức lot tối thiểu 0.01 chịu được | Không vào với mức lỗ đó; không làm tròn lot lên, không kéo dừng lỗ lại gần cho vừa | [ADD] |
| Giá phá đỉnh C1 sau nhịp C2 | Kịch bản B; mục tiêu theo extension của chu kỳ (vẽ một lần từ đầu chu kỳ); chia chốt lời | [DOC tr.10, 15, 16] |
| Giá đã đi qua hết 100/161.8/261.8 của chu kỳ | Không còn mục tiêu extension; chốt theo đỉnh/đáy cũ gần nhất phía trước | [DOC tr.36–37; ADD] |
| Đỉnh/đáy gần đã phá nhưng chu kỳ khung lớn chưa tái diễn C1 | Chưa dùng extension; chốt theo cản gần nhất phía trước | [DOC tr.16, 21] |
| Chưa đóng cửa vượt đỉnh/đáy C1 | Không kéo extension, không ghi mục tiêu hay RR từ nó; mục tiêu tạm là điểm cuối C1 hoặc cản gần nhất; nêu mức phải phá | [DOC tr.10, 15, 21] |
| C2 hồi ≤ 50% quãng C1 | Xu thế cũ còn khỏe; ưu tiên A/B cùng hướng C1 | [DOC tr.5–6] |
| C2 hồi 50–76.4% | Xu thế cũ yếu; giảm khối lượng hoặc đứng ngoài | [DOC tr.6] |
| C2 hồi quá 76.4% | C2 có thể thành C1; không ra quyết định, chờ cấu trúc Dow mới | [DOC tr.8] |
| C2 hồi từ 80% quãng C1 | Down đó không còn giá trị: không chờ phá, không vào theo phá Down, không lấy đỉnh đáy của nó; là Down đầu chu kỳ thì không kéo extension; chờ Down mới | [quy ước người dùng 28/12/2026] |
| Phân kỳ MACD trên khung chính (FX: cả khung bối cảnh H4) sau đợt tăng | Cảnh báo khả năng đảo chiều giảm: không mua mới; siết dừng lỗ hoặc chốt dần | [DOC tr.32–33, 55] |
| Hội tụ trên H4 mà cấu trúc chưa đổi (chưa có đáy và đỉnh cao dần) | Nói là khả năng đảo chiều tăng, chưa mua; chờ cấu trúc đổi và phá cản (setup C) | [DOC tr.33, 36, 45; cách đọc: ADD] |
| Hội tụ + ít nhất 2 đáy cao dần + 2 đỉnh cao dần | Đưa vào danh sách theo dõi; mua khi phá một kháng cự (C) | [DOC tr.45, 50] |
| Hội tụ khi đang canh bán | Không bán mới; lệnh bán đang lãi thì siết dừng lỗ hoặc chốt dần | [ADD: gương của phân kỳ] |
| Forex, vàng, hợp đồng: phân kỳ + ít nhất 2 đỉnh thấp dần + 2 đáy thấp dần | Theo dõi; bán khi thủng một hỗ trợ (C chiều bán). Spot: chỉ ngừng mua, giữ hay cắt | [ADD] |
| Giá chạm mục tiêu Fibo extension | Chốt phần theo kế hoạch; không bắt đảo chiều | [DOC tr.16, 18, 63] |
| Đang giữ hàng mà giá phá hỗ trợ | Cắt; chờ dấu hiệu gom mới vào lại; không bình quân giá xuống | [DOC tr.52–54, 61] |
| Giá quá xa EMA, cùng chiều xu thế (ví dụ 4+ ATR dưới EMA 34 khi đang giảm) | Không đuổi theo; chờ hồi về vùng giá trị (A) hoặc test lại mức vừa phá (B) | [DOC tr.23; ngưỡng: ADD] |
| Mục tiêu extension có RR < 1 với dừng lỗ đã chọn | Bỏ mục tiêu đó; chốt ở mức kế tiếp đạt chuẩn, hoặc coi kèo chưa đạt chuẩn | [DOC tr.36] |
| Hai thang cho nhãn độ hồi khác nhau (ví dụ nông và sâu) | Dùng nhãn thận trọng (độ hồi sâu hơn) và nói rõ cả hai số | [ADD] |
| Thang chính chưa phá điểm cuối C1 nhưng thang chi tiết đã phá | Kèo thang chi tiết nằm trong một nhịp hồi lớn hơn: đúng hướng thang chính, nhưng chú ý cản của thang chính nằm trên đường tới mục tiêu | [ADD] |

## Khi tín hiệu mâu thuẫn

Ưu tiên từ cao xuống thấp: (1) Dow và EMA của hai khung xu hướng chính (bối cảnh + chính) → (2) khung vào → (3) độ hồi Fibo → (4) phân kỳ. Tài liệu nhấn mạnh "Dow là nền tảng", MA là nền tảng, còn phân kỳ/hội tụ chỉ là cảnh báo [DOC tr.36, 48]. Tầng cao hơn thắng tầng thấp hơn; xung đột ở tầng 1–2 thì `STAND_ASIDE`.

Giữa hai thang cấu trúc: thang chính nói phe nào đang chiếm ưu thế và C1 lớn nằm ở đâu; thang chi tiết cho điểm neo giao dịch. Kế hoạch lấy neo ở thang chi tiết nhưng không được ngược thang chính (khung chính đang giảm thì không mua dựa trên neo hướng lên của thang chi tiết). Nếu thang chính và EMA khung chính ngược nhau, hoặc khung bối cảnh ngược khung chính, thì đó là xung đột tầng 1: `STAND_ASIDE`.

## Định dạng báo cáo

Luôn trả lời theo khung dưới đây (mẫu đầy đủ và bản JSON ở `references/report-template.md`). Giữ nguyên thứ tự để người đọc và agent khác so sánh được giữa các lần.

```
# {MÃ} · nến đã đóng đến {thời điểm, múi giờ} · nguồn dữ liệu · thị trường spot hay bán khống · hồ sơ crypto, fx hay gold · khung {bối cảnh} + {chính} + {vào lệnh}
KẾT LUẬN: {BIAS} · {A|B|C|KHÔNG CÓ SETUP} · {CHỜ | CÓ KẾ HOẠCH | ĐỨNG NGOÀI}
1. Xu hướng chính hai khung: khung bối cảnh (trạng thái, EMA 89 dốc hay phẳng) + khung chính (giá so với EMA 34/89, EMA 89 dốc hay phẳng, khoảng cách tới EMA (ATR) và cờ quá xa, cấu trúc Dow ở hai thang) → đồng thuận / ngược nhau / chưa đồng thuận (đứng ngoài)
2. Khung vào: đồng thuận hay xung đột; cờ quá xa EMA
3. Độ hồi C2: x% (thang chính) và y% (thang chi tiết) → nông / sâu / rủi ro đảo chiều; nhãn dùng
4. Kịch bản: trạng thái CHƯA ĐỦ | ĐÃ KÍCH HOẠT | VÔ HIỆU, và thời điểm vào: nến khung nào đã kích hoạt (đóng cửa lúc nào) hoặc đang chờ nến nào ở mức giá nào
5. Kế hoạch: vào (ở giá đóng cửa của nến kích hoạt, giá mở cửa nến kế hoặc lệnh chờ trong vùng test), dừng lỗ (giá, % và ATR cách vào), TP1/TP2 (đã lọc RR ≥ 1 sau phí, nêu phí đã dùng; từ extension của chu kỳ chỉ khi đỉnh/đáy gần đã phá và chu kỳ đã tái diễn C1, kèm ba điểm neo của chu kỳ; chưa thì ghi "chưa kéo extension" và lấy mục tiêu theo cản), RR, khối lượng nếu có thông số vốn
6. Cảnh báo: phân kỳ/hội tụ (còn hiệu lực hay đã thất bại; còn hiệu lực thì ghi là khả năng đảo chiều, chưa xác nhận), cấu trúc xả, sideway, cản nằm trên đường tới mục tiêu
7. Điều kiện vô hiệu: giá cụ thể hoặc sự kiện cụ thể
8. Giả định và giới hạn: tham số [ADD] đã dùng, dữ liệu thiếu, "không phải lời khuyên đầu tư"
HÌNH: {PNG khung chính} · {PNG khung vào lệnh} · {PNG khung bối cảnh}  (hoặc "chưa vẽ được hình: lý do" kèm mô tả mũi tên bằng chữ)
```

## Hình minh họa (kèm mọi nhận định có dữ liệu nến)

**Vì sao:** một đoạn chữ dài khó cho người đọc thấy giá đang ở đâu, mốc nào quan trọng và kịch bản đi từ đâu tới đâu. Một hình có nến, EMA 34/89, các mức giá và mũi tên kịch bản cho họ đối chiếu ngay với biểu đồ của mình. Hình là một phần của nhận định, không phải đồ trang trí: mọi con số trên hình lấy từ kết quả `analyze` và dữ liệu nến, không tự đặt.

**Khi nào:** mọi câu trả lời có nhận định về một mã mà có nến, **kể cả câu hỏi hẹp** như xu hướng, nên mua hay bán, nhịp hồi, điểm vào, mục tiêu, lệnh đang giữ. Người dùng bộ skill nói chỉ đọc chữ thì rất khó hiểu (24/12/2026). Không cần khi chỉ tính khối lượng, hỏi khái niệm hay thống kê, hỏi việc nằm ngoài phạm vi, hoặc người dùng bảo không cần hình. Chỉ có ảnh hay số rời thì tải nến của mã đó rồi vẽ; không tải được thì nói rõ vì sao chưa có hình.

Câu hỏi hẹp thì chỉ vẽ hình cần xem, chọn bằng `--only` (vàng: `analyze_gold.py --render` vẽ đủ bộ):

| Người dùng hỏi | `--only` | Hình |
|---|---|---|
| xu hướng, nên mua hay bán, lệnh đang giữ | bỏ trống | cả ba khung |
| đỉnh đáy, C1/C2, độ hồi, phân kỳ, phá cản và test lại (B) | `primary` | khung chính |
| điểm vào ở vùng EMA (A) | `primary,entry` | khung chính, khung vào lệnh |
| mục tiêu, Fibo extension, chu kỳ | `primary,context` | khung chính, khung bối cảnh |
| TPS, đường xu hướng 15m | `entry` | hình của `scan_tps.py --pairs CẶP --render`; không có kế hoạch TPS thì khung vào lệnh |

**Cách làm** (cần Python 3 và matplotlib; Python đang dùng thiếu thư viện thì `render_chart.py` tự chuyển sang Python khai trong `chart-playbook/python-ve-hinh.txt`, biến `CHART_PYTHON` hoặc `.venv` của kho gốc; không có nữa thì cài vào môi trường ảo nếu được phép, đừng đụng Python hệ thống):
1. Chạy `analyze --json` với đúng thị trường của người dùng (spot hay margin) và lưu ra tệp.
2. `python scripts/render_chart.py auto --analysis a.json --dir THU_MUC_CSV --headline "<đúng dòng KẾT LUẬN>"` (hoặc từng tệp: `--primary KHUNG_CHINH.csv [--entry-frame KHUNG_VAO_LENH.csv] [--context KHUNG_BOI_CANH.csv]`) vẽ tối đa ba hình PNG: khung chính, khung vào lệnh, khung bối cảnh (crypto và vàng: h4, h1, d1; FX: h1, m15, h4). `--headline` để dòng tiêu đề trên hình trùng với văn bản. Dùng cùng các tệp CSV đã đưa vào `analyze` (chỉ số điểm xoay trong JSON tính theo đúng các tệp đó). Tên tệp có dạng `MÃ_THỜIĐIỂM_KHUNG.png` (ví dụ `USDJPY_20261217-1000_15m.png`); vào lệnh ngay trên khung chính thì hình vào lệnh có thêm đuôi `_vao-lenh`.
3. Mở hình xem lại nếu đọc được ảnh: chữ không chồng nhau, số trên hình khớp báo cáo. Không khớp thì sửa trước khi gửi.
4. Gửi hoặc hiển thị hình cho người dùng và nêu đường dẫn tệp. Mỗi hình kèm một câu nói nhìn vào đâu; phần chữ viết ngắn lại, đừng chép lại mọi con số đã có trên hình. Mọi hình vào một thư mục chung `nhận định/` trong thư mục làm việc, mỗi mã một thư mục con (ví dụ `nhận định/GBPUSD/`): đó là mặc định khi không truyền `--out`, nên cứ để mặc định và chỉ lưu nơi khác khi người dùng yêu cầu. Từ 1.9.2 thư mục mặc định chỉ giữ bộ hình mới nhất của mỗi mã: vẽ nhận định mới cho cùng mã thì hình của nhận định trước bị xóa, để thư mục không tăng mãi (`--keep N` giữ N bộ, `--keep 0` không dọn, `render_chart.py prune` dọn các bộ cũ đã có). Muốn giữ một hình cũ thì đổi tên tệp hoặc lưu bằng `--out` (hai trường hợp đó không bị dọn). Đừng tạo thư mục riêng cho từng cặp ở gốc (kiểu `nhan-dinh-gbpusd`): nhiều cặp sẽ làm rối thư mục. CSV và a.json là tệp tạm: để trong thư mục tạm, hoặc `nhận định/<MÃ>/du_lieu/` nếu cần giữ. Hình là tệp riêng do bộ skill vẽ từ dữ liệu; không vẽ hay sửa gì lên biểu đồ đang mở của người dùng.
5. Không vẽ được (không có Python, không cài được matplotlib, thiếu nến): nói thẳng "chưa vẽ được hình" và mô tả mũi tên bằng chữ: giá đi từ ... tới ... nếu ..., kèm điều kiện kích hoạt và vô hiệu.

**Hình có gì:**
- *Khung chính:* nến, EMA 34/89, C1/C2 (P0 → P1 → P2), đường P1 (mức phá) và P2 (vô hiệu, kèm dừng lỗ), vùng test lại, mục tiêu extension của chu kỳ kèm RR chỉ khi đã phá P1 và chu kỳ đã tái diễn C1 (mức RR < 1 ghi "loại"; chưa thì không có mức nào và mũi tên 2 ghi đang chờ gì), hai mũi tên kịch bản (1 = hồi rồi vào lại, 2 = phá rồi test lại), MACD, khối lượng. Bias đứng ngoài thì hình ghi lý do; riêng khi giá nằm giữa hai EMA có thêm hai mũi tên điều kiện (đóng cửa trên EMA cao thì xét mua, dưới EMA thấp thì xét bán nếu bán khống được).
- *Khung vào lệnh:* trạng thái setup A; khi `TRIGGER` thì dừng lỗ sát và rộng, RR tới các cản gần và tới điểm cuối C1, kết luận đạt hay không đạt chuẩn.
- *Khung bối cảnh:* điểm neo chu kỳ P0 → P1 → P2 và các mức extension (mức đã chạm ghi "đã đạt"; mức quá xa chỉ ghi trong thẻ); chu kỳ chưa tái diễn C1 thì ghi đang chờ gì. Khi chu kỳ mới có P0 thì vẽ thêm nhịp đi lớn kèm phần trăm; không xác định được chu kỳ thì vẽ nhịp đi lớn và mức vừa thủng hoặc còn giữ. Kèm cụm đáy (đỉnh) bị thử nhiều lần, thẻ thống kê, và dòng cho biết cùng hướng hay NGƯỢC hướng với khung chính (khung nhỏ hơn 1 ngày ghi ngày kèm giờ). Chân hình nêu hồ sơ FX và bộ khung nếu dùng hồ sơ FX, và cảnh báo màu cam khi khung truyền vào khác bộ khung của hồ sơ.

**Cách đọc và giới hạn:** mũi tên là kịch bản có điều kiện, không phải dự báo; trục thời gian của mũi tên chỉ để dễ nhìn. RR trên hình tính với dừng lỗ rộng của kế hoạch và đã trừ phí ghi ở đầu hình. Ví dụ vào của kịch bản 1 lấy ở EMA gần giá nhất của khung vào; EMA sẽ dịch chuyển nên tính lại khi giá vào thực tế khác. Mục tiêu cách giá hơn 20 ATR bị ẩn khỏi hình và ghi "[ngoài khung hình]" trong thẻ. Hình ghi nguồn dữ liệu (mặc định Binance với crypto, Yahoo Finance với FX, "chỉ số Binance XAUUSDT" với vàng tải bằng `fetch_gold.py`; dữ liệu từ nơi khác như broker hay TradingView thì truyền `--exchange "tên nguồn"` để không ghi sai). Dữ liệu không có khối lượng (FX, vàng): ô khối lượng ghi chú thay vì vẽ cột. Hồ sơ FX, hồ sơ vàng hoặc tham số bị ghi đè (`--flat-atr`, `--flat-pct`, `--cap-pct`) được nêu ở chân hình, để không ai nhầm với kết quả của hồ sơ crypto mặc định. Chỉ có nhãn tiếng Việt. Đừng thêm số, mức giá hay mũi tên không có trong kết quả phân tích; muốn thêm thì tính bằng `analyze` hoặc `chart_calc.py` trước.

## Nguyên tắc ứng xử và lý do

- **Viết kịch bản có điều kiện ("nếu… thì…"), không khẳng định chắc chắn.** Tài liệu tự coi mọi thứ là xác suất [DOC tr.73] và không có thống kê; nói chắc là nói quá.
- **"Đứng ngoài" là một kết quả hợp lệ.** Hệ thống được thiết kế để bỏ qua nhiều thời điểm (sideway, giá giữa hai EMA, khung ngược nhau) [DOC tr.23, 37, 42]. Ép ra một lệnh là làm trái ý tưởng gốc.
- **Luôn có dừng lỗ và điều kiện vô hiệu trước điểm vào.** Không có thì kế hoạch chưa hoàn chỉnh [DOC tr.36–37].
- **Không đặt lệnh, không nhập tiền, không hứa lợi nhuận.** Bạn lập kế hoạch để người dùng tự quyết.
- **Không nói bộ skill, một setup hay một mức Fibo có lợi thế.** Đã có backtest cơ học (`references/backtest-summary.md`): chưa thấy lợi thế (FX lỗ, crypto lãi nhờ lệnh bán trong một giai đoạn giảm mạnh, không hơn vào ngẫu nhiên một cách rõ ràng). Nói đúng mức bằng chứng: đây là cách đọc biểu đồ có kỷ luật, hiệu quả giao dịch chưa được chứng minh.
- **Không dùng Fibo extension để bắt đảo chiều; không bình quân giá xuống; không giao cắt EMA làm tín hiệu** [DOC tr.18, 29, 51–54].
- **Không all-in.** Tài liệu có một câu khuyên all-in (tr.39) mâu thuẫn với chính kế hoạch vốn (tr.57–59); bộ skill theo kế hoạch vốn.
- **Tách rõ [DOC] và [ADD].** Khi dùng tham số [ADD], nêu giá trị đã chọn để người dùng chỉnh được.
- **Không dùng hậu kiến.** Khi phân tích một biểu đồ lịch sử, chỉ dùng các nến đến thời điểm cần đọc; các ví dụ trong tài liệu đều là nhìn lại sau khi biết kết quả.
- **Dữ liệu thiếu thì hỏi hoặc nêu rõ giới hạn**, đừng bịa số.
- **Chỉ dùng nến đã đóng và không đụng vào biểu đồ của người dùng** (đổi mã, khung, chỉ báo, lưu layout) khi chưa được phép; lấy dữ liệu từ nguồn công khai hoặc CSV rồi nói rõ nguồn.
- **Con số hiệu chỉnh từ một mẫu hẹp vẫn là [ADD].** Ngưỡng "quá xa EMA" lấy từ BTC/ETH trong một giai đoạn; nói rõ khi dùng, và hiệu chỉnh lại khi đổi mã hoặc giai đoạn.
- **Vàng XAUUSD cũng là phần mở rộng [ADD].** Nói rõ: giá chỉ số của Binance chứ không phải giá sàn (lệch vài USD), hồ sơ gold đo trên một năm dữ liệu và chưa backtest, phí là giả định, swap qua đêm và trượt giá không tính, tin tức và lãi suất nằm ngoài phạm vi. Nhắc lot tối thiểu và mức lỗ cố định.
- **FX là phần mở rộng [ADD], không phải của tài liệu gốc.** Khi viết nhận định FX nói rõ: hồ sơ đã dùng; dữ liệu Yahoo dựng lại (không khối lượng, lệch vài pip giữa các nguồn); hiệu chỉnh trong mẫu 23 tháng, chưa kiểm chứng ngoài mẫu. Nhắc kỷ luật vốn khi có đòn bẩy: mức lỗ cố định, dừng lỗ đặt sẵn, không tăng đòn bẩy để vào lệnh to hơn [DOC tr.72–73, 76]. Tin tức, chính sách ngân hàng trung ương, can thiệp tỷ giá và swap ghi [NGOÀI PHẠM VI]; spread thì nêu số đã trừ (mặc định 2 pip là giả định).

## Tệp đi kèm (đọc khi cần)

- `references/rules-spec.yaml`: toàn bộ tham số, mỗi tham số gắn nguồn [DOC]/[ADD]. Đọc khi cần số cụ thể hoặc muốn lập trình hóa.
- `references/entry-timing.md`: **thời điểm vào lệnh**: thẻ nhớ bốn câu hỏi, khi nào vào, chờ hoặc bỏ qua, kèm 12 ví dụ có hình trong `references/examples/` (ảnh chụp MT4 và TradingView do người dùng cung cấp; minh họa sau khi biết kết quả, không phải bằng chứng). Đọc khi người dùng hỏi "vào lúc nào", "đã vào được chưa", "lỡ kèo", "thủng giả".
- `references/backtest-summary.md`: kết quả backtest cơ học (18 và 21/12/2026): chưa thấy lợi thế. Đọc trước khi nói về hiệu quả của bộ skill.
- `references/report-template.md`: mẫu báo cáo đầy đủ và schema JSON.
- `references/glossary.md`: thuật ngữ Việt-Anh.
- `references/source-map.md`: quy tắc nào lấy từ trang nào, mâu thuẫn trong tài liệu và cách xử lý, hình minh họa nào chứng minh điều gì.
- `references/validation-protocol.md`: cách kiểm chứng trước khi dùng tiền thật, mẫu nhật ký.
- `references/worked-examples.md`: các ví dụ có số liệu lấy từ biểu đồ trong tài liệu và từ dữ liệu thật (BTCUSDT, LINKUSDT, USDJPY), dùng làm mẫu và để tự kiểm tra.
- `references/fx-profile.md`: **hồ sơ FX** (đọc trước khi viết nhận định về cặp tiền): khác gì crypto, số đo hiệu chỉnh trên 9 cặp tiền và 6 mã crypto, cách đổi ra lot và kiểm ký quỹ, dữ liệu Yahoo, giới hạn.
- `scripts/chart_calc.py`: tính EMA, MACD, ATR, điểm xoay hai thang, C1/C2 theo hướng xu thế, độ hồi, mức extension, lọc mục tiêu theo RR, khối lượng, kỳ vọng, và lệnh `analyze` chạy trọn quy trình với hồ sơ tham số crypto, fx hoặc gold (tự nhận theo tên mã), và lot XAUUSD. Chạy `python scripts/chart_calc.py selftest` để tự kiểm tra bằng số liệu của tài liệu và dữ liệu thật đã lưu (BTCUSDT, USDJPY).
- `scripts/fetch_klines.py`: tải nến công khai từ Binance (chỉ đọc, không khóa API) về CSV: `SYMBOL --out-dir THU_MUC` ghi bộ khung crypto `d1.csv`, `h4.csv`, `h1.csv`; hoặc một khung `SYMBOL 4h --out h4.csv`; `--until` để tái tạo dữ liệu đúng thời điểm, tránh hậu kiến.
- `scripts/fetch_fx.py`: tải nến 1h và 15m công khai của cặp tiền từ Yahoo Finance (chỉ đọc, không khóa API) rồi dựng 4h theo ngày FX mở 17:00 giờ New York, mặc định ghi `m15.csv`, `h1.csv`, `h4.csv` (bộ khung FX; `--frames` chọn khung khác, kể cả `d1`); `--until` để tái tạo dữ liệu đúng thời điểm (nến 15m chỉ có 60 ngày gần nhất). `python scripts/fetch_fx.py selftest` kiểm tra không cần mạng.
- `scripts/fetch_gold.py`: tải nến XAUUSD (giá chỉ số XAUUSDT của Binance, chỉ đọc, không khóa API), bỏ giờ vàng nghỉ, ghi `h1.csv`, `h4.csv`, `d1.csv` (`--frames m15,h1,h4` cho bộ khung FX) kèm cột `source`; `--until` cắt đúng thời điểm; `selftest` không cần mạng.
- `scripts/analyze_gold.py`: **một lệnh cho vàng** (tải, phân tích, xếp nhóm, lot, hình kế hoạch và ba hình khung với `--render`); `selftest` không cần mạng (cần matplotlib để kiểm phần vẽ).
- `scripts/calibrate_extended.py`: đo phân bố khoảng cách giá tới EMA (theo ATR) trên CSV của bạn để hiệu chỉnh lại hai ngưỡng "quá xa EMA".
- `scripts/calibrate_flat.py`: đo ngưỡng "EMA 89 phẳng" theo phần trăm và theo ATR trên CSV của bạn (tỷ lệ UP, DOWN, UNCLEAR) để chọn mốc cho một loại tài sản mới. `python scripts/calibrate_flat.py selftest` tự kiểm tra.
- `scripts/render_chart.py`: vẽ ba hình PNG minh họa từ kết quả `analyze --json` và các CSV nến (xem mục Hình minh họa); lệnh `plan` vẽ hình kế hoạch từ `ke-hoach.json` do `scan_fx.py` ghi; cần matplotlib; mặc định lưu vào `nhận định/<MÃ>/` và chỉ giữ bộ hình mới nhất của mã (`--keep N` giữ nhiều bộ hơn; lệnh `prune` dọn các bộ cũ đã có, không cần matplotlib). `python scripts/render_chart.py selftest` vẽ thử 12 hình từ dữ liệu BTCUSDT (margin, spot, vào lệnh ngay trên H4) và USDJPY (FX) đã lưu.
- `scripts/scan_fx.py`: **rà soát nhiều cặp FX và vàng** (24 cặp của người dùng và XAUUSD): tải nến bằng `fetch_fx.py` (vàng: `fetch_gold.py`), chạy `analyze` từng mã (`--risk` để kiểm lot tối thiểu của vàng), xếp loại và ghi `quet.md`, `quet.json`, `a.json`, `bao-cao.txt`, `ke-hoach.json` (cặp có thể vào lệnh); `--render` vẽ hình kế hoạch và ba hình khung, `--plan-only` chỉ hình kế hoạch; `list` in danh sách cặp; `selftest` không cần mạng. Dùng qua skill `chart-fx-scan`.
- `scripts/quet_ky_thuat.py` và `scripts/ky_thuat.py` (v1.15): khảo sát các cặp theo từng kỹ thuật (trendline, phá trendline, phá Down, Fibo hồi, Fibo mở rộng), tìm điểm vào không đòi đủ mọi yếu tố; `selftest` không cần mạng.
- `scripts/tps.py` và `scripts/scan_tps.py` (v1.10): **mẫu TPS (Thùng Phá Sảnh)** của người dùng. `tps.py` dò trên nến 15m đã đóng, lọc theo xu hướng 4h: `detect` (trạng thái, đường và điểm chạm, nến phá, hộp, mức Dow, dừng lỗ), `explain` (vì sao có hoặc không có TPS, lý do loại từng đường), `history` (đếm số lần TPS kích hoạt trong dữ liệu đã lưu, không nhìn trước), `selftest` (dữ liệu thật EUR/JPY, lật gương, không nhìn trước). `scan_tps.py` quét 24 cặp, xếp loại CÓ TPS, SẮP KÍCH HOẠT, THEO DÕI, KHÔNG VÀO ĐƯỢC, ĐÃ QUA, KHÔNG CÓ TPS và ghi `tps.md`, `tps.json`, `tps-ke-hoach.json`; `--render` vẽ hình `_tps.png`. Dùng qua `chart-setup-tps` (một cặp) và `chart-tps-scan` (cả danh sách); đường xu hướng: `chart-trendline`. Mọi ngưỡng là [ADD], chưa có thống kê.
- `evals/`: các tình huống kiểm tra việc agent có làm đúng quy trình không; `evals/btc-two-scale-structure-real-data/files/` chứa nến BTCUSDT thật đã lưu (H4, H1, D1 đến 15/12/2026) và `evals/usdjpy-fx-profile-real-data/files/` chứa nến USDJPY thật (H4, H1, M15 đến 17/12/2026 10:00 UTC+7, và D1), `evals/xauusd-gold-profile-real-data/files/` chứa nến XAUUSD thật (H4, H1, D1 đến 23/12/2026 09:00 UTC+7, giá chỉ số), dùng cho selftest.
