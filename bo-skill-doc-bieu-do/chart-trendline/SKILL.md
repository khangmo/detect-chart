---
name: chart-trendline
description: "Vẽ và kiểm tra đường xu hướng (trendline) theo cách bộ skill dò được bằng máy: trong xu hướng tăng là đường nối các đỉnh thấp dần của nhịp hồi (trong xu hướng giảm là các đáy cao dần), bắt đầu từ đỉnh neo, tối thiểu 3 điểm chạm trong dung sai theo ATR, đủ dốc, không nến nào đóng cửa vượt đường trước khi phá, cắt râu bất thường; khi nào coi là bị phá (nến đóng cửa vượt đường, râu không tính), khi nào đường mất ý nghĩa; quan hệ với setup B và mẫu TPS. Dùng khi người dùng hỏi 'vẽ trendline thế nào', 'đường xu hướng đi qua đâu', 'phá trendline chưa', 'trendline có hợp lệ không', 'phá trend', hoặc trước khi dùng phá trendline làm tín hiệu vào lệnh. EN: how the bundle draws and validates a descending or ascending trendline and decides that it is broken."
metadata:
  version: "1.12.4"
  language: "vi, kèm tóm tắt EN"
  source: "Jesse Livermore Fibo.pdf tr.17, 25, 31, 37, 67 (phá trendline là một cách vào lệnh, ví dụ REQBTC, ONTBTC, NULSBTC; tài liệu không dạy cách vẽ); cách đo là [ADD]"
---

# Đường xu hướng (trendline): cách vẽ và khi nào coi là bị phá

> **EN TL;DR.** The course names a trendline break as one of three entry methods and shows examples [DOC tr.17, 25, 31, 37, 67] but never teaches how to draw the line, so the rules here are the bundle's own [ADD]. A pullback line in an uptrend runs from the anchor high (the highest high before the pullback) through lower highs; it needs at least 3 touches (each swing high within 0.35 ATR of the line), must fall at least 2 ATR from the anchor to the last touch, must not have any candle close above it (more than 0.10 ATR) or any high above the anchor before the break, and abnormal wicks (more than 1 ATR beyond the body) are clipped first. The last touch must be within 24 bars of the break (or of now). A break is a candle that closes above the line (plus 0.05 ATR); wicks do not count. Downtrend: mirror (ascending line through higher lows). `chart-playbook/scripts/tps.py explain` shows, for any pair and candle, which lines were tried and why each was rejected.

**Nhãn nguồn:** [DOC tr.N] tài liệu gốc · [BASE] kiến thức nền · [ADD] bổ sung của người soạn.

## Vì sao cần skill này

Tài liệu liệt kê phá trendline cạnh phá cản Dow và vùng giá trị EMA như ba cách vào lệnh [DOC tr.25, 37], và có ví dụ phá trendline giảm (REQBTC tr.17, ONTBTC tr.31, NULSBTC tr.67), nhưng **không nói vẽ đường thế nào**. Trendline vốn chủ quan: hai người vẽ hai đường khác nhau trên cùng biểu đồ. Bộ skill chọn một cách đo cố định để mọi kết luận "đã phá trendline" tái lập được và kiểm được bằng máy; cách đo là [ADD], không phải chân lý. Nó phục vụ biến thể phá trendline của `chart-setup-breakout-retest` và mẫu `chart-setup-tps`.

## Quy tắc vẽ (đường xu hướng giảm của nhịp hồi trong xu hướng tăng; bán là ảnh gương)

1. **Đỉnh neo:** đỉnh cao nhất trước nhịp hồi (một trong 4 đỉnh cao nhất của 160 nến gần nhất). Từ đây đường đi xuống qua các đỉnh thấp dần.
2. **Điểm xoay:** đỉnh xoay lấy từ zigzag với ngưỡng đảo chiều 1.5 ATR của khung đang đọc (cùng ý với điểm xoay ở `chart-dow-structure`, nhưng ngưỡng nhỏ hơn vì đường nằm trong một nhịp hồi).
3. **Điểm chạm:** đỉnh xoay cách đường không quá 0.35 ATR. Cần **ít nhất 3 điểm chạm** kể cả đỉnh neo; hai điểm chỉ là một đoạn thẳng, không có gì để kiểm. Hai điểm đầu cách nhau từ 4 nến.
4. **Đủ dốc:** từ đỉnh neo xuống điểm chạm cuối giảm ít nhất 2 ATR. Đường gần như nằm ngang là cản ngang, không phải trendline.
5. **Đường còn nguyên:** trước khi phá, không nến nào đóng cửa trên đường quá 0.10 ATR, và không đỉnh nào cao hơn đỉnh neo quá 0.25 ATR (neo không còn là đỉnh của nhịp hồi thì thôi).
6. **Râu bất thường bị cắt:** râu dài hơn 1 ATR quá thân nến (cú giật tin tức, flash) không dùng để dựng đường hay làm điểm chạm; tài liệu gốc cũng dặn bỏ qua râu bất thường khi kéo Fibo [DOC tr.21, 31].
7. **Còn tươi:** điểm chạm cuối cách nến phá (hoặc cách hiện tại nếu chưa phá) tối đa 24 nến; đường cũ hơn thế không còn đại diện cho nhịp hồi hiện tại.
8. **Nhịp hồi có thật:** độ hồi không quá 100% đợt đi trước (quá thì không còn là nhịp hồi trong xu hướng tăng).

