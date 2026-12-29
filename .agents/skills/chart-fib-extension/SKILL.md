---
name: chart-fib-extension
description: "Đặt mục tiêu chốt lời bằng Fibonacci extension kiểu trend-based, vẽ một lần từ đầu chu kỳ (đầu chu kỳ, cuối C1 đầu tiên, cuối C2 đầu tiên) sau khi giá phá đỉnh hoặc đáy C1. Có cách tìm đầu chu kỳ, công thức giá từng mức 100/161.8/261.8, cách chia chốt lời từng phần, dời dừng lỗ về hòa vốn, kiểm tra RR, và cảnh báo không dùng extension để bắt đảo chiều. Dùng khi người dùng hỏi 'chốt lời ở đâu', 'target', 'mục tiêu giá', 'kéo Fibo mở rộng', 'neo Fibo ở đâu', 'có nên chốt ở 1.618 không', 'đặt TP thế nào', 'mức mở rộng của các cặp', hoặc khi lập kế hoạch lệnh có TP. EN: trend-based Fibonacci extension anchored at the start of the cycle, for profit targets and partial exits; never a reversal call."
metadata:
  version: "1.16.0"
  language: "vi, kèm tóm tắt EN"
  source: "Jesse Livermore Fibo.pdf, Bài 1B (tr.10-22) và ví dụ tr.31, 66-67, 70-72"
---

# Fibonacci extension: mục tiêu chốt lời

> **EN TL;DR.** Draw the trend-based extension ONCE per cycle, from the start of the cycle, on the higher frame (crypto 1d, FX 4h): P0 = the cycle extreme (highest peak of a downtrend, lowest low of an uptrend), P1 = end of the cycle's first C1, P2 = end of its first C2. Draw only after a candle closes beyond P1 (C1 has resumed); before that there is no extension at all: no levels, no RR, no line, not even inside an 'if it breaks' scenario. Target price = `P2 + L x (P1 - P0)` for L in {1, 1.618, 2.618}. A trade plan uses these levels only when the setup's own nearby low or high has also broken; the setup's local pivots give entry and stop, not targets. Otherwise the provisional target is nearby support or resistance. Compute RR for every level and DROP any target with RR below 1: the first target is the nearest level still ahead of entry that passes (100%, 161.8% or 261.8%), the second is 261.8% if it also passes; if price has already run through all of them, use nearby support or resistance instead; if levels are ahead but none passes, the setup is below standard. This applies to crypto (1d) and FX (4h) alike. Use the levels to take profit in parts, never to call reversals. Examples in the source are hindsight picks and some price runs through all levels, so plan for both outcomes.

**Nhãn nguồn:** [DOC tr.N] tài liệu gốc · [BASE] kiến thức nền · [ADD] bổ sung của người soạn.

**Khung:** neo theo **chu kỳ** trên khung lớn, tức khung bối cảnh (crypto 1d, FX 4h); cùng một quy tắc cho cả hai thị trường. Điểm xoay gần của setup trên khung chính (crypto 4h, FX 1h) chỉ dùng cho điểm vào, vùng test lại và dừng lỗ. Các ví dụ ghi H4 là bộ khung crypto.

## Vì sao có công cụ này, và vì sao phải dè chừng

Chốt lời là việc khó nhất; khi giá phá hết các cản cũ thì không còn đỉnh nào để làm mục tiêu, nên tài liệu dùng extension để có một điểm chốt "nhạy" theo tỷ lệ Fibo [DOC tr.10]. Tài liệu nói theo thống kê độ chính xác cao nhưng không đưa số, và mọi ví dụ đều nhìn lại sau khi biết kết quả. Giảng viên tự kể thắng liên tiếp bằng công cụ này rồi quá tự tin nên một năm sau thua nặng [DOC tr.13]. Hệ quả cho cách dùng: **đặt TP chia phần, đừng cược vào điểm đảo chiều**.

## Điều kiện vẽ

