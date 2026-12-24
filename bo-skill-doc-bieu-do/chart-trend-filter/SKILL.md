---
name: chart-trend-filter
description: "Bộ lọc xu hướng từ trên xuống: EMA 34 và 89 đọc xu hướng chính từ hai khung (crypto 1d + 4h, FX 4h + 1h; hai khung ngược hướng thì đứng ngoài) kết hợp khung vào lệnh (crypto 1h hoặc 4h, FX 15m hoặc 1h); kết luận chỉ-mua, chỉ-bán hay đứng ngoài. Gồm quy tắc giá nằm giữa hai EMA, EMA đi ngang, ba lần dính dừng lỗ, không dùng giao cắt EMA làm tín hiệu, và bài quét nhanh chọn mã. Dùng khi người dùng hỏi 'nên mua hay bán', 'xu hướng 4h thế nào', 'xu hướng chính là gì', 'có vào lệnh ở khung nhỏ được không', 'EMA 89 nói gì', 'giá nằm giữa hai EMA thì sao', hoặc trước mọi setup vào lệnh. EN: EMA 34/89 trend filter that reads the main trend from two frames (crypto 1d + 4h, FX 4h + 1h), with entry-frame agreement and stand-aside rules."
metadata:
  version: "1.12.4"
  language: "vi, kèm tóm tắt EN"
  source: "Jesse Livermore Fibo.pdf, Bài 2, 4, 5 (tr.23-31, 36-42); ngưỡng quá xa EMA và hồ sơ FX: ADD"
---

# Bộ lọc xu hướng EMA 34/89 đa khung

> **EN TL;DR.** The main trend is read from two frames: a context frame and a primary frame (crypto: 1d + 4h; FX: 4h + 1h). If one is UP and the other DOWN, stand aside; if the context frame is UNCLEAR, keep the primary frame's verdict but say only one frame confirms it. On each frame compute EMA 34 and EMA 89 of closes. Price above both with a rising EMA 89 = UP (look for longs only). Below both with a falling EMA 89 = DOWN (no longs; shorts only where allowed). Price between the two EMAs or a flat EMA 89 = UNCLEAR (stand aside). "Flat" is measured as under 1% of price over 20 bars for crypto, and under 0.65 ATR over 20 bars for FX (a percentage threshold calls 97-100% of H4 bars on major currency pairs flat, so the filter would always stand aside; see `chart-playbook/references/fx-profile.md`). The entry frame (crypto: 1h, or 4h itself; FX: 15m, or 1h itself) must sit on the same side of its own EMA 34/89; if not, wait for a candle to close back on the trend side. Never use an EMA 34/89 crossover as a signal, because it lags. Output one of LONG_ONLY, SHORT_ONLY, STAND_ASIDE. Also report how far price is from each EMA in ATR units: beyond 6 ATR from EMA 89 or 4 ATR from EMA 34 the price is stretched, so do not chase; wait for a pullback to the value zone or a retest.

**Nhãn nguồn:** [DOC tr.N] tài liệu gốc · [BASE] kiến thức nền · [ADD] bổ sung của người soạn (cần hiệu chỉnh).

## Vì sao lọc trước, vào lệnh sau

Tài liệu đặt "không đánh ngược EMA 34 và 89 trên H4" làm quy tắc số 1 [DOC tr.40]. EMA là "cản động": giá dưới EMA thể hiện xu thế giảm nên không canh mua, giá trên EMA thể hiện xu thế tăng nên canh mua [DOC tr.23]. Việc của skill này là biến câu đó thành một quyết định rõ ràng *trước* khi nghĩ tới điểm vào, để mọi setup chỉ chạy khi hướng đã được cho phép.

## Quy tắc tính