Nhiều đường cùng thỏa thì lấy đường có trạng thái xa nhất trong chuỗi (đã kích hoạt trước đã phá, đã phá trước đang chờ), rồi mới nhất, rồi nhiều điểm chạm nhất.

## Khi nào coi là bị phá, và khi nào đường hết ý nghĩa

- **Phá = một nến đóng cửa trên đường cộng 0.05 ATR.** Râu vượt đường không phải phá; nến đang chạy không phải phá (`chart-playbook`: chỉ nến đã đóng) [DOC tr.6, 40].
- Phá chưa phải điểm vào: theo quy tắc phá cản của bộ skill, vào sau khi giá **quay lại test** mức vừa phá và giữ được (`chart-setup-breakout-retest` [DOC tr.25]); TPS đòi thêm hình thành Dow (`chart-setup-tps`).
- **Phá hụt:** sau khi phá mà nến đóng cửa quay lại dưới đáy vùng test thì đường hết ý nghĩa; một nến phá mới là một lần phá mới.
- **Đường không dùng được khi:** có ít hơn 3 điểm chạm, quá thoải, đã bị đóng cửa vượt trước đó, đã quá 24 nến kể từ điểm chạm cuối, hoặc giá đã chạy quá xa (không đuổi, `chart-trend-filter`).
- Chỉ dùng phá trendline theo hướng mà bộ lọc xu hướng cho phép (phá đường giảm của nhịp hồi khi 4h tăng). Phá theo hướng ngược 4h (phá đường tăng để bán khi 4h đang tăng) là đánh ngược xu thế, nguồn thua lỗ lớn mà tài liệu cảnh báo [DOC tr.40].

## Cách kiểm bằng máy

```
python -B -I THU_MUC_SKILLS/chart-playbook/scripts/tps.py explain --dir THU_MUC_CAP [--at "2026-11-03 14:30"]
```

In bộ lọc 4h, rồi mọi cặp (đỉnh neo, điểm chạm thứ hai) đã thử, mới nhất trước, kèm lý do bị loại (thiếu điểm chạm, quá thoải, đã bị đóng cửa vượt, nhịp hồi quá sâu...) hoặc trạng thái nếu hợp lệ. `tps.py detect --json` trả về `line.touches` (giờ mở nến UTC và giá từng điểm chạm), `line.slope_per_bar`, `line.anchor`. Ngưỡng nằm ở `PARAMS` của `tps.py`; đổi bằng `--params` và nói với người dùng đã đổi gì.

**Luôn kèm hình khi có nến (1.12.4):** `python -B -I THU_MUC_SKILLS/chart-playbook/scripts/scan_tps.py --pairs CẶP --out-dir THU_MUC --no-fetch --render` (nến nằm ở `THU_MUC/<CẶP>/`) vẽ đường, hộp và mức Dow khi có đường hợp lệ. Không có đường hợp lệ thì vẽ khung 15m bằng `render_chart.py auto --only entry` rồi nói vì sao không kẻ được đường (`chart-playbook/SKILL.md`, mục Hình minh họa).

## Khi người dùng tự vẽ

Người dùng đưa trendline của họ (hai điểm giá, hoặc ảnh có đường) thì dùng đường của họ để trả lời "phá chưa", nhưng nói rõ khác biệt với cách đo của bộ skill (số điểm chạm, râu, độ dốc) khi kết quả khác nhau. Không vẽ gì lên biểu đồ đang mở của họ.

## Những điều không làm

- **Không nối hai điểm rồi gọi là trendline.** Dưới 3 điểm chạm là chưa đủ bằng chứng.
- **Không coi râu vượt đường là phá.**
- **Không vẽ lại đường sau khi biết kết quả cho "đẹp".** Đường chỉ được xác định bằng nến đã có tại thời điểm đó.
- **Không dùng phá trendline một mình làm tín hiệu vào lệnh.** Cần bộ lọc xu hướng và điểm vào theo `chart-setup-breakout-retest` hoặc `chart-setup-tps`; backtest cơ học của bộ quy tắc chưa thấy lợi thế.

## Tệp đi kèm

- `chart-playbook/scripts/tps.py` (dựng đường, `explain`, `detect`), `chart-playbook/references/rules-spec.yaml` (mục `tps`, tham số), `chart-playbook/references/glossary.md`.
- Skill liên quan: `chart-setup-tps`, `chart-setup-breakout-retest`, `chart-dow-structure`, `chart-trend-filter`.
- `evals/`: hai tình huống (nói đúng quy tắc vẽ và phá; từ chối coi hai điểm hoặc râu là trendline bị phá).
