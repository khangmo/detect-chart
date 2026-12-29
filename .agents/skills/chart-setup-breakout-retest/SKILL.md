---
name: chart-setup-breakout-retest
description: "Setup phá cản theo Dow rồi test lại: sau khi C2 kết thúc và giá đóng cửa vượt đỉnh (hoặc đáy) của C1, hoặc phá trendline ngược xu thế, vào lệnh khi giá quay lại thử ngưỡng vừa phá và giữ được; dừng lỗ dưới đáy C2 hoặc dưới mức vừa phá; chốt lời bằng Fibo extension của chu kỳ, chia phần. Dùng khi người dùng hỏi 'phá cản rồi có đuổi theo không', 'breakout', 'retest', 'test lại', 'phá trendline', 'phá đỉnh cũ', 'vào lệnh sau khi phá', hoặc muốn một kế hoạch trọn bộ gồm vùng mua, dừng lỗ, mục tiêu 1 và 2. EN: breakout and retest entry with extension targets and partial exits."
metadata:
  version: "1.16.0"
  language: "vi, kèm tóm tắt EN"
  source: "Jesse Livermore Fibo.pdf, Bài 1B, 2, 4 (tr.10-22, 25, 31, 36-37, 66-67)"
---

# Setup B: phá cản theo Dow rồi test lại

> **EN TL;DR.** Preconditions: `chart-trend-filter` allows the direction; C1 and C2 are identified (P0, P1, P2 known); C2 has ended. Break: a candle closes beyond the C1 extreme P1 (or breaks a counter-trend trendline). Conservative entry: wait for price to come back to the broken level or the EMA 34/89 zone and a candle to close holding beyond it. Aggressive entry: at the breakout close with a reduced size because the stop is far. Stop: below P2 or just below the retested level. Targets: the cycle-wide Fibonacci extension (drawn from the start of the cycle on the higher frame, see `chart-fib-extension`), used only once the setup's own P1 has broken, taken in parts. The course's NULSBTC example was held for at least five days; the course says nothing about M1/M5 and the parameters here are not calibrated for those frames. A candle that closes back beyond the whole retest zone (P1 ± 0.5 ATR) on the wrong side means the breakout failed: cancel; a new close beyond P1 counts as a new breakout. RR is counted after fees or spread. If price runs without a retest, do not chase; the same goes when price is stretched far from its EMAs (more than 4 ATR from EMA 34 or 6 ATR from EMA 89). Take the setup's own anchors (entry, retest zone, stops) P0, P1, P2 from the detail swing scale in the direction of the EMA trend, and show the stop in ATR units: a stop tighter than 1 ATR is easily swept by noise.

**Nhãn nguồn:** [DOC tr.N] tài liệu gốc · [BASE] kiến thức nền · [ADD] bổ sung của người soạn.

**Khung:** setup B đọc cấu trúc (điểm vào, vùng test lại, dừng lỗ) trên **khung chính** (crypto 4h, FX 1h); mục tiêu extension lấy từ **chu kỳ** trên khung bối cảnh (crypto 1d, FX 4h). Các ví dụ ghi H4 và H1 là bộ khung crypto; FX đọc theo vai trò (khung chính = 1h, vào lệnh = 15m). Bộ khung và cách đọc xu hướng chính từ hai khung: `chart-playbook` và `chart-trend-filter`.

## Ý tưởng và vì sao

Theo tài liệu, điểm vào có thể đến từ vùng giá trị EMA, hành vi giá, phá cản theo Dow hoặc phá trendline [DOC tr.25, 37]. "Hành vi giá" có một định nghĩa rõ duy nhất: sau khi phá cản (kể cả phá MA), giá có xu hướng quay trở về ngưỡng cản vừa phá rồi tiếp tục xu thế [DOC tr.25]. Setup này chính là chuỗi **phá → test lại → tiếp diễn**. Sau khi phá, Fibo extension cho các mục tiêu [DOC tr.10]. Lý do chờ test lại: vào ngay ở nến phá thì dừng lỗ xa và RR kém; vào ở nơi cản cũ thành hỗ trợ thì dừng lỗ gần hơn.