- EMA 34 và EMA 89, giá `close` [DOC tr.25–27]. Dùng EMA vì SMA chậm hơn nữa [DOC tr.25]. Lý do chọn 34/89 (số Fibonacci, số sóng Elliott) mang tính biểu tượng; tài liệu không so sánh với 20/50/100/200, nên cần kiểm chứng [DOC tr.25, 68].
- **Bộ khung theo loại tài sản** [ADD, theo cách đọc biểu đồ của người dùng bộ skill]: **crypto** khung bối cảnh 1d, khung chính 4h, khung vào lệnh 1h (hoặc ngay trên 4h); **FX** khung bối cảnh 4h, khung chính 1h, khung vào lệnh 15m (hoặc ngay trên 1h). Tài liệu gốc chỉ có H4 làm khung lọc và H1/M15 để vào lệnh; EMA 34/89 chạy được ở H1–H4–D1, tốt nhất ở H4 [DOC tr.26, 30, 40]. Các bảng và ví dụ dưới đây viết cho khung chính của crypto (4h); với FX đọc cùng quy tắc trên khung 1h.
- Cần khoảng 200 nến mỗi khung để EMA 89 ổn định [ADD]. Dải EMA 34 theo close/high/low (ba đường) được nhắc nhưng chưa giảng chi tiết [DOC tr.32]; coi là tùy chọn.

## Trạng thái của một khung (áp dụng cho khung chính và khung bối cảnh)

| Trạng thái | Điều kiện | Nguồn |
|---|---|---|
| `UP` | giá đóng cửa trên cả EMA 34 và EMA 89, và EMA 89 dốc lên (không phẳng) | [DOC tr.23, 37] + độ dốc [ADD] |
| `DOWN` | giá đóng cửa dưới cả hai, và EMA 89 dốc xuống (không phẳng) | [DOC tr.23, 37] + độ dốc [ADD] |
| `UNCLEAR` | giá nằm giữa hai EMA, hoặc EMA 89 phẳng (script đo bằng độ dốc, xem dưới), hoặc giá cắt qua lại EMA liên tục (script chỉ đếm số lần đổi phía và báo như một cảnh báo, không tự đổi trạng thái; xem dưới) | [DOC tr.23, 37] |

"EMA phẳng" có hai cách đo, chọn theo **hồ sơ tham số** (crypto, FX hay vàng; `analyze` tự nhận theo tên mã, hoặc `--asset-class`) [ADD]:

- **Hồ sơ crypto (mặc định):** phẳng khi `|EMA89[t] − EMA89[t−20]| / EMA89[t] < 1%` trên H4; dốc lên/xuống khi vượt ngưỡng đó theo chiều tương ứng.
- **Hồ sơ FX:** phẳng khi `|EMA89[t] − EMA89[t−20]| < 0.65 × ATR(14)` của chính khung đó. Cặp tiền chỉ di chuyển vài chục pip mỗi ngày nên hiếm khi đổi quá 1% giá trong 20 nến: đo trên 9 cặp tiền chính (15/01/2025 đến 17/12/2026), mốc 1% coi 97–100% nến H4 là "phẳng" (và 100% nến H1, M15), tức bộ lọc luôn bảo đứng ngoài; mốc 0.65 ATR cho tỷ lệ đứng ngoài 52% ở H4, 51% ở H1 và 51% ở M15 (59 ngày gần nhất), gần 51% của crypto H4 dưới mốc 1%, nên một mốc dùng được cho cả ba khung của bộ khung FX. Đo bằng ATR thì crypto và FX có độ dốc trung vị giống nhau (khoảng 0.9 ATR/20 nến). Số đo, bảng từng cặp và cách tái hiệu chỉnh: `chart-playbook/references/fx-profile.md`, `chart-playbook/scripts/calibrate_flat.py`.
- **Hồ sơ gold (vàng XAUUSD, từ 1.11):** cùng cách đo ATR với FX (0.65 ATR/20 nến) trên bộ khung 1d + 4h, vào 1h; trên giá chỉ số một năm, 0.65 ATR cho UNCLEAR 52% ở H4 còn mốc 1% cho 68% (H1 88%). Số đo: `chart-playbook/references/fx-profile.md` mục 10.

Cả hai là tham số khởi điểm [ADD]; hiệu chỉnh theo mã và ghi lại cách đo cùng giá trị đã dùng. Với bạc, chỉ số hay cổ phiếu (chưa hiệu chỉnh) chạy `calibrate_flat.py` trước rồi mới tin kết luận "đứng ngoài".

Giá giữa hai EMA: tài liệu trả lời "chờ lao lên trên EMA 89" cho trường hợp giá nằm giữa [DOC tr.37]. Tổng quát hóa [ADD]: chờ nến khung chính đóng cửa vượt lên trên **cả hai** EMA (đường cao hơn mới là ngưỡng), hoặc dưới cả hai nếu bán khống.