1. Có C1; 2. C2 điều chỉnh; 3. giá **phá đỉnh (hoặc đáy) C1 trước đó** để tiếp tục tạo C1 mới [DOC tr.10, 15]. Giá chưa phá thì chưa vẽ ("phá rồi vẽ") [DOC tr.21]. Tiêu chí "phá" bằng nến đóng cửa vượt P1 [ADD].
- **Chưa phá = C1 chưa tái diễn = chưa có extension:** không ghi mức, không tính RR, không vẽ đường, kể cả trong kịch bản "nếu phá rồi test lại". Mục tiêu tạm là cản gần nhất (điểm cuối C1, đỉnh hoặc đáy cũ): tài liệu coi chốt theo cản là cách thường dùng, extension dành cho lúc giá phá cản và tiếp tục C1 [DOC tr.10].
- **Vẽ một lần cho cả chu kỳ, từ đầu chu kỳ**, tại điểm xoay của sóng lớn [DOC tr.16, 22]. Xu thế giảm bắt đầu từ đỉnh cao nhất; kéo riêng trên nhịp rơi gần nhất là cách tài liệu đánh dấu SAI [DOC tr.21]. Không vẽ lại cho từng nhịp nhỏ để có mục tiêu gần hơn.
- **Kế hoạch cần cả hai lần phá** [ADD, cách ghép]: chu kỳ đã tái diễn C1 (nến khung lớn đóng cửa vượt P1 của chu kỳ) **và** đỉnh hoặc đáy gần của setup đã bị phá. Chu kỳ đã phá nhưng đỉnh, đáy gần chưa: hình khung lớn vẫn có các mức, còn kế hoạch chưa lấy TP từ extension. Đỉnh, đáy gần đã phá nhưng chu kỳ chưa: chốt theo cản.
- **Down đầu chu kỳ phải còn giá trị:** nhịp hồi đầu tiên (`P1`→`P2`) lấy lại từ 80% quãng `P0`→`P1` thì không kéo extension, chốt theo cản (quy ước của người dùng, 28/12/2026). `analyze` ghi trạng thái `DEEP_C2`, không có mức nào.
- Điểm neo phải rõ; không rõ thì thử khung khác hoặc chờ [DOC tr.18, 19]. Bỏ qua râu nến cực dài [DOC tr.21].

## Tìm đầu chu kỳ [ADD]

Tài liệu bảo vẽ từ đầu chu kỳ nhưng không định nghĩa đầu chu kỳ bằng số. Quy ước của bộ skill, `analyze` làm đúng như vậy và in ở mục "Chu kỳ" của báo cáo:

1. Trên khung lớn, đánh dấu các đợt mà bộ lọc EMA 34/89 báo UP hoặc DOWN. Đợt ngắn hơn 10 nến coi là nhiễu; các đợt cùng hướng liền nhau gộp làm một.
2. Chu kỳ hiện tại bắt đầu sau khi đợt **cùng hướng** trước đó kết thúc (đợt đứng trước nhịp ngược hướng chen giữa).
3. `P0` = đáy thấp nhất (tăng) hoặc đỉnh cao nhất (giảm) kể từ mốc đó.
4. `P1` = điểm xoay đầu tiên sau `P0` theo ngưỡng 3×ATR của khung lớn. `P2` = cực trị của nhịp hồi trước nến đầu tiên đóng cửa vượt `P1`.
5. Trạng thái: `NO_C1` (chưa hồi ngược đủ 3×ATR nên chưa có `P1`), `WAIT_BREAK` (chưa đóng cửa vượt `P1`), `CONFIRMED` (đã vượt, có mức), `DEEP_C2` (`P2` hồi từ 80%, không có mức). Dữ liệu chưa chứa đợt cùng hướng trước đó thì đầu chu kỳ có thể còn sớm hơn (báo cáo và hình ghi cảnh báo): tải thêm nến. FX cần giữ toàn bộ nến 4h (khoảng 3.000, `fetch_fx.py` làm sẵn); crypto thì 600 nến 1d cho cùng kết quả với 1.000 nến trong số đo ngày 18/12/2026. Không có khung lớn thì chưa xác định được chu kỳ, không kéo extension.
6. Người dùng chỉ một đầu chu kỳ khác: tính theo ba điểm họ đưa và nói rõ đó là neo của họ.