## Điều kiện tiên quyết

1. `chart-trend-filter` cho phép hướng (`LONG_ONLY` hoặc `SHORT_ONLY`).
2. `chart-dow-structure` đã xác định C1 và C2 **theo hướng xu thế EMA**: `P0` đầu C1, `P1` cuối C1, `P2` cuối C2 [DOC tr.15]. Đây là neo gần của setup (điểm vào, dừng lỗ): lấy ở **thang chi tiết** (3×ATR); thang chính chỉ để biết bối cảnh và các cản lớn trên đường đi. Thang chính chưa phá điểm cuối C1 của nó vẫn không cản kèo thang chi tiết, miễn là cùng hướng.
3. Giá **phá** đỉnh C1 trước đó để tiếp tục tạo C1 mới [DOC tr.10, 15]. Tiêu chí: nến đóng cửa vượt `P1` [ADD]. Biến thể: phá trendline giảm nối các đỉnh thấp dần (như REQBTC tr.17, NULSBTC tr.67).
4. Không phá thì chưa vẽ extension ("phá rồi vẽ") [DOC tr.21]: trạng thái `WAIT_BREAK` không có mức mục tiêu hay RR nào từ extension, chỉ ghi mức phải phá.
5. Mục tiêu extension còn cần chu kỳ lớn đã tái diễn C1 (nến khung lớn đóng cửa vượt `P1` đầu chu kỳ) [DOC tr.16, 21, 22]; chưa thì chốt theo cản.

## Máy trạng thái (bản mua; bán thì đảo dấu)

| Trạng thái | Điều kiện | Việc làm |
|---|---|---|
| `WAIT_BREAK` | chưa có nến đóng cửa vượt `P1` | ghi mức `P1`; chưa kéo extension, chưa có mục tiêu hay RR từ nó |
| `BROKEN` | nến đóng cửa vượt `P1`, giá chưa quay lại vùng test | lấy mục tiêu từ extension của chu kỳ (`chart-fib-extension`; chu kỳ chưa tái diễn C1 thì chốt theo cản); chọn vào bảo thủ hay chủ động; không đuổi nếu giá đang quá xa EMA |
| `RETEST_IN_ZONE` | giá quay về vùng `P1 ± 0.5 × ATR(14)` [dung sai: ADD] nhưng nến cuối chưa đóng cửa giữ được | chờ nến đóng cửa giữ phía thuận xu thế (script chỉ xét vùng quanh `P1`; vùng EMA 34/89 xét thêm theo `chart-trend-filter`) |
| `TRIGGER` | nến cuối chạm vùng test và đóng cửa giữ phía thuận xu thế của `P1` | vào lệnh |
| `INVALID` | **phá hụt:** sau khi phá, một nến đóng cửa lùi quá vùng test lại (mua: dưới `P1 − 0.5 × ATR`; bán: trên `P1 + 0.5 × ATR`) [ADD]; hoặc đóng cửa vượt `P2` ngược xu thế; `BIAS` của khung chính đổi, hoặc hai khung xu hướng chính thành ngược nhau; hoặc **C2 đã hồi từ 80% quãng C1** (quy ước của người dùng, 28/12/2026: Down hỏng, không chờ phá, kể cả khi giá đã đóng cửa qua `P1`) | hủy. Sau phá hụt, một nến lại đóng cửa vượt `P1` là một lần phá mới (quay về `BROKEN`) |

Lệnh `chart_calc.py analyze` trả các trạng thái này cho cả hai thang (`B thang chi tiết`, `B thang chính`); điều kiện đổi `BIAS` thì đọc ở dòng `BIAS`.

**Đóng cửa qua `P1` nhưng còn trong vùng test lại thì chưa hủy:** đó vẫn là test lại bình thường. Ranh giới phá hụt là mép ngoài của vùng, vì retest hay đâm nhẹ qua mức rồi mới bật. Mốc 0.5 ATR là tham số [ADD], tính theo ATR ở thời điểm đọc nên có thể xê dịch chút ít.

