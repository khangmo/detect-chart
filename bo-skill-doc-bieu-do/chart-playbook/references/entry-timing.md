# Thời điểm vào lệnh: khi nào vào, khi nào chờ, khi nào bỏ qua

> **EN TL;DR.** The whole system exists to answer one question: *which closed candle is allowed to open a trade.* The filters (structure, EMA 34/89 on two frames, pullback depth) only tell you what to wait for. The trigger is always a candle that has CLOSED on the entry frame: setup A = a candle closes back beyond both EMAs after a pullback to the EMA zone; setup B = after a close beyond the C1 end P1, price returns to the retest zone (P1 ± 0.5 ATR) and a candle closes holding beyond P1. Enter at that candle's close or the next candle's open (or with a pending order inside the zone), only if RR after fees is at least 1 and the stop is at least 1 ATR of the primary frame. Wicks do not count; a run without a retest is not chased; sideways markets are skipped. Twelve annotated screenshots in `examples/` (the user's own MT4/TradingView charts, 2019-2020) show these moments. They are hindsight illustrations, not evidence of an edge (see `backtest-summary.md`).

**Nhãn nguồn:** **[DOC tr.N]** có trong tài liệu gốc · **[BASE]** kiến thức nền · **[ADD]** bổ sung của người soạn bộ skill · **[VÍ DỤ]** ảnh chụp biểu đồ do người dùng bộ skill cung cấp (MT4 và TradingView, 2019–2020): dùng để minh họa, không phải của tài liệu gốc và không phải bằng chứng. Phần này **không thêm quy tắc nào**: nó gom các quy tắc đã có ở `chart-setup-ema-value-zone`, `chart-setup-breakout-retest`, `chart-trend-filter` và `chart-risk-plan` thành một chỗ để trả lời câu "vào lúc nào".

## 1. Một nến, không phải một vùng

Cấu trúc Dow, EMA 34/89 ở hai khung, độ hồi Fibo và phân kỳ chỉ trả lời hai câu: *được phép theo hướng nào* và *đang chờ gì*. Câu còn lại, và là câu người dùng cần nhất, là **nến nào được phép mở lệnh**. Quy tắc chung của mọi setup: nến kích hoạt luôn là một nến **đã đóng cửa** [DOC tr.6, 40]. Giá chạm một mức, râu nến đâm qua một mức, hay nến đang chạy đang nằm ngoài vùng: chưa phải tín hiệu.

## 2. Thẻ nhớ: bốn câu hỏi trước khi nói "vào"

| # | Câu hỏi | Xem ở đâu | Trả lời "không" thì |
|---|---|---|---|
| 1 | Được phép theo hướng nào? | dòng `BIAS` của `analyze`: hai khung xu hướng chính cùng hướng, khung vào cùng phía hai EMA, chưa dính 3 dừng lỗ liên tiếp, EMA không đi ngang | đứng ngoài; dừng ở đây [DOC tr.23, 25, 40] |
| 2 | Đang chờ cái gì? | dòng `A ...` và `B thang ...`. A: giá hồi về vùng hai EMA (`PULLED_BACK`). B: nến đóng cửa vượt P1 (`BROKEN`), rồi giá quay lại vùng test (P1 ± 0.5 ATR) | nêu mức giá cụ thể đang chờ; chưa có gì để làm |
| 3 | Nến nào kích hoạt? | trạng thái `TRIGGER`. A: một nến khung vào đóng cửa lại phía thuận xu thế trên **cả hai** EMA sau nhịp hồi. B: nến chạm vùng test và đóng cửa giữ phía thuận xu thế của P1 | nến chưa đóng cửa, hoặc mới là râu: chưa vào |
| 4 | Còn chỗ để vào không? | RR sau phí ≥ 1 tới mục tiêu đầu [DOC tr.36]; dừng lỗ từ 1 ATR khung chính [ADD]; giá không quá xa EMA; chưa phá hụt; không có phân kỳ ngược hướng | bỏ kèo này, chờ nhịp kế tiếp; không bù lệnh |

## 3. Vào ở đâu và lúc nào

- **Mặc định (bảo thủ):** sau khi nến kích hoạt đã đóng, vào ở giá đóng cửa của nó hoặc giá mở cửa nến kế (hai giá thường sát nhau), hoặc đặt lệnh chờ trong vùng test lại. Dừng lỗ theo kế hoạch của từng setup, không thêm quy tắc mới: A dưới đáy nhịp hồi (đệm 0.1–0.3 ATR tùy chọn); B dưới P2 (rộng) hoặc dưới mép ngoài vùng test (sát), cùng đệm nhỏ; dừng lỗ nhỏ hơn 1 ATR khung chính thì dễ bị quét nên phải nói rõ [thời điểm vào: ADD]. `analyze` ghi dòng "thời điểm vào" khi setup ở `TRIGGER`.
- **Chủ động (chỉ setup B):** vào ngay ở nến phá; dừng lỗ xa dưới P2 nên phải giảm khối lượng [DOC tr.57, 59]. Bộ skill không khuyến nghị làm mặc định.
- **Không có nến kích hoạt thì không có lệnh.** Giá chạy luôn mà không quay lại test: không đuổi, vì RR đã xấu đi [ADD].

## 4. Những lúc phải chờ hoặc bỏ qua

| Tình huống | Việc làm | Căn cứ | Ví dụ |
|---|---|---|---|
| Nến đang chạy (hoặc râu) đâm qua một mức nhưng chưa đóng cửa vượt | Chờ nến đóng cửa; râu không tính | [DOC tr.6, 40] | C1, C2 |
| Đã phá, rồi một nến đóng cửa lùi quá vùng test (P1 ∓ 0.5 ATR): phá hụt | Bỏ kèo. Chỉ một nến đóng cửa vượt P1 lần nữa mới là lần phá mới | [ADD] | C3, C4 |
| Giá chạy luôn, không quay lại test | Không đuổi; chờ nhịp hồi hoặc lần test kế tiếp | [ADD] | D1 |
| Nến phá đã dài, giá đã đi xa vùng vào ("lỡ kèo") | Không bù lệnh: dừng lỗ phải đặt trên vùng test nên RR xấu. Chờ giá hồi thử lại hoặc bỏ | [DOC tr.23; ADD] | D2 |
| EMA 89 phẳng, giá đổi phía quanh hai EMA nhiều lần, tam giác thu hẹp | Đứng ngoài. `analyze` ghi "giá đổi phía so với hai EMA N lần trong 13 nến" từ 3 lần trở lên. Chờ một nến đóng cửa vượt cả vùng đi ngang rồi đọc lại từ bước xu hướng | [DOC tr.23, 25] | E1, E2 |
| Dính dừng lỗ 3 lần liên tiếp trên một mã | Nghỉ, coi là sideway | [DOC tr.25, 42, 57] | |
| Giá quá xa EMA (6 ATR với EMA 89, 4 ATR với EMA 34) | Chờ hồi về vùng giá trị hoặc test lại mức vừa phá | [DOC tr.23; ngưỡng: ADD] | |

## 5. Ví dụ minh họa

Mười hai ảnh dưới đây là ảnh chụp màn hình do người dùng bộ skill cung cấp (MT4 và TradingView, 2019–2020). Hộp màu, đường kẻ và mũi tên trong ảnh là của người đăng ảnh, không phải đầu ra của `render_chart.py` (hình do bộ skill vẽ: thư mục `vi-du-hinh/` ở gốc gói đầy đủ, hoặc chạy `render_chart.py`). "Hộp" là vùng cản hoặc hỗ trợ có độ dày; trong bộ skill, nó tương ứng với vùng test lại P1 ± 0.5 ATR của setup B và vùng giữa EMA 34/89 của setup A. Mỗi ví dụ ghi: **Đọc theo skill** (trạng thái nào), **Thời điểm vào** (nến nào) và **Bài học**. Số giá và pip là ước lượng từ ảnh.

| Mã | Khung · tài sản | Cho thấy |
|---|---|---|
| A1 | M5 · vàng | setup A: vào sau nhịp hồi về vùng EMA, bán |
| B1 | H4 · GBPUSD | hồi về EMA rồi vượt hộp và đường xu hướng giảm, mua |
| B2 | M5 · vàng | setup B và thang mục tiêu sau khi phá |
| B3 | M30 · AUDJPY | setup B với đường xu hướng tăng bị thủng, bán |
| C1, C2 | M5 · AUDJPY | thủng giả: chờ nến đóng cửa |
| C3 | D1 · BTCUSDT | thủng giả ở khung ngày, crypto |
| C4 | M5 · AUDJPY | nến râu ra ngoài biên không phải tín hiệu |
| D1 | M5 · EURUSD | phá xong không quay lại test: không đuổi |
| D2 | M15 · USDCAD | lỡ kèo |
| E1 | H1 · AUDJPY | từ xu hướng sang đi ngang quanh EMA rồi gãy |
| E2 | H1 · AUDJPY | tam giác thu hẹp: đứng ngoài |

### A1 · Vàng (XAUUSD) M5, MT4, 13–15/04/2020: bán sau nhịp hồi về vùng EMA

![A1](examples/a1-xauusd-m5-ban-vung-gia-tri.jpg)

- **Đọc theo skill:** EMA 34 (trắng) nằm dưới EMA 89 (đỏ), cả hai dốc xuống từ tối 14/04: hướng bán. Sáng 15/04 giá hồi lên chạm vùng hai EMA (khoảng 1727) và tạo đỉnh thấp hơn đỉnh trước (vạch đỏ ngang khoảng 1729 nằm ngay trên đỉnh nhịp hồi): setup A ở `PULLED_BACK`. Hộp xanh khoảng 1720–1723 là vùng hỗ trợ giá đã giữ từ tối hôm trước.
- **Thời điểm vào:** nến M5 đóng cửa lại dưới cả hai EMA và dưới đáy hộp (mũi tên đỏ). Khi giá còn nằm trong hộp, hoặc lơ lửng giữa hai EMA, chưa vào.
- **Dừng lỗ và mục tiêu:** dừng lỗ trên đỉnh nhịp hồi (khoảng 1729–1731); mục tiêu là hỗ trợ kế tiếp 1709 (vạch vàng), giá đã tới đó. Vào quanh 1720 thì lãi và lỗ đều cỡ 10 điểm: RR cỡ 1, chưa trừ phí.
- **Bài học:** điểm vào là nến đóng cửa *sau* nhịp hồi, không phải lúc giá mới chạm EMA.

### B1 · GBPUSD H4, TradingView, 10–12/2019: mua khi giá vượt hộp và đường xu hướng giảm

![B1](examples/b1-gbpusd-h4-mua-pha-roi-test-lai.jpg)

- **Đọc theo skill:** đường xu hướng giảm (nối các đỉnh từ giữa tháng 10), hộp cản màu hồng khoảng 1.294–1.297 kéo dài từ giữa tháng 11, hai EMA (đen và đỏ) gom lại bên dưới hộp. Cuối tháng 11 giá có một nhịp xuống thủng nhẹ EMA 89 (đáy khoảng 1.283) rồi bật lên đóng cửa lại trên cả hai EMA; đầu tháng 12 các nến H4 đóng cửa vượt cả hộp lẫn đường xu hướng giảm, rồi tăng một mạch tới 1.3158 (khoảng 100 pip tính từ vùng hộp). Tiêu đề gốc của người đăng: "về test lại cản, thì 100 pip là gì": họ coi vùng đường-hộp-EMA là chỗ để vào khi giá quay về thử.
- **Thời điểm vào:** theo setup A, đó là nến H4 đóng cửa lại trên cả hai EMA sau nhịp xuống thử EMA 89. Theo setup B, đó là nến đóng cửa vượt hộp rồi chờ giá quay lại thử hộp; ảnh không có lần quay lại đó sau khi vượt (giá tăng một mạch), nên theo B chưa có lệnh, giống D1.
- **Dừng lỗ và mục tiêu:** ảnh không ghi dừng lỗ hay mục tiêu. Dừng lỗ theo skill nằm dưới đáy nhịp hồi (khoảng 1.283), khá xa điểm vào, nên RR phải tính lại; mức lãi thực tế gần 100 pip không cho biết RR.
- **Bài học:** đường xu hướng, hộp và EMA cùng nằm một chỗ làm vùng cản rõ ràng, nhưng chưa có thống kê cho thấy chỗ trùng nhau cho kết quả tốt hơn.

### B2 · Vàng M5, MT4, 17–20/04/2020: mua, mục tiêu theo thang extension

![B2](examples/b2-xauusd-m5-mua-pha-test-lai-extension.jpg)

- **Đọc theo skill:** EMA 34 (trắng) trên EMA 89 (đỏ), cùng dốc lên. Hộp xanh quanh 1684 là vùng cản giá bị chặn nhiều lần trước đó. Giá đóng cửa vượt hộp, rồi hai lần nhúng xuống thử hộp và hai EMA (khoảng 16:00 và 16:45 ngày 20/04) và tăng tiếp.
- **Thời điểm vào:** nến M5 đóng cửa giữ trên hộp và trên cả hai EMA sau lần thử lại.
- **Mục tiêu:** người đăng kéo Fibo extension từ nhịp M5: 61.8% = 1686.34, 100% = 1690.57, 161.8% = 1697.42; giá chạm 161.8%. **Lưu ý:** cách neo này (nhịp M5) khác quy tắc của skill (neo một lần từ đầu chu kỳ trên khung lớn, xem `chart-fib-extension`). Ảnh chỉ để thấy thang mục tiêu xuất hiện *sau khi phá*, không dùng để lấy mức giá.
- **Bài học:** khung M5 vẫn theo trình tự phá, test lại, mục tiêu theo thang. Bộ skill chưa hiệu chỉnh cho M5 (xem mục 6).

### B3 · AUDJPY M30, MT4, 26/11–04/12/2019: bán sau khi thủng đường xu hướng tăng

![B3](examples/b3-audjpy-m30-ban-pha-trendline-test-lai.jpg)

- **Đọc theo skill:** đường xu hướng tăng (nối các đáy từ 29/11) bị thủng bằng một nến giảm rất dài (khoảng 03/12) và giá rơi tới hộp xanh khoảng 74.20–74.26, ngay tại đường vừa thủng. Sau đó giá hồi lên, vượt đường thêm khoảng 15–20 pip (đỉnh khoảng 74.45) rồi bị từ chối: một nến giảm dài đưa giá về lại hộp, và giá rơi xuống dưới đường và hộp (rạng sáng 04/12, giá 74.10). EMA 34 (trắng) nằm dưới EMA 89 (đỏ) từ cú giảm ngày 03/12, hồi lên sát EMA 89 (khoảng 74.38) rồi cả hai quay xuống. Đây là setup B bản bán, biến thể "phá đường xu hướng": bộ skill chưa có bộ dò đường xu hướng nên đường này phải vẽ bằng mắt, và vùng test lại chỉ là gần đúng.
- **Thời điểm vào:** nến M30 đóng cửa lại dưới đường và dưới hộp (các nến giảm cuối ảnh, giá 74.10), không phải lúc giá còn hồi lên phía trên đường. Dừng lỗ trên đỉnh nhịp hồi (khoảng 74.45).
- **Ghi chú:** bảng lệnh MT4 ở góc ảnh (bán 2.00 lot) không phải khuyến nghị khối lượng; khối lượng theo mức lỗ cố định (`chart-risk-plan`).

### C1 và C2 · AUDJPY M5, TradingView, hai ảnh liên tiếp: thủng giả

![C1](examples/c1-audjpy-m5-thung-gia-nen-chua-dong-cua.jpg)

![C2](examples/c2-audjpy-m5-thung-gia-nen-dong-cua-lai.jpg)

- **Đọc theo skill:** giá dưới cả hai EMA đang dốc xuống (hướng bán); hộp đỏ 72.73–72.75 là hỗ trợ đã được thử nhiều lần. Ảnh C1: nến M5 cuối (đồng hồ đếm ngược còn 04:02, tức chưa đóng) đâm xuống dưới đáy hộp, râu tới khoảng 72.65. Ảnh C2 (cùng hộp, cùng đáy râu; không rõ cách bao lâu sau): nến có râu xuống đó đã đóng cửa lại phía trên hộp và giá bật lên trên cả hai EMA, tới khoảng 73.08.
- **Thời điểm vào:** chưa có. Bán ở C1 là bán theo râu của nến chưa đóng. Điều kiện của skill là một nến **đóng cửa** dưới vùng.
- **Bài học:** một lần giá đâm qua mức chưa phải "phá". Đã bán rồi mà nến đóng cửa lại trên hộp thì cắt theo kế hoạch, không nới dừng lỗ.

### C3 · BTCUSDT D1, Binance, 10–11/2019: thủng giả ở khung ngày

![C3](examples/c3-btcusdt-d1-thung-gia-roi-thung-that.jpg)

- **Đọc theo skill:** hộp hỗ trợ khoảng 7,800–8,100 giữ từ cuối tháng 9. Cuối tháng 10 vài nến D1 nằm dưới hộp (đáy khoảng 7,300; mũi tên đỏ), rồi một nến xanh lớn kéo giá lên lại trên hộp và tới quanh 10,000. Giữa đến cuối tháng 11 giá mới xuyên hộp thật và rơi tới khoảng 6,680 (giá cuối ảnh).
- **Thời điểm vào:** kèo bán theo lần xuyên đầu bị quét: nến xanh lớn đóng cửa lùi quá vùng, đúng định nghĩa phá hụt của setup B (kèo hủy). Lần xuyên thứ hai cần một nến đóng cửa dưới hộp *lần nữa* mới tính là lần phá mới.
- **Bài học:** ví dụ crypto, cùng loại tài sản với tài liệu gốc. Cũng cho thấy lần phá cuối cùng vẫn có thể là thật: hủy kèo không có nghĩa là hộp không bao giờ vỡ.

### C4 · AUDJPY M5, MT4, 09–11/12/2019: cú đầu dính fake, cú hai thật

![C4](examples/c4-audjpy-m5-cu-dau-nhieu-cu-hai-that.jpg)

- **Đọc theo skill:** giá đi ngang giữa hai hộp (trên khoảng 74.10–74.12, dưới khoảng 73.96–73.98). Rạng sáng 11/12 một nến có râu đâm xuống dưới hộp dưới (khoảng 73.94) nhưng quay lại trong biên: phá giả (lần một). Sau đó giá đóng cửa vượt hộp trên (lần hai), EMA 34 (trắng) đã vòng lên trên EMA 89 (đỏ), và giá chạy khoảng 20 pip tới 74.33.
- **Thời điểm vào:** nến đóng cửa vượt hộp trên **cùng phía hai EMA** (lần hai), không phải nến có râu ra ngoài hộp dưới (lần một).
- **Bài học:** nếu lần đầu dính dừng lỗ thì dính theo kế hoạch: không bình quân giá xuống và không bù ngay. Tín hiệu kế tiếp phải tự đủ điều kiện từ đầu; dính 3 lần liên tiếp thì nghỉ [DOC tr.25, 42].

### D1 · EURUSD M5, MT4, 10–13/04/2020: phá xong không quay lại test

![D1](examples/d1-eurusd-m5-pha-khong-test-lai.jpg)

- **Đọc theo skill:** đường xu hướng giảm ngắn và hộp xanh quanh 1.0940 ở đỉnh vùng đi ngang. Sáng 13/04 giá có một lần chạm hộp rồi bị từ chối (khoảng 08:10, đáy nhúng khoảng 1.0934), sau đó đóng cửa vượt hộp rồi chạy thẳng lên khoảng 1.0964 (khoảng 20–25 pip) mà không quay lại thử hộp. Lần chạm trước khi phá không phải là test lại sau khi phá. Tiêu đề gốc của người đăng: "breakout xong chờ về, nhưng không về tới".
- **Thời điểm vào:** không có. Setup B bảo thủ chờ `TRIGGER` ở vùng test; không có lần test thì không có lệnh. Vào đuổi ở giữa đà tăng thì dừng lỗ dưới hộp xa hơn nhiều so với phần lãi còn lại.
- **Bài học:** đây là cái giá của kỷ luật chờ. Sẽ có kèo tốt bị bỏ lỡ, và bộ skill chấp nhận điều đó.

### D2 · USDCAD M15, MT4, 26/03–09/04/2020: lỡ kèo bán

![D2](examples/d2-usdcad-m15-lo-diem-vao.jpg)

- **Đọc theo skill:** đường xu hướng tăng nối các đáy từ 07/04 bị thủng bằng một nến giảm rất dài sáng 09/04; giá nằm dưới đường vừa phá (khoảng 1.3960). Tiêu đề gốc: "lỡ kèo sell mất rồi".
- **Thời điểm vào:** nến phá đã qua. Vào lúc này thì dừng lỗ phải đặt trên vùng test (xa) trong khi phần lớn đoạn giảm đã diễn ra: RR xấu.
- **Bài học:** chờ giá hồi thử lại đường vừa phá rồi mới xét, hoặc bỏ. Không "bù" bằng lệnh to hơn: khối lượng luôn theo mức lỗ cố định [DOC tr.57–59].

### E1 · AUDJPY H1, TradingView, 17/12/2019–03/01/2020: từ xu hướng tăng sang đi ngang quanh EMA rồi gãy

![E1](examples/e1-audjpy-h1-di-ngang-quanh-ema-roi-gay.jpg)

- **Đọc theo skill:** 18–30/12 EMA 34 (cam) trên EMA 89 (xanh đậm), cả hai dốc lên và giá giữ trên cả hai: hướng mua. Từ 30/12 EMA 89 đi ngang và giá đổi phía quanh hai EMA nhiều lần trong vùng 76.10–76.40 (hộp xanh dương mỏng ở khoảng 76.10 đánh dấu đáy vùng đó): theo skill, EMA 89 phẳng nghĩa là `UNCLEAR` và `BIAS` là đứng ngoài. Sau đó một nến đóng cửa dưới cả hai EMA và dưới đáy hộp (khoảng 76.10, ngày 02/01) và giá rơi khoảng 80 pip tới 75.30. Hai hộp xanh lá kèm mũi tên xanh ở bên trái là dấu của người đăng ảnh; bộ skill không dùng chúng.
- **Thời điểm vào:** trong lúc đi ngang, "chạm EMA rồi bật" không còn là điểm vào [DOC tr.25]. Tín hiệu thật là nến đóng cửa vượt cả vùng đi ngang; khi đó hướng đã đổi, nên đọc lại từ bước xu hướng thay vì đảo chiều lệnh cũ ngay.
- **Bài học:** cách vào theo EMA "chết sặc tiết" khi giá đi ngang quanh EMA [DOC tr.25]; đây là lúc đứng ngoài.

### E2 · AUDJPY H1, MT4, 12–27/11/2019: tam giác thu hẹp

![E2](examples/e2-audjpy-h1-tam-giac-dung-ngoai.jpg)

- **Đọc theo skill:** khoảng chín ngày (18–27/11) giá nằm trong tam giác thu hẹp giữa đường đỉnh thấp dần và đường đáy cao dần; vài lần râu nến đâm ra ngoài hai đường rồi quay lại. Tiêu đề gốc: "sáng cứ xà quần phải cắt lệnh" (người đăng tự nhận phải cắt lệnh liên tục). Ảnh không hiện EMA.
- **Thời điểm vào:** không có. Nếu EMA 89 phẳng thì `BIAS` là đứng ngoài; không canh vào từng nhịp trong tam giác. Chờ một nến đóng cửa vượt cả tam giác rồi mới đọc lại setup B.
- **Bài học:** dính dừng lỗ liên tiếp trong vùng đi ngang là tín hiệu để nghỉ, không phải để vào dày hơn.

## 6. Cách đọc các ví dụ này (và giới hạn)

- **Chọn sau khi biết kết quả.** Phần lớn là ca "đẹp" hoặc ca lỡ kèo, chọn từ một bộ ví dụ lớn hơn; không có thống kê tần suất. Backtest cơ học của bộ skill: `backtest-summary.md`.
- **Khung và tài sản nằm ngoài vùng đã hiệu chỉnh.** Ví dụ ở M5–M30 và vàng; bộ khung đã hiệu chỉnh là FX 4h + 1h (vào 15m) và crypto 1d + 4h (vào 1h), còn vàng chưa hiệu chỉnh. Mỗi ảnh chỉ có một khung, nên hướng mua hoặc bán ở trên chỉ đọc từ EMA của khung đó. Khi dùng thật phải kiểm khung bối cảnh và khung chính.
- **Mẫu "nén rồi phá"** (giá co hẹp sát hộp rồi phá) xuất hiện nhiều trong bộ ví dụ gốc. Đã thử bằng quy tắc cơ học ngày 21/12/2026 trên nến 1h của Forex và crypto: không thấy lợi thế, và độ nén không làm điểm phá tốt hơn. Bộ skill không dùng nó làm điều kiện vào lệnh.
- **Không đưa vào:** ảnh vẽ tay minh họa chỉ báo đếm sóng Elliott. Bộ skill không dùng đếm sóng để vào lệnh, và người giảng của tài liệu gốc cũng nói đã bỏ Elliott [DOC tr.72].
- **Nguồn ảnh:** người đăng ảnh không rõ; tiêu đề gốc (tên tệp ảnh) có nhiều tiếng lóng, chỉ trích nguyên văn vài câu ngắn ở trên để đối chiếu, còn lại được diễn lại bằng lời trung tính. Nếu chia sẻ gói rộng rãi, hãy xem lại quyền của các ảnh này.

## 7. Mẫu TPS: nến kích hoạt là nến nào (v1.10)

Mẫu TPS (`chart-setup-tps`) cũng tuân theo thẻ bốn câu hỏi ở trên, với đáp án riêng: được phép theo hướng nào = 4h giá trên (dưới) cả EMA34 và EMA89; đang chờ gì = đường xu hướng của nhịp hồi trên 15m bị phá và EMA34 bị vượt, rồi giá quay lại test hộp; **nến nào kích hoạt = nến 15m đóng cửa vượt (thủng) mức Dow, tức đỉnh (đáy) lập sau cú phá, sau lần test lại và sau một nến test ít nhất**; còn chỗ để vào không = nến kích hoạt cách nến cuối không quá 2 nến, RR tới đỉnh neo từ 1 sau spread, có dừng lỗ từ 1 ATR khung 1h, giá chưa quá xa EMA. Nến phá, nến test và đường bị chọc râu đều chưa phải điểm vào. Giá chạy luôn không quay lại test hộp (xa hộp quá 3 ATR, hoặc quá 16 nến) thì bỏ, không đuổi. Chi tiết, hình và tham số: `chart-setup-tps`, `chart-trendline`.