**Giá cắt qua lại EMA (v1.7).** Tài liệu coi giá đảo lên xuống quanh EMA là đi ngang, nơi cách vào lệnh theo EMA "chết sặc tiết" [DOC tr.25]. Phép đo tự động cho `UNCLEAR` chỉ là độ dốc EMA 89 (hai cách đo ở trên). Từ 1.7 `analyze` đếm thêm số lần giá đổi phía so với hai EMA (trên cả hai, dưới cả hai, hoặc giữa) trong 13 nến đóng cửa cuối của từng khung, ghi trường `side_flips` trong JSON và một dòng cảnh báo ở khung chính và khung vào khi có từ 3 lần trở lên. Đây chỉ là thông tin, **không đổi `BIAS`** [ADD; cùng ngưỡng 3 với hình khung vào lệnh]. Thấy cờ này thì đọc là giá đang đi ngang quanh EMA và cân nhắc đứng ngoài. Chưa đo xem cờ này có dự báo được kết quả hay không.

## Xu hướng chính từ hai khung (bối cảnh + chính) [ADD]

Người dùng bộ skill đọc xu hướng chính trên **hai khung**: crypto 1d và 4h, FX 4h và 1h. Mỗi khung có trạng thái `UP` / `DOWN` / `UNCLEAR` tính bằng đúng một quy tắc ở trên. Tài liệu gốc không có quy tắc cho khung lớn hơn khung lọc, nên cách ghép dưới đây là bổ sung:

| Khung bối cảnh | Khung chính | Xu hướng chính | BIAS |
|---|---|---|---|
| `UP` | `UP` | đồng thuận tăng | `LONG_ONLY` |
| `DOWN` | `DOWN` | đồng thuận giảm | `SHORT_ONLY` nếu được bán khống, spot thì `STAND_ASIDE` |
| `UP` hoặc `DOWN` | hướng ngược lại | **ngược nhau** | `STAND_ASIDE` (xung đột tầng 1) |
| `UNCLEAR` | `UP` hoặc `DOWN` | mới một khung xác nhận | theo khung chính, kèm ghi chú thận trọng |
| bất kỳ | `UNCLEAR` | chưa rõ | `STAND_ASIDE` |
| không có khung bối cảnh | `UP` hoặc `DOWN` | chỉ một khung (có cờ nhắc) | theo khung chính |

**Vì sao ngược hướng thì đứng ngoài:** một nhịp hồi ở khung chính đi ngược khung lớn hơn là lệnh ngược xu thế của khung lớn; tài liệu coi đánh ngược xu thế là nguồn thua lỗ chính [DOC tr.40], và quy tắc đó áp dụng cho khung nào cũng vậy. Khung bối cảnh `UNCLEAR` không bị coi là ngược vì chưa có hướng để ngược, nhưng xu hướng chính mới có một khung xác nhận nên phải ghi rõ và đọc thận trọng hơn (đang ở đầu một xu hướng mới, hay chỉ là nhịp trong sideway lớn). `analyze` in một dòng "xu hướng chính (bối cảnh + chính)", ghi `bias.trend_frames` trong JSON, và có `--context-warn-only` để chỉ cảnh báo thay vì đứng ngoài (cách của v1.3).

## Khung vào lệnh (crypto: 1h hoặc 4h · FX: 15m hoặc 1h)

Áp dụng "quy tắc song song": cũng không đánh ngược EMA 34/89 của khung vào lệnh [DOC tr.40].
- Khung chính `UP` và khung vào **trên** cả hai EMA → đồng thuận, được tìm điểm vào bằng Dow/trendline/hành vi giá hoặc setup A, B.
- Khung chính `UP` nhưng khung vào **dưới** EMA → đứng ngoài; chờ nến khung vào đóng cửa trên cả EMA 34 và 89 rồi mới vào [DOC tr.40].
- Khung chính `DOWN` mà khung vào trên EMA → vẫn đứng ngoài (mua sẽ là ngược xu thế) [DOC tr.40].
- **Vào lệnh ngay trên khung chính** (crypto 4h, FX 1h) [ADD]: không có khung nhỏ hơn để chờ, nên chờ chính nến khung chính đóng cửa lại trên cả hai EMA sau nhịp hồi. Trong lúc giá còn giữa hai EMA, khung chính `UNCLEAR` nên BIAS là `STAND_ASIDE`; BIAS có hướng trở lại khi nến đó đóng cửa và EMA 89 vẫn dốc đủ. Dừng lỗ xa hơn so với vào ở khung nhỏ, nên khối lượng nhỏ hơn.