- **Bảo thủ (khuyến nghị):** vào ở `TRIGGER`; dừng lỗ gần.
- **Chủ động:** vào ngay ở nến phá; dừng lỗ xa (dưới `P2`) nên **giảm khối lượng** theo `chart-risk-plan` [DOC tr.57, 59].
- Giá chạy luôn không quay lại test: không đuổi, vì RR đã xấu đi [ADD]. Tài liệu có nhắc "cứ phá cản thì ốp thêm" như một cách của giảng viên nhưng kèm cảnh báo cần tâm lý rất vững và chịu dừng lỗ liên tục [DOC tr.55]; bộ skill không khuyến nghị làm mặc định.

## Kế hoạch lệnh

- **Dừng lỗ:** dưới hỗ trợ gần nhất: đáy C2 (`P2`) hoặc ngay dưới mức vừa phá đã thành hỗ trợ [DOC tr.37]. Ví dụ trong tài liệu: ONTBTC dưới ≈0.00082, NULSBTC dưới ≈0.000317, STEEM vùng ≈0.00033. Hai phương án để so sánh [ADD]: **rộng** = vượt `P2` thêm 0.25×ATR (phía ngược xu thế); **chặt** = vượt mép ngoài vùng test (`P1` ± 0.5×ATR) thêm 0.25×ATR. Luôn ghi khoảng cách dừng lỗ theo % và theo ATR: chặt hơn 1 ATR của khung chính là dễ bị quét bởi nhiễu bình thường của một nến, dù RR đẹp trên giấy.
- **Chốt lời** (chỉ sau khi đã phá): các mức của chu kỳ theo `chart-fib-extension`: TP1 là mức gần nhất còn phía trước và đạt RR, TP2 là 261.8; giá đã qua hết thì chốt theo cản; chia phần, chốt 50% rồi dời dừng lỗ về điểm vào [DOC tr.16, 62–63].
- **Kiểm tra:** RR(TP1) ≥ 1:1 với dừng lỗ đã chọn, **tính sau phí và spread** (`chart-risk-plan`); mục tiêu nào RR < 1 thì bỏ (xem `chart-fib-extension`). Điểm vào tham chiếu là `P1` (vào khi test lại); điểm vào thực tế khác thì tính lại. Mức đã đạt trước đó mà còn nằm phía trước điểm vào thì dùng được, ghi rõ "đã đạt".
- **Giữ lệnh:** kèo kiểu này có thể phải ôm nhiều ngày (NULS: ít nhất 5 ngày [DOC tr.67]). Tài liệu không nói khung M1/M5 hợp hay không; các tham số của bộ skill chưa được hiệu chỉnh cho những khung đó [ADD]. Ví dụ của người dùng ở M5–M30 (có hình): `chart-playbook/references/entry-timing.md` (B2, B3).
- **Thời điểm vào:** nến kích hoạt là một nến đã đóng cửa chạm vùng test và giữ phía thuận xu thế của P1; chưa có nến đó thì chưa vào, và giá chạy luôn không quay lại test thì không đuổi (ví dụ D1, D2, C1 đến C4 ở `entry-timing.md`).
- Có thể dùng khung vào lệnh (crypto 1h; FX 15m) để canh thời điểm vào, còn extension vẽ một lần từ đầu chu kỳ trên khung lớn (crypto 1d, FX 4h) [DOC tr.16, 22; cách tìm đầu chu kỳ: ADD].

## Đầu ra

**Luôn kèm hình khi có nến (1.12.4)**, kể cả khi người dùng chỉ hỏi phá cản rồi vào được chưa: chỉ đọc chữ thì họ thấy rất khó hiểu. Lưu kết quả `chart_calc.py analyze --dir THU_MUC --symbol X --market spot|margin --tz 7 --json` ra `a.json` (UTF-8), rồi chạy `python -B -I THU_MUC_SKILLS/chart-playbook/scripts/render_chart.py auto --analysis a.json --dir THU_MUC --only primary` (vàng: `analyze_gold.py --render`). Xem lại hình, gửi cho người dùng, mỗi hình một câu nói nhìn vào đâu. Chi tiết: `chart-playbook/SKILL.md`, mục Hình minh họa.