Ví dụ dữ liệu thật (BTCUSDT 1d, nến đóng đến 15/09/2026): chu kỳ tăng `P0` = 57.800 (1/7) · `P1` = 66.956 (21/7) · `P2` = 62.275 (1/8), nến đóng cửa vượt `P1` ngày 19/8 → 100% = 71.431 · 161.8% = 77.089 · 261.8% = 86.245. Đến 15/9 giá đã qua hai mức đầu.

## Điểm neo và công thức

- `P0` = đầu chu kỳ · `P1` = điểm kết thúc C1 đầu tiên của chu kỳ (đỉnh nếu tăng, đáy nếu giảm) · `P2` = điểm kết thúc C2 đầu tiên.
- `AB = P1 − P0` (có dấu, nên cùng công thức cho cả chiều tăng và giảm).
- **`giá(L) = P2 + L × AB`** với L ∈ {0.618, 1, 1.618, 2.618}; hiếm khi tới 3.618 hoặc 4.618 [DOC tr.10, 16].
- TradingView: công cụ *Trend-Based Fib Extension*, bỏ các mức 0.236/0.382/0.5/0.786 cho đỡ rối [DOC tr.15].

Kiểm chứng công thức với biểu đồ trong tài liệu: NULSBTC (tr.67) có `P2 = 0.0002933`, `AB = 0.0000729` → mức 1.618 = 0.00041125 và 2.618 = 0.00048414, khớp nhãn trên hình. ONTBTC (tr.31) có `P2 = 0.0008156`, `AB = 0.0001811` → 1.618 = 0.0011086, 2.618 = 0.0012897, khớp nhãn trên hình.

### Thao tác trên phần mềm [ADD]

| Bước | MT4 | TradingView |
|---|---|---|
| 1. Chọn công cụ | Insert → Fibonacci → Expansion | *Trend-Based Fib Extension* |
| 2. Đặt ba điểm | `P0` đầu chu kỳ → `P1` cuối C1 đầu tiên → `P2` cuối C2 đầu tiên | cùng thứ tự, bấm ba lần |
| 3. Chỉnh mức | có 61.8, 100, 161.8; thêm 261.8 trong thuộc tính | giữ 0.618, 1, 1.618, 2.618 |
| 4. Kiểm lại | mức 100 phải cách `P2` đúng bằng quãng `P0 → P1` | như MT4 |

Đừng nhầm với công cụ Retracement (2 điểm), dù nó cũng hiện được mức 161.8: hai công cụ cho mức giá khác nhau.

## Kế hoạch chốt lời