## Kết luận `BIAS`

- `LONG_ONLY`: khung chính `UP` và khung bối cảnh không ngược hướng (xem bảng trên). Khung vào xét tiếp như trên.
- `SHORT_ONLY`: khung chính `DOWN` **và** thị trường cho bán khống **và** khung bối cảnh không ngược hướng. Mọi setup làm gương [DOC tr.23, 25].
- `STAND_ASIDE`: khung chính `UNCLEAR`, hoặc khung chính `DOWN` ở thị trường spot, hoặc hai khung ngược nhau. Ở spot, ghi thêm "theo dõi dấu hiệu gom" (`chart-divergence-accumulation`) thay vì tìm lệnh mua [DOC tr.61].

## Quy tắc đứng ngoài thêm

- Đã dính **dừng lỗ 3 lần liên tiếp** trên một mã (hoặc thua 2–3 lệnh liên tiếp trên một altcoin) → coi là sideway, nghỉ và quan sát [DOC tr.25, 42, 57].
- **Không dùng giao cắt EMA 34 cắt EMA 89 làm tín hiệu đảo chiều**: khi hai đường cắt nhau thì giá đã chạy rất xa; đây là lối đánh "đu đỉnh, bán đáy" mà giảng viên bác bỏ [DOC tr.29].
- Không mua khi giá đang nằm dưới EMA chỉ vì kỳ vọng giá sẽ lên lại [DOC tr.37].

## Quá xa EMA: không đuổi theo

Tài liệu nói giá cách xa MA thì sẽ quay lại [DOC tr.23] nhưng không đưa con số. Bộ skill đo khoảng cách bằng ATR(14) của chính khung đó để so được giữa các mã và khung:

- `d34 = (close − EMA34) / ATR`, `d89 = (close − EMA89) / ATR`.
- **Quá xa** khi `|d89| > 6` hoặc `|d34| > 4` [ADD].
- **Hiệu chỉnh ngày 15/12/2026:** trên BTC và ETH ở H1, H4, D1 (khoảng 900 nến mỗi khung), `|d89| > 6` xảy ra ở khoảng 2–9% số nến và `|d34| > 4` ở khoảng 3–5%, tức cờ chỉ bật ở một thiểu số nhỏ nến. **Đo thêm ngày 17/12/2026** trên 9 cặp tiền chính (15/01/2025 đến 17/12/2026): cờ bật ở 1.4–6.1% số nến H4 với EMA 89 và 0.9–4.3% với EMA 34 (D1: 0.7–6.8% và 0–4.3%; H1: 0.7–10.0% và 0.3–6.0%), cùng cỡ crypto cùng giai đoạn, nên hai ngưỡng dùng nguyên cho FX. **Đo lại ngày 18/12/2026 trên ba khung của bộ khung FX** (9 cặp, gộp): cờ (EMA 89 hoặc EMA 34) bật ở 4.7% số nến H4, 6.1% số nến H1 và 8.9% số nến M15 (59 ngày gần nhất; từng cặp 0.1–16% với EMA 89), crypto cùng giai đoạn 3.4–3.8%: vẫn là thiểu số nến, giữ nguyên ngưỡng. Mẫu ngắn (H1 chỉ khoảng 38 ngày) và chủ yếu nằm trong một giai đoạn giảm mạnh, nên hiệu chỉnh lại bằng `chart-playbook/scripts/calibrate_extended.py` khi đổi mã hoặc giai đoạn.
- **Cách dùng:** cờ bật theo chiều xu thế (đang giảm mà giá đã nằm rất thấp dưới EMA) thì không vào đuổi ở giá thị trường; chờ giá hồi về vùng giá trị (setup A) hoặc test lại mức vừa phá (setup B). Với lệnh đang giữ theo xu thế, đây là lúc cân nhắc chốt một phần hoặc siết dừng lỗ, không phải lúc mua hay bán thêm. Cờ không đảo `BIAS`: nó chỉ nói *chưa phải lúc vào*.
- **Ví dụ (BTCUSDT, 15/12/2026):** H1 giá 44.458, thấp hơn EMA 34 là 4,1 ATR và EMA 89 là 5,5 ATR → cờ bật (EMA 34 vượt ngưỡng 4). H4 giá 45.191, thấp hơn EMA 89 là 5,6 ATR → chưa quá ngưỡng 6. D1 giá thấp hơn EMA 89 là 6,2 ATR → cờ bật.

