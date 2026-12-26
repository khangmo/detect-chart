---
name: chart-divergence-accumulation
description: "Nhận diện phân kỳ/hội tụ MACD (12,26,9, tốt nhất ở H4) và cấu trúc gom hàng/xả hàng (đáy-đỉnh cao dần so với thấp dần) để làm đèn cảnh báo; kèm setup C: mua sau khi gom hàng đã xác nhận, hoặc bán sau khi xả hàng đã xác nhận với forex, vàng và hợp đồng (bản an toàn và bản sớm), cùng quy tắc không bình quân giá xuống. Dùng khi người dùng hỏi 'có phân kỳ không', 'hội tụ chưa', 'sắp đảo chiều chưa', 'đang gom hay đang xả', 'đáy chưa', 'có nên bắt đáy', 'cá mập gom hàng', 'nên giữ hay cắt', hoặc trước khi mua thêm hay giữ lệnh sau một đợt tăng dài. EN: MACD divergence/convergence and accumulation/distribution structure as warning lights, plus a confirmed-accumulation entry."
metadata:
  version: "1.12.4"
  language: "vi, kèm tóm tắt EN"
  source: "Jesse Livermore Fibo.pdf, Bài 3 và 6 (tr.32-36, 43-55, 61, 70)"
---

# Phân kỳ - hội tụ và nhận diện gom/xả hàng (kèm setup C)

> **EN TL;DR.** Bearish divergence: price makes a higher high but MACD (above zero) makes a lower high; bullish convergence is the mirror image below zero. Both are WARNING lights, best on H4, never triggers on their own: the course says they warn of a reversal (convergence on H4: the market turns up, p.33) but also that convergence does not guarantee a rise (p.36). Distribution = lower highs and lower lows after an advance, usually with divergence. Accumulation = convergence plus at least two higher lows and two higher highs after a decline; if the second low is lower than the first it is NOT accumulation. Setup C buys only after a resistance breaks (safe version also requires an H4 close above EMA 89; early version uses half size). Its mirror sells after distribution once a support breaks, only where shorting is possible. Never average down in a downtrend; cut when Dow breaks and wait for accumulation to re-enter.

**Nhãn nguồn:** [DOC tr.N] tài liệu gốc · [BASE] kiến thức nền · [ADD] bổ sung của người soạn.

## Vì sao dùng như đèn cảnh báo

Phân kỳ phản ánh người mua đã bớt hào hứng ở giá cao nhưng chưa chốt lời nên giá chưa giảm; nó là lời nhắc **đừng mua thêm dù giá đã phá cản theo Dow** [DOC tr.32]. Hội tụ là chiều ngược lại. Tài liệu nhấn mạnh hai điều: đây chỉ là cảnh báo ("hội tụ không có nghĩa giá sẽ tăng, vẫn lấy Dow và MA làm nền tảng") [DOC tr.36], và đường giá phản ánh trung thực nhất, nên chỉ cần phân kỳ/hội tụ đơn giản, không cần thêm chỉ báo [DOC tr.46, 50].

### Có báo đảo chiều không?

- **Tài liệu nói có** [DOC tr.33]: phân kỳ thường là cảnh báo thị trường đảo chiều; hội tụ dùng tốt trên H4 và khi đó thị trường đảo chiều tăng. Nhưng đang downtrend thì vẫn dùng MA xác định xu thế và đừng đánh ngược sóng; muốn bắt ngược sóng mới dựa vào hội tụ [DOC tr.33].
- **Tài liệu cũng tự giới hạn** [DOC tr.36]: hội tụ không có nghĩa giá sẽ tăng, vẫn lấy Dow và MA làm nền. WANBTC (tr.36) và kịch bản gom của BTC (tr.70) đều vỡ.
- **Cách đọc của bộ skill** [ADD]: gọi là **khả năng** đảo chiều, chưa phải đã đảo chiều. Chỉ coi là xác nhận khi cấu trúc đổi: sau hội tụ có đáy cao dần, đỉnh cao dần rồi phá một kháng cự [DOC tr.44–45, 50]; sau phân kỳ thì đỉnh và đáy thấp dần, phá hỗ trợ [DOC tr.43–44].
- **Khi được hỏi "giá sắp đảo chiều chưa"**, trả lời đủ ba ý: có hội tụ hoặc phân kỳ không và còn `STANDING` không; tài liệu coi đó là dấu hiệu đảo chiều; còn thiếu xác nhận nào, ở mức giá nào.