- Ba mục tiêu theo tài liệu: **100, 161.8, 261.8**; phổ biến nhất là 161.8 và 261.8; "ăn được tới 1.618 hay 2.618 cũng lồi mồm rồi" [DOC tr.16].
- **Chia phần:** chốt 50% khi có lãi rồi dời dừng lỗ về điểm vào; phần còn lại chạy tiếp [DOC tr.62–63].
- Mặc định đề xuất [ADD]: TP1 là mức gần nhất còn phía trước điểm vào và cho RR ≥ 1:1 trong {100, 161.8, 261.8}; TP2 = 261.8 cho phần còn lại (nếu nó chưa là TP1); các mốc ở giữa dùng để siết dừng lỗ.
- **Kiểm tra RR và lọc mục tiêu:** tính `RR(L) = (|giá(L) − vào| − phí) / (|vào − dừng lỗ| + phí)` cho từng mức, phí khứ hồi gồm phí sàn hoặc spread (`chart-risk-plan`). **Mức nào có RR < 1 thì bỏ, không dùng làm TP** (yêu cầu ≥ 1:1, ưu tiên 1:2) [DOC tr.36]. TP1 là mức gần nhất còn phía trước và đạt chuẩn, TP2 là 261.8% nếu đạt chuẩn và khác TP1 [ADD]. Ví dụ mua USDJPY vào 161.478, dừng lỗ 160.072 (nến đến 17/12/2026): mức 100% của chu kỳ = 162.227 chỉ có RR 0,51 sau spread 2 pip nên bỏ, TP1 là 161.8% = 166.031 (RR 3,18). Mức đã nằm sau điểm vào cũng không dùng. Không còn mức nào đạt chuẩn thì kèo chưa đủ chuẩn: đổi điểm vào, đặt dừng lỗ chặt hơn (và nói rõ nếu chặt hơn 1 ATR thì dễ bị quét bởi nhiễu), hoặc bỏ.
- **Giá đã qua hết cả ba mức** (sóng đã đi rất xa so với C1 đầu chu kỳ): không còn mục tiêu extension, chốt theo đỉnh hoặc đáy cũ gần nhất phía trước. Không hiếm: trong số đo ngày 18/12/2026, ở các mốc chu kỳ đã xác nhận, giá đã vượt 261.8% tại 28% số mốc Forex (4h) và 30% số mốc crypto (1d).
- **Mức đã đạt:** mức giá từng chạm kể từ nến phá ghi "(đã đạt)". Còn nằm phía trước điểm vào thì vẫn dùng được, nhưng nói rõ là đã chạm một lần.
- **C1 của chu kỳ quá lớn so với giá thì mức xa ra giá âm** (ví dụ chu kỳ giảm BTC 2026, mức 261.8%): mức giá ≤ 0 thì bỏ, không lấy neo nhịp gần thay vào.
- **Cản nằm trên đường đi:** liệt kê các điểm xoay lớn (thang chính) nằm giữa điểm vào và từng mục tiêu; mục tiêu nằm sau một cản lớn thì cân nhắc chốt một phần ngay trước cản đó [DOC tr.37 coi đỉnh/đáy cũ là nơi chốt; cách làm cụ thể: ADD].
- Thời gian giữ: ví dụ NULSBTC giữ ít nhất 5 ngày [DOC tr.67]. Tài liệu không nói khung nào hợp hay không; các tham số của bộ skill chưa hiệu chỉnh cho M1/M5 [ADD]. Ví dụ của người dùng dùng thang extension ngay trên M5 (`chart-playbook/references/entry-timing.md`, B2), neo ở nhịp M5 chứ không từ đầu chu kỳ trên khung lớn như quy tắc của skill này.

## Những điều không làm

- **Không bắt đảo chiều tại mức Fibo.** "Fibo extension dùng để tìm điểm chốt lời, không phải điểm đảo chiều; đừng bắt đỉnh bắt đáy; giá xuyên 2.618 về 3.618, 4.618 là bể nợ" [DOC tr.18]. Ví dụ NULSBTC (tr.67): chạm 1.618, lùi lại rồi vượt hẳn 2.618–4.236.
- **Không dùng extension để đoán đáy rồi mua dần** (học viên mua 40% ở 1.618 và 60% ở 2.618 trên BNBBTC, tr.17): mục đích sai.
- **Không coi nhiều Fibo trùng nhau là bảo đảm.** Vùng trùng của hai extension (sóng lớn và sóng nhỏ) được giảng viên coi là nhạy hơn (BTC 5.6k–5.7k, tr.72), nhưng đây là suy luận chưa kiểm chứng.
- **Không tin tuyệt đối:** với ≥10 mức Fibo, giá lúc nào cũng gần một mức nào đó nên rất dễ "trúng" do ngẫu nhiên; đo xem extension có tốt hơn mức ngẫu nhiên không trước khi tin [ADD].

## Đầu ra

**Luôn kèm hình khi có nến (1.12.4)**, kể cả khi người dùng chỉ hỏi chốt lời ở đâu: chỉ đọc chữ thì họ thấy rất khó hiểu. Lưu kết quả `chart_calc.py analyze --dir THU_MUC --symbol X --market spot|margin --tz 7 --json` ra `a.json` (UTF-8), rồi chạy `python -B -I THU_MUC_SKILLS/chart-playbook/scripts/render_chart.py auto --analysis a.json --dir THU_MUC --only primary,context` (vàng: `analyze_gold.py --render`). Xem lại hình, gửi cho người dùng, mỗi hình một câu nói nhìn vào đâu. Chi tiết: `chart-playbook/SKILL.md`, mục Hình minh họa.

