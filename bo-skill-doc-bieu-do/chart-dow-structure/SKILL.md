---
name: chart-dow-structure
description: "Xác định cấu trúc thị trường theo lý thuyết Dow: các điểm xoay (swing), xu thế cấp 1 (C1) và xu thế cấp 2 (C2), đỉnh/đáy cao dần hay thấp dần, phá cấu trúc, và khi nào C2 trở thành C1 mới. Dùng trước khi kéo Fibonacci, trước khi chọn setup, hoặc khi người dùng hỏi 'xu hướng đang là gì', 'điểm xoay ở đâu', 'đỉnh/đáy nào đáng kể', 'sideway hay có trend', 'đã phá đỉnh/đáy chưa', 'nhịp hồi kết thúc chưa', 'phá Down chưa', 'cặp nào vừa phá Down'. Đây là nền tảng của mọi skill chart-* khác. EN: swing/pivot detection and primary vs secondary trend (Dow theory); prerequisite for the Fibonacci and setup skills."
metadata:
  version: "1.16.0"
  language: "vi, kèm tóm tắt EN"
  source: "Jesse Livermore Fibo.pdf; phần định nghĩa chi tiết là [BASE]/[ADD]"
---

# Cấu trúc Dow: C1, C2 và điểm xoay

> **EN TL;DR.** Find confirmed swing highs/lows at TWO scales (detail 3 x ATR(14) for trade anchors, primary 5 x ATR(14) for the big picture). First fix the trend direction (EMA filter, else the Dow sequence). C1 is the latest COMPLETED leg in that direction; the counter-move after it is C2 (so the latest swing is C2, not C1, when it goes against the trend). A close beyond the C1 end is a structure break; a C2 that retraces almost all of C1 may become the new C1. The user's rule: once C2 has retraced 80% or more of C1, that structure is void at every wave size. A still-running extreme counts toward higher/lower sequences only once it has gone beyond the previous swing of its kind. Every Fibonacci tool in this set needs a clean C1 first.

**Nhãn nguồn:** [DOC tr.N] tài liệu gốc · [BASE] kiến thức nền chuẩn · [ADD] bổ sung của người soạn (cần hiệu chỉnh).

**Khung:** cấu trúc đọc ở hai thang trên **khung chính** (crypto 4h, FX 1h) và cả **khung bối cảnh** (crypto 1d, FX 4h); mỗi khung có C1 riêng, không trộn [DOC tr.9]. Các ví dụ ghi H4, H1, D1 là bộ khung crypto; FX đọc theo vai trò. `analyze` báo hai khung này cùng hướng hay ngược nhau (xu hướng chính hai khung, xem `chart-trend-filter`).

## Vì sao cần skill này

Tài liệu gốc nhắc đi nhắc lại "Dow là nền tảng": vẽ Fibo sai thì lý do luôn là "chưa nắm Dow" [DOC tr.6, 19, 29, 51]. Nhưng nó không dạy lại Dow mà bảo học viên quay về lớp bổ túc. Skill này đặt định nghĩa đủ chặt để người hoặc agent thao tác được; phần định nghĩa chi tiết là [BASE]/[ADD], phần ứng dụng là [DOC].

## Khái niệm

- **Điểm xoay (swing high/low):** đỉnh hoặc đáy mà giá đã rời đi đủ xa theo chiều ngược lại.
- **Xu thế cấp 1 (C1):** nhịp lớn nhất gần đây giữa hai điểm xoay đối nghịch đã xác nhận (xu thế chính). **Xu thế cấp 2 (C2):** nhịp điều chỉnh ngược chiều sau C1 [DOC tr.5, 10].
- **Tăng:** đỉnh sau cao hơn đỉnh trước và đáy sau cao hơn đáy trước. **Giảm:** ngược lại. [BASE]
- **Sideway:** không có chuỗi đỉnh-đáy rõ; theo tài liệu, giai đoạn sideway đang nằm *trong C2* nên chưa phải lúc kéo Fibo cho một C1 mới [DOC tr.10].
- **Phá cấu trúc:** nến đóng cửa vượt đỉnh (hoặc đáy) điểm xoay gần nhất. Tính theo giá đóng cửa vì râu nến có thể là nhiễu [ADD; ý bỏ râu bất thường: DOC tr.21, 31].
- **C2 thành C1:** nếu C2 hồi gần hết hoặc quá điểm đầu C1 thì C2 có thể trở thành xu thế chính mới; lúc đó không ra quyết định, chờ cấu trúc mới [DOC tr.8].
- **Down hỏng (quy ước của người dùng, 28/12/2026): C2 hồi từ 80% quãng C1 trở lên thì Down đó không còn giá trị.** Không lấy đỉnh, đáy của nó làm điểm vào, dừng lỗ hay mục tiêu, không chờ phá nữa, chờ Down mới; giá đóng cửa qua điểm cuối C1 sau đó cũng không cứu được. Mốc 76.4% của tài liệu vẫn giữ (quá mốc đó thì chưa quyết định), 80% là ngưỡng loại hẳn. Áp cho mọi cỡ sóng: thang chính, thang chi tiết, khung vào lệnh, phá Down 1-2-3 và Down đầu chu kỳ của Fibo extension.