### Gặp phân kỳ hoặc hội tụ thì làm gì

| Bước | Phân kỳ (cảnh báo giảm) | Hội tụ (cảnh báo tăng) |
|---|---|---|
| 1. Thấy tín hiệu ở khung lớn (H4; crypto và vàng xem thêm D1) | chưa bán | chưa mua |
| 2. Ngừng vào theo hướng cũ | không mua mới, dù giá vừa phá theo Dow; lệnh mua đang lãi thì siết dừng lỗ hoặc chốt dần | không bán mới; lệnh bán đang lãi thì siết dừng lỗ hoặc chốt dần |
| 3. Xuống khung nhỏ hơn chờ một cú phá có nến đóng cửa | phá xuống: trendline, hỗ trợ hoặc theo Dow | phá lên: trendline, kháng cự hoặc theo Dow |
| 4. Chờ giá quay lại thử mức vừa phá rồi mới vào | bán theo setup C chiều bán (mục 4) | mua theo setup C (mục 4) |

- Ba loại phá khác nhau về độ sớm và độ chắc: xem `chart-playbook`, mục "Ba loại breakout". Phá trendline hay mức ngang một mình chưa đủ để vào: vẫn phải đạt đủ điều kiện của setup C.
- Tín hiệu đã `FAILED` (mục 1) thì bỏ cả trình tự.
- Trình tự này tham khảo video "Xác định dấu hiệu phân kì hội tụ và phương pháp giao dịch" của HEALER Financial (9/2021, đọc qua phụ đề tự động), đã gắn thêm quy tắc của bộ skill [ADD]. Chưa có thống kê.

## 1. Phân kỳ / hội tụ MACD

- MACD (12, 26, 9). Chính xác nhất ở **H4** [DOC tr.32, 33]. `analyze` báo phân kỳ/hội tụ ở cả khung chính và khung bối cảnh (thang chi tiết). Với crypto, H4 là khung chính nên tín hiệu nằm ở khối khung chính. Với FX, H4 là khung **bối cảnh** còn khung chính là H1: đọc phân kỳ ở khối H4 của báo cáo (tài liệu chỉ nói H4 chính xác nhất), còn phân kỳ ở H1 thì yếu hơn và chưa được kiểm chứng riêng cho FX [ADD].
- **Phân kỳ (giảm):** giá lập đỉnh mới nhưng MACD, khi nằm *trên* đường 0, không lập đỉnh mới [DOC tr.32, 34].
- **Hội tụ (tăng):** giá lập đáy mới thấp hơn nhưng MACD, khi nằm *dưới* đường 0, lập đáy cao hơn [DOC tr.33–34].
- Cột histogram cho tín hiệu nhanh hơn đường MACD [DOC tr.34]. Mặc định đo bằng đỉnh/đáy cột histogram gần mỗi điểm xoay giá; đo bằng đường MACD cũng được, nhưng giữ một cách [ADD].
- Thường dùng để định vị **sóng 3 và sóng 5** của Elliott: chu kỳ tăng thì phân kỳ, chu kỳ giảm thì hội tụ; sóng 2 và 4 xác định cách khác [DOC tr.33, 35].
- Không dùng phân kỳ "ẩn" và không thêm nhiều thứ khác [DOC tr.50].

**Cách phát hiện bằng dữ liệu** [ADD]: lấy hai điểm xoay giá cùng loại, đã xác nhận, liên tiếp (`chart-dow-structure`); so sánh giá và giá trị MACD tại hai điểm đó. Chỉ gọi là phân kỳ/hội tụ khi giá đi một hướng, MACD đi hướng ngược, và MACD nằm đúng phía so với đường 0. `chart-playbook/scripts/chart_calc.py` có hàm `find_divergences`.