```
SETUP B (LONG): state=RETEST_WAIT · H4 BIAS=LONG_ONLY
P0=100 · P1=140 · P2=120 · giá đã đóng cửa 143 > P1
extension (chu kỳ đã tái diễn C1): 1.0=160 · 1.618=184.72 · 2.618=224.72
bảo thủ: chờ về 140±1 rồi nến đóng cửa giữ > 140 → vào ~141; dừng lỗ 118 (16%) hoặc 137 nếu chấp nhận test chặt
vô hiệu nếu: H4 đóng cửa dưới vùng test lại 139 (phá hụt) hoặc dưới 120 (P2), hoặc H4 mất EMA 89
khối lượng: theo chart-risk-plan (dừng lỗ xa → giảm)
```

Bản bán, dữ liệu thật (BTCUSDT H4, nến đóng đến 15/12/2026 11:00 UTC+7; đây là ví dụ minh họa một thời điểm, không phải khuyến nghị):

```
SETUP B (SHORT): state=BROKEN (nến H4 đóng cửa 45191.16 < P1 45649.23 chính là nến phá) · BIAS=SHORT_ONLY (nếu được bán khống)
neo gần: P0=51100.24 · P1=45649.23 · P2=48745.12 · vùng test lại 45199–46100 (P1 ± 0.5 ATR, ATR H4 = 901)
mục tiêu: extension chu kỳ 1d (đỉnh 87396 → đáy C1 55130 → đỉnh C2 64603, đã phá 3/12): 100%=32337 · 161.8%=12397 (261.8% ra giá âm: bỏ); đáy cũ 40833 nằm trước TP1
dừng lỗ rộng 48970 (3.7 ATR): RR sau phí 0.1%/chiều: 100% = 3.87 · 161.8% = 9.72 → TP1 100%
dừng lỗ chặt 46325 (0.75 ATR, nhỏ hơn biên độ trung bình một nến H4, dễ bị quét): RR 17.2 / 43.2
H1 giá 4.1 ATR dưới EMA 34 → quá xa EMA: KHÔNG bán đuổi ở giá thị trường; chờ hồi về vùng test, nến H1 đóng cửa giữ dưới 45649
vô hiệu nếu: H4 đóng cửa trên 46100 (phá hụt; đóng cửa dưới 45649 lần nữa mới xét lại) hoặc trên 48745 (P2)
```

## Ví dụ từ tài liệu (số liệu ước tính từ hình, ghi nhãn rõ khi dùng)

- **ONTBTC (tr.31):** phá trendline giảm; vùng mua ≈0.00092–0.00094 (quanh EMA), dừng lỗ dưới ≈0.00082, TP1 ≈0.0011 (161.8), TP2 ≈0.00127 (261.8). RR khoảng 1:1.5 tới TP1 và 1:3 tới TP2; dừng lỗ cách khoảng 12%, vì vậy phải giảm khối lượng.
- **STEEM (tr.66):** vùng "múc" quanh EMA ≈0.00037, dừng lỗ ≈0.00033, mục tiêu 161.8 ≈0.000461; giá lên đúng mốc rồi đảo chiều.
- **NULSBTC (tr.67):** vùng mua ≈0.00035, dừng lỗ dưới ≈0.000317; giá chạm 161.8 (≈0.000411), lùi, rồi vượt hẳn 261.8 và xa hơn. Ví dụ cho thấy mục tiêu extension không phải điểm đảo chiều.
- **REQBTC (tr.17):** phá trendline giảm trên M15; học viên vẽ extension; giảng viên chấm "tốt lắm".

## Hạn chế cần nói rõ

Các kèo trên đều được chọn khi đã biết giá đi đâu. Không có thống kê tần suất giá quay lại test hay chạy luôn. Kiểm chứng trước khi tin.

## Liên quan

`chart-dow-structure`, `chart-trend-filter`, `chart-fib-extension`, `chart-risk-plan`; `chart-playbook/references/entry-timing.md` (thời điểm vào lệnh, kèm ví dụ có hình).