## Cách làm

**Bước 1 – Chọn khung** và giữ nguyên trong suốt phân tích. Logic đúng ở mọi khung nhưng không trộn dữ liệu hai khung trong một phép đo [DOC tr.9].

**Bước 2 – Tìm điểm xoay.**
- *Có dữ liệu:* dùng ZigZag với ngưỡng đảo chiều tính bằng ATR(14) của chính khung đó, ở **hai thang** [ADD]: **thang chi tiết 3×ATR** (khoảng 4–8 điểm xoay trên 100 nến) để lấy điểm neo cho setup, và **thang chính 5×ATR** (khoảng 1,5–3,5 điểm xoay trên 100 nến) để thấy C1 lớn và bối cảnh. Một thang duy nhất thì hoặc quá mịn (nhịp hồi nhỏ bị coi là C1) hoặc quá thô (bỏ sót cấu trúc đang hình thành). Có thể thay ZigZag bằng fractal 3 nến mỗi bên kèm xác nhận giá đã đi ngược ít nhất 1.5 × ATR(14) [ADD]. Chọn một cách và giữ nguyên khi kiểm chứng. `chart-playbook/scripts/chart_calc.py` có hàm `zigzag`; lệnh `analyze` chạy cả hai thang.
- *Chỉ có ảnh:* chỉ tính các điểm xoay mà nhịp ngược lại đủ lớn để nhìn thấy rõ; ghi "ước lượng bằng mắt".
- *Râu nến bất thường* (flash pump/dump): bỏ qua khi quá dài; phân vân thì ghi cả hai phương án [DOC tr.21, 31].

**Bước 3 – Gán nhãn theo hướng xu thế.** Xác định hướng trước: lấy từ `chart-trend-filter` (EMA khung chính cho UP hoặc DOWN); EMA không rõ thì lấy từ chuỗi đỉnh-đáy của chính thang đó. Rồi:
- **C1** = nhịp *đã hoàn tất* gần nhất cùng hướng xu thế (giảm: từ đỉnh xuống đáy; tăng: từ đáy lên đỉnh). Nhịp gần nhất ngược hướng xu thế là **C2**, không phải C1. Lấy hai điểm xoay gần nhất làm C1 là lỗi đã gặp: trên BTCUSDT H4 ngày 15/12/2026, nhịp hồi 6,8% bị coi là C1 và độ hồi ra 119%; đúng ra C1 là nhịp giảm 64.603 → 40.833 và C2 là nhịp hồi lên 51.100, độ hồi 43%.
- **C2** = biến động ngược chiều sau điểm cuối C1. C2 kết thúc khi có nến *đóng cửa* vượt điểm cuối C1 (phá cấu trúc, xu thế tiếp diễn) hoặc khi C2 lấy lại toàn bộ C1 (C2 có thể thành C1 mới). Điểm cực trị C2 chỉ lấy trong khoảng từ điểm cuối C1 tới nến phá.
- **Điểm cực trị đang chạy (chưa xác nhận)** chỉ được tính vào chuỗi đỉnh-đáy khi nó đã vượt điểm xoay cùng loại trước đó: đáy tạm thấp hơn đáy trước là sự thật đã xảy ra, còn đáy tạm vẫn cao hơn đáy trước chưa được gọi là "đáy cao dần" vì nhịp đi xuống còn đang chạy. Khi kết luận phụ thuộc điểm tạm thời, ghi "tạm thời".
- **Sau cú sập hoặc bứt phá**, ATR phình ra nên ngưỡng ZigZag phình theo và đáy/đỉnh mới chưa được xác nhận dù giá đã bật ra rõ (đã gặp ở D1: đáy 40.833, giá bật lên 51.100 mà thang ATR chưa xác nhận). Khi đó chấp nhận cực trị tạm thời làm điểm cuối C1 nếu giá đã bật ngược ít nhất 2×ATR [ADD], và ghi rõ "điểm cuối tạm thời".