## Bài quét nhanh chọn mã

Bật H4, chỉ giữ EMA 89, duyệt danh sách altcoin: mã nằm trên EMA 89 là ứng viên; mã nằm dưới thì loại. Cách này cho biết ngay ai đang đánh ngược xu thế [DOC tr.28]. Sau đó mới đọc kỹ từng ứng viên.

## Đầu ra

**Luôn kèm hình khi có nến (1.12.4)**, kể cả khi người dùng chỉ hỏi xu hướng hay nên mua, bán hay đứng ngoài: chỉ đọc chữ thì họ thấy rất khó hiểu. Lưu kết quả `chart_calc.py analyze --dir THU_MUC --symbol X --market spot|margin --tz 7 --json` ra `a.json` (UTF-8), rồi chạy `python -B -I THU_MUC_SKILLS/chart-playbook/scripts/render_chart.py auto --analysis a.json --dir THU_MUC` (vàng: `analyze_gold.py --render`). Xem lại hình, gửi cho người dùng, mỗi hình một câu nói nhìn vào đâu. Chi tiết: `chart-playbook/SKILL.md`, mục Hình minh họa.

```
TREND_FILTER: khung chính 4h=UP (close 8420 > EMA34 8310 > EMA89 8105; EMA89 +2.1% / 20 nến = +1.4 ATR)
context_frame=1d: UP → xu hướng chính ĐỒNG THUẬN (1d UP + 4h UP)
entry_frame=1h: trên cả EMA 34 và 89 → đồng thuận
distance: 4h EMA34 +0.9 ATR, EMA89 +2.4 ATR → chưa quá xa (ngưỡng 4 / 6 ATR)
BIAS=LONG_ONLY
stand_aside_flags: không
assumptions: hồ sơ crypto, bộ khung 1d + 4h, vào lệnh 1h; ngưỡng phẳng 1% / 20 nến (hồ sơ FX: 0.65 ATR / 20 nến, bộ khung 4h + 1h, vào lệnh 15m) [ADD]; ngưỡng quá xa 6 ATR (EMA89) / 4 ATR (EMA34) [ADD]
```

## Ví dụ từ tài liệu

- EOSBTC (tr.41): H4 nằm trên EMA 34/89 → xu thế tăng; chuyển M15, chờ giá vượt lên trên EMA 34/89 mới mua, dừng lỗ ở khu vực mà giá nằm dưới EMA.
- BTCUSD (tr.42): H4 dưới EMA; M15 chỉ canh bán khống khi giá hồi lên chạm EMA rồi quay xuống. Chiều tăng làm gương.
- ETHBTC (tr.26): bám EMA 89 đi lên suốt mùa hè, mỗi lần chạm EMA 89 là một điểm bật.
- BTC H4 (tr.29): thủng xuống dưới EMA, ngoi lên không giữ được rồi rơi sâu.

## Hạn chế cần nói rõ

EMA luôn chậm hơn giá; bộ lọc này cắt bớt các lệnh ngược xu thế nhưng cũng làm vào muộn và dễ bị quật khi đi ngang. Tài liệu thừa nhận cách chơi vùng giá trị "chết" khi thị trường đi ngang [DOC tr.25] nhưng không cho số liệu tần suất. Hai ngưỡng quá xa EMA chỉ được hiệu chỉnh để cờ hiếm khi bật; chưa ai kiểm chứng rằng giá thật sự quay lại EMA sau khi vượt ngưỡng, nên coi cờ là lời nhắc thận trọng, không phải tín hiệu đảo chiều.

## Liên quan

`chart-dow-structure` (cấu trúc đi cùng EMA), `chart-setup-ema-value-zone`, `chart-setup-breakout-retest`, `chart-risk-plan`.