**Còn hiệu lực hay đã thất bại** [ADD, theo cảnh báo của chính tài liệu ở tr.36, 48]: sau cặp điểm xoay đó, nếu giá đã lập đáy thấp hơn (hội tụ) hoặc đỉnh cao hơn (phân kỳ) thì tín hiệu `FAILED`: giá đã phủ nhận nó, không còn là đèn cảnh báo mà là một lần đã sai. Lệnh `analyze` chỉ báo các cặp có điểm xoay sau nằm trong 4 điểm xoay gần nhất của thang chi tiết (khung chính), kèm `STANDING` hoặc `FAILED`; cặp cũ hơn là lịch sử, không báo. Ví dụ: ở BTCUSDT H1, hội tụ giữa đáy 46.191 (8/12) và đáy 45.649 (11/12) đã `FAILED` vì sau đó giá lập đáy 45.055 rồi 44.358 (15/12); mua theo hội tụ đó là bắt dao rơi, đúng điều tài liệu cảnh báo.

## 2. Cấu trúc xả hàng (distribution)

Trên H1/H4 sau một đợt tăng: xuất hiện phân kỳ, rồi **các kháng cự sau thấp hơn kháng cự trước và các hỗ trợ sau thấp hơn hỗ trợ trước**; tài liệu diễn giải là cá mập bán từng phần [DOC tr.43–44]. Đỉnh sau thấp dần kèm MACD yếu là dấu hiệu "gom xong xả luôn" [DOC tr.50]. Về mặt giá, đây chính là xu thế giảm; điểm khác chỉ là nhận ra sớm hơn [DOC tr.52].

## 3. Cấu trúc gom hàng (accumulation)

Trên H1/H4 sau một chuỗi giảm: hội tụ, rồi **hỗ trợ sau cao hơn hỗ trợ trước và kháng cự sau cao hơn kháng cự trước**; cần **ít nhất 2 điểm** (2 đáy và 2 đỉnh) [DOC tr.44–45]. Nếu có hội tụ mà đáy sau vẫn thấp hơn đáy trước thì **không phải gom**, mua vào rất dễ lỗ [DOC tr.45]. Vẫn phải chờ **phá một cản** theo Dow; "đánh cho xu thế hold được" [DOC tr.45, 48, 50].

Chú ý: "cá/cá mập" là cách diễn giải của tài liệu, không có bằng chứng ai đang mua hay bán. Điều thực sự dùng được là mô tả cấu trúc giá ở trên.

## 4. Setup C: vào sau gom hàng (mua) hoặc xả hàng (bán) đã xác nhận

### Chiều mua: sau gom hàng đã xác nhận

| Điều kiện | Bản an toàn | Bản sớm |
|---|---|---|
| Hội tụ trên H1/H4 | có | có |
| ≥ 2 đáy cao dần và ≥ 2 đỉnh cao dần, đáy sau cao hơn đáy trước | có | có |
| Một nến đóng cửa vượt kháng cự gần nhất (phá cản) | có [DOC tr.48, 50] | có |
| H4 đóng cửa trên EMA 89 (đúng quy tắc không đánh ngược) | có [DOC tr.37, 40] | không |
| Khối lượng | chuẩn theo `chart-risk-plan` | nhỏ, tối đa khoảng 50% mức chuẩn [ADD] |

- **Dừng lỗ:** dưới đáy cao dần gần nhất. **Chốt lời:** kháng cự cũ, chia phần; chỉ sau khi giá phá đỉnh C1 mới dùng `chart-fib-extension`.
- Bản sớm là cách giảng viên đã làm với XRP vùng 71 (tr.45), tức bắt đảo chiều dựa trên hội tụ và dấu vết hỗ trợ/kháng cự [DOC tr.33, 45]. Rủi ro cao hơn, nên vào nhỏ.
- **Vô hiệu:** xuất hiện đáy mới thấp hơn đáy cao dần gần nhất; hoặc giá phá cản rồi đóng cửa lại dưới nó.
- Hội tụ vỡ là chuyện có thật: WANBTC (tr.36) và kịch bản "gom" của BTC tháng 6/2018 (tr.70) đều bị phá.

### Chiều bán: sau xả hàng đã xác nhận [ADD]

Ảnh gương của bảng trên, **chỉ dùng khi bán khống được** (forex, vàng, hợp đồng). Tài liệu gốc viết setup C cho mua spot; chiều bán do người soạn bổ sung, chưa backtest.