**Bước 4 – Phân loại trạng thái:**
- `UPTREND`: ít nhất hai đỉnh và hai đáy cao dần, C1 đang hướng lên.
- `DOWNTREND`: ngược lại.
- `RANGE`: không có chuỗi rõ, giá dao động giữa hai biên.
- `TRANSITION`: C2 đã lấy lại phần lớn C1 (xem `chart-fib-retracement`) hoặc vừa phá cấu trúc ngược chiều.

Đọc kết quả của hai thang cùng nhau: thang chính và EMA khung chính cùng hướng (`AGREE`) là nền vững; ngược nhau (`CONFLICT`) là xung đột tầng 1, đứng ngoài; một bên chưa rõ (`PARTIAL`) thì nói rõ và thận trọng. Thang chi tiết có thể đã phá điểm cuối C1 của nó trong khi thang chính chưa (kèo nhỏ nằm trong một nhịp hồi lớn): hợp lệ nếu cùng hướng thang chính, nhưng cản của thang chính nằm trên đường tới mục tiêu.

**Bước 5 – Chỉ kéo Fibo khi điểm xoay đã rõ.** Chưa thấy đỉnh/đáy rõ thì chờ; nếu giá đi tiếp thì dời điểm neo theo [DOC tr.9]. Với Fibo extension, chỉ vẽ sau khi giá đã phá đỉnh/đáy C1 [DOC tr.15, 21], và vẽ một lần từ đầu chu kỳ trên khung lớn chứ không kéo lại cho từng nhịp gần [DOC tr.16, 21, 22]; cách tìm đầu chu kỳ ở `chart-fib-extension`.

## Đọc Down ở sóng nhỏ hơn

Người dùng muốn đọc được Down nằm trong sóng nhỏ, không chỉ sóng lớn. Bộ skill đọc ở các mức sau, mức nào cũng áp quy ước 80%:

- **Thang chi tiết (3×ATR)** của khung chính: neo cho điểm vào, vùng test lại, dừng lỗ.
- **Khung vào lệnh** (crypto 1h, FX 15m, vàng 1h): `analyze` đọc thêm C1, C2 ngay trên khung này (dòng "B (khung vào lệnh)"; người dùng chốt 26/12/2026: vào lệnh ở khung nào thì phá Dow xét ngay trên khung đó).
- **Down của nhịp hồi theo mẫu 1-2-3** trên 1h và 15m (`quet_ky_thuat.py --loai pha-down`, xem dưới).
- **TPS:** "hình thành Dow" sau khi giá test lại (`chart-setup-tps`).

## Đầu ra

**Luôn kèm hình khi có nến (1.12.4)**, kể cả khi người dùng chỉ hỏi đỉnh đáy hay C1, C2 ở đâu: chỉ đọc chữ thì họ thấy rất khó hiểu. Lưu kết quả `chart_calc.py analyze --dir THU_MUC --symbol X --market spot|margin --tz 7 --json` ra `a.json` (UTF-8), rồi chạy `python -B -I THU_MUC_SKILLS/chart-playbook/scripts/render_chart.py auto --analysis a.json --dir THU_MUC --only primary` (vàng: `analyze_gold.py --render`). Xem lại hình, gửi cho người dùng, mỗi hình một câu nói nhìn vào đâu. Chi tiết: `chart-playbook/SKILL.md`, mục Hình minh họa.

```
STRUCTURE: state=DOWNTREND | frame=H1
swings: H=10012.28 → L=8965.60 → H=9365.43 (đang là C2)
C1: 10012.28 → 8965.60 (giảm) · C2: đang hồi, đỉnh tạm 9365.43, độ hồi 38.2%
last_break_level: 8965.60 (đóng cửa dưới mức này = tiếp diễn giảm)
invalidates_bias_if: đóng cửa trên 10012.28
assumptions: ngưỡng xoay = 3×ATR(14) [ADD]; râu bất thường: không có
```