```
EXTENSION: chu kỳ tăng (khung lớn) · P0=100 · P1=140 · P2=120 (nến khung lớn đã đóng cửa > 140)
AB=40 → 0.618=144.72 · 1.0=160.00 · 1.618=184.72 · 2.618=224.72
setup khung chính: đỉnh gần đã phá · vào 138 · dừng lỗ 118 (14.5%) → RR trước phí: 160 = 1.10 · 184.72 = 2.34 · 224.72 = 4.34
kế hoạch: chốt 50% ở 160 (hoặc 184.72), dời dừng lỗ về 138; phần còn lại tới 224.72
cảnh báo: dừng lỗ xa → giảm khối lượng; các mức là mục tiêu, không phải điểm đảo chiều
```

Đỉnh, đáy gần chưa phá thì viết như sau (BTCUSDT, nến đóng đến 18/12/2026 11:00 UTC+7):

```
EXTENSION (chu kỳ giảm 1d): P0=87396 (21/9) · P1=55130 (21/11) · P2=64603 (23/11), đã phá ngày 3/12 → 100%=32337 · 161.8%=12397
kế hoạch 4h: chưa dùng — chưa có nến H4 nào đóng cửa dưới đáy gần 42507 (C1 gần chưa tái diễn)
mục tiêu tạm theo cản: đáy 42507 (bán khi hồi ở 45116, dừng lỗ 46778 → RR ≈ 1.4 sau phí 0.1%/chiều)
chờ: một nến H4 đóng cửa dưới 42507, lúc đó mới lấy mục tiêu từ chu kỳ
```

Bản bán đã phá cả hai, dữ liệu thật (BTCUSDT, nến đóng đến 15/12/2026 11:00 UTC+7), kèm lọc mục tiêu:

```
EXTENSION (chu kỳ giảm 1d): P0=87395.67 · P1=55130.00 · P2=64603.12 (nến 1d đóng cửa dưới P1 ngày 3/12)
AB=−32265.67 → 61.8%=44663 (đã đạt) · 100%=32337 · 161.8%=12397 (261.8% ra giá âm: bỏ)
setup 4h: đáy gần 45649.23 đã thủng (nến H4 đóng 45191.16), đỉnh C2 gần 48745.12
vào 45649 (test lại) · dừng lỗ 48970 (7.28% = 3.7 ATR) → RR sau phí 0.1%/chiều: 100%=3.87 · 161.8%=9.72
kế hoạch: TP1 = 100% (32337), chốt 50% rồi dời dừng lỗ về điểm vào; phần còn lại theo cản
cản trên đường đi: đáy cũ 40833 nằm trước TP1 → cân nhắc chốt một phần ngay trên 40833
```

## Ví dụ từ tài liệu

Vàng khung ngày (tr.11–13), ADABTC D1 (tr.13), ETHUSDT (tr.14), BTCUSDT H4 (tr.14), ONTBTC (tr.31), STEEM (tr.66), NULSBTC (tr.67), BTCUSDT D1 (tr.70), BTC Elliott (tr.72). Các ví dụ giá đảo chiều đúng mốc đều là nhìn lại; NULSBTC là ví dụ giá chạy xuyên mốc. Số liệu ở `chart-playbook/references/worked-examples.md`.

## Mức mở rộng của nhiều cặp (quét bằng máy)

```
python -B -I THU_MUC_SKILLS/chart-playbook/scripts/quet_ky_thuat.py --loai fibo-mo-rong [--pairs EUR/USD,XAUUSD]
```

Lấy đúng chu kỳ của `chart_calc.py` (neo từ đầu chu kỳ trên khung bối cảnh: FX 4h, vàng 1d; chỉ sau khi đã phá đỉnh, đáy C1). Chưa phá thì bảng ghi "chờ phá đỉnh/đáy cũ", không có mức nào. Bảng chỉ nêu các mức còn ở phía trước giá; hình đánh dấu ba điểm neo 0, 1, 2 và mức kế tiếp. Extension là chỗ chốt lời, không phải điểm đảo chiều.

## Liên quan

`chart-dow-structure`, `chart-setup-breakout-retest` (setup dùng extension làm TP), `chart-risk-plan` (khối lượng và chia phần).