| Điều kiện | Bản an toàn | Bản sớm |
|---|---|---|
| Phân kỳ trên H1/H4 | có | có |
| ≥ 2 đỉnh thấp dần và ≥ 2 đáy thấp dần, đỉnh sau thấp hơn đỉnh trước | có | có |
| Một nến đóng cửa thủng hỗ trợ gần nhất | có | có |
| H4 đóng cửa dưới EMA 89 | có | không |
| Khối lượng | chuẩn theo `chart-risk-plan` | nhỏ, tối đa khoảng 50% mức chuẩn |

- **Dừng lỗ:** trên đỉnh thấp dần gần nhất. **Chốt lời:** hỗ trợ cũ, chia phần; chỉ sau khi giá phá đáy C1 mới dùng `chart-fib-extension`.
- **Vô hiệu:** xuất hiện đỉnh mới cao hơn đỉnh thấp dần gần nhất; hoặc giá thủng hỗ trợ rồi đóng cửa lại trên nó.
- Spot không bán khống: phân kỳ và cấu trúc xả chỉ dùng để ngừng mua, giữ hay cắt (mục 5).

## 5. Giữ, cắt, bình quân giá

- **Không bình quân giá xuống ở xu thế giảm.** Ví dụ vàng 1900 → 1500 "hỗ trợ mạnh, cả thiên hạ lao vào mua"; khi 1500 gãy, các lệnh dừng lỗ kích hoạt hàng loạt và giá rơi tới ≈1048; giảng viên mất hàng chục triệu đô vì bình quân giá [DOC tr.52–54].
- Đang giữ hàng mà Dow chuyển giảm (giá phá hỗ trợ): **cắt**, rồi chờ dấu hiệu gom mới vào lại [DOC tr.61].
- Bình quân giá *tăng* (ốp thêm khi phá cản) có thể, nhưng cần tâm lý vững và chịu dừng lỗ liên tục [DOC tr.55].
- Tin tức dùng cho hai việc: đẩy giá (thường là tin đồn) hoặc xả hàng ở cuối sóng (lúc đó thường có phân kỳ); tín hiệu kỹ thuật mới là căn cứ giữ hay xả [DOC tr.47].

## Đầu ra

**Luôn kèm hình khi có nến (1.12.4)**, kể cả khi người dùng chỉ hỏi có phân kỳ không, đang gom hay xả: chỉ đọc chữ thì họ thấy rất khó hiểu. Lưu kết quả `chart_calc.py analyze --dir THU_MUC --symbol X --market spot|margin --tz 7 --json` ra `a.json` (UTF-8), rồi chạy `python -B -I THU_MUC_SKILLS/chart-playbook/scripts/render_chart.py auto --analysis a.json --dir THU_MUC --only primary` (vàng: `analyze_gold.py --render`). Xem lại hình, gửi cho người dùng, mỗi hình một câu nói nhìn vào đâu. Chi tiết: `chart-playbook/SKILL.md`, mục Hình minh họa.

```
WARNINGS: bearish divergence on H4 (price HH 8420 > 8250; MACD hist 62 < 118, cả hai > 0) → khả năng đảo chiều giảm (tr.33), chưa xác nhận; không mua mới
STRUCTURE: distribution? có — kháng cự 8420 > 8310 > 8190, hỗ trợ 8040 > 7980 (đang thấp dần)
SETUP C: không (chưa có hội tụ)
hành động: giữ lệnh đang lãi với dừng lỗ siết; không bình quân giá
```

## Ví dụ từ tài liệu

BTC ở đỉnh ≈20000 (tr.32, phân kỳ); BTC ở đáy ≈6000 (tr.33, hội tụ rồi hồi); WANBTC (tr.36, hội tụ nhưng giá vẫn rơi); ADXBTC (tr.44, xả); XRPBTC (tr.45, gom từ ≈71 lên ≈100 rồi tin niêm yết, giảm sâu); CMTBTC (tr.46); EOSUSD, GNTBTC, ETHBTC, ETCBTC (tr.48–50); QLCBTC, BTGBTC (tr.51–53, xả dài, không bình quân giá). Ví dụ gom đều chọn sau khi biết kết quả.

## Hạn chế cần nói rõ

Không có số lần đúng/sai của phân kỳ, hội tụ hay mẫu gom. Dùng như đèn cảnh báo; không dùng làm tín hiệu vào lệnh độc lập. Cần kiểm chứng.

## Liên quan

`chart-dow-structure`, `chart-trend-filter`, `chart-fib-extension`, `chart-risk-plan`.