Với dữ liệu thật và hai thang (BTCUSDT H4, nến đóng đến 15/12/2026 11:00 UTC+7; xem `chart-playbook/references/worked-examples.md`):

```
STRUCTURE H4: EMA=DOWN · thang chính (5×ATR) = DOWNTREND (đỉnh thấp dần, đáy thấp dần) → AGREE
  C1 64603.12 → 40832.87 (giảm 36.8%) · C2 đỉnh 51100.24 (đã xác nhận), độ hồi 43.2% → SHALLOW
  chưa phá 40832.87 bằng nến đóng cửa
thang chi tiết (3×ATR) = DOWNTREND (tạm thời: đáy tạm 45055 thấp hơn đáy 45649)
  C1 51100.24 → 45649.23 · C2 đỉnh 48745.12, độ hồi 56.8% → DEEP · ĐÃ phá 45649.23 bằng nến đóng cửa lúc 07:00
bối cảnh D1: C1 87395.67 → 40832.87 (giảm 53.3%, điểm cuối tạm thời) · độ hồi 22.1% → SHALLOW
```

## Ví dụ từ tài liệu

BTCUSDT H1 (tr.4–5): C1 là nhịp giảm 10012.28 → 8965.60; C2 hồi lên 9365.43, tức lấy lại 38.2% quãng giảm; sau đó đáy 8965.60 bị phá và giá rơi về ≈8920. Cấu trúc đúng là DOWNTREND với C2 yếu. Xem thêm `chart-playbook/references/worked-examples.md`.

## Lỗi thường gặp (rút từ các bài sửa của giảng viên)

- Kéo Fibo từ một đỉnh cao tùy ý xuống một đáy tùy ý mà không xác định điểm xoay cấp 1 [DOC tr.7].
- Vẽ khi đáy/đỉnh chưa hình thành rõ [DOC tr.9].
- Vẽ extension trước khi giá phá đỉnh C1 [DOC tr.21].
- Kéo extension trên nhịp gần nhất thay vì từ đầu chu kỳ [DOC tr.21].
- Tính cả râu nến cực dài làm điểm neo [DOC tr.21].
- Trộn dữ liệu H4 và H1 khi xác định C1 (mỗi khung có C1 riêng) [DOC tr.9].
- Cho rằng sideway thì "không vẽ được Fibo": đúng hơn, sideway nằm trong C2 [DOC tr.10].
- Lấy hai điểm xoay gần nhất làm C1 mà không xét hướng xu thế: nhịp hồi ngược xu thế bị gọi là C1 và độ hồi ra vô lý (trên 100%) [ADD; ví dụ BTCUSDT H4 ở trên].
- Dùng một thang xoay duy nhất cho mọi việc; tính cả đáy đang chạy là "đáy cao dần" khi nhịp giảm chưa kết thúc.
- Tính cả nến đang chạy: mọi quy tắc "đóng cửa vượt" chỉ đúng với nến đã đóng.

## Phá Down trên nhiều cặp (quét bằng máy)

Người dùng hỏi "cặp nào vừa phá Down", "phá Down chưa" cho nhiều cặp, hay nhờ tìm điểm vào theo phá Down:

```
python -B -I THU_MUC_SKILLS/chart-playbook/scripts/quet_ky_thuat.py --loai pha-down [--pairs EUR/USD,GBPJPY] [--frames 1h,15m]
```

Máy đọc "Down" của nhịp hồi bằng ba điểm xoay: đáy (1), đỉnh (2), đáy cao hơn (3), rồi một nến đóng cửa vượt đỉnh (2); bán là ảnh gương [ADD: zigzag 1.5 ATR, cùng cách đo với TPS]. Đây là phá Down ở khung vào lệnh, không phải cấu trúc C1, C2 lớn ở trên. Vào ở giá đóng cửa nến phá, dừng lỗ sau đáy (3), mục tiêu là đỉnh cũ, RR đã trừ spread. Không đòi đủ mọi yếu tố: cột *Thuận xu hướng* chỉ để người dùng cân nhắc. Riêng nhịp hồi lấy lại từ 80% đợt đi trước thì không phải Down: bị loại khỏi điểm vào và liệt kê ở bảng riêng. Kết quả ở `ky-thuat/<ngày-giờ>/index.html`; xem hình trước khi gửi. Chưa backtest.

## Liên quan

`chart-trend-filter` (dùng cấu trúc này cùng EMA), `chart-fib-retracement`, `chart-fib-extension`.
