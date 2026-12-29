---
name: chart-trendline
description: "Vẽ và kiểm tra đường xu hướng (trendline) theo cách bộ skill dò được bằng máy: trong xu hướng tăng là đường nối các đỉnh thấp dần của nhịp hồi (trong xu hướng giảm là các đáy cao dần), bắt đầu từ đỉnh neo, từ 2 điểm chạm trong dung sai theo ATR, đủ dốc, không nến nào đóng cửa vượt đường trước khi phá, cắt râu bất thường; khi nào coi là bị phá (nến đóng cửa vượt đường, râu không tính), khi nào đường mất ý nghĩa; quan hệ với setup B và mẫu TPS. Dùng khi người dùng hỏi 'vẽ trendline thế nào', 'đường xu hướng đi qua đâu', 'phá trendline chưa', 'trendline có hợp lệ không', 'phá trend', hoặc trước khi dùng phá trendline làm tín hiệu vào lệnh. Cũng dùng khi người dùng muốn học kẻ tay từng bước, hoặc nhờ 'vẽ trendline H1, H4 cho cặp X' (scripts/trendline.py), hay 'cặp nào vừa phá trendline' (scripts/quet_ky_thuat.py). EN: how the bundle draws and validates a descending or ascending trendline and decides that it is broken."
metadata:
  version: "1.16.1"
  language: "vi, kèm tóm tắt EN"
  source: "Jesse Livermore Fibo.pdf tr.17, 25, 31, 37, 67 (phá trendline là một cách vào lệnh, ví dụ REQBTC, ONTBTC, NULSBTC; tài liệu không dạy cách vẽ); cách đo là [ADD]"
---

# Đường xu hướng (trendline): cách vẽ và khi nào coi là bị phá

> **EN TL;DR.** The course names a trendline break as one of three entry methods and shows examples [DOC tr.17, 25, 31, 37, 67] but never teaches how to draw the line, so the rules here are the bundle's own [ADD]. A pullback line in an uptrend runs from the anchor high (the highest high before the pullback) through lower highs; it needs at least 2 touches (the user's call; each swing high within 0.35 ATR of the line, more touches means a better tested line), must fall at least 2 ATR from the anchor to the last touch, must not have any candle close above it (more than 0.10 ATR) or any high above the anchor before the break, and abnormal wicks (more than 1 ATR beyond the body) are clipped first. The last touch must be within 24 bars of the break (or of now). A break is a candle that closes above the line (plus 0.05 ATR); wicks do not count. Downtrend: mirror (ascending line through higher lows). The same construction is used by TPS, by `trendline.py` (drawing) and by `quet_ky_thuat.py` (scan every pair for breaks, with lenient entry suggestions that the user judges). `chart-playbook/scripts/tps.py explain` shows, for any pair and candle, which lines were tried and why each was rejected.

**Nhãn nguồn:** [DOC tr.N] tài liệu gốc · [BASE] kiến thức nền · [ADD] bổ sung của người soạn.

## Vì sao cần skill này

Tài liệu liệt kê phá trendline cạnh phá cản Dow và vùng giá trị EMA như ba cách vào lệnh [DOC tr.25, 37], và có ví dụ phá trendline giảm (REQBTC tr.17, ONTBTC tr.31, NULSBTC tr.67), nhưng **không nói vẽ đường thế nào**. Trendline vốn chủ quan: hai người vẽ hai đường khác nhau trên cùng biểu đồ. Bộ skill chọn một cách đo cố định để mọi kết luận "đã phá trendline" tái lập được và kiểm được bằng máy; cách đo là [ADD], không phải chân lý. Nó phục vụ biến thể phá trendline của `chart-setup-breakout-retest` và mẫu `chart-setup-tps`.

## Kẻ tay từng bước

Dành cho người tự kẻ trên biểu đồ. Không cần đo ATR: kẻ **tương đối**, rồi để nến đóng cửa quyết định.

1. **Xem đang là chu kỳ nào** (`chart-dow-structure`). Đáy cao dần là chu kỳ tăng: kẻ đường **dưới các đáy**. Đỉnh thấp dần là chu kỳ giảm: kẻ đường **trên các đỉnh**. Không rõ (đi ngang) thì dùng cản ngang, đừng kẻ.
2. **Chọn hai điểm:** hai đỉnh (hoặc hai đáy) rõ nhất và gần hiện tại nhất, cách nhau vài chục nến trở xuống nhưng không sát nhau (từ khoảng 8 nến).
3. **Nối và bỏ râu bất thường:** một cái râu dài đơn lẻ đâm qua đường thì bỏ qua. Nhưng giữa hai điểm không được có nến **đóng cửa** vượt đường; có thì đường sai, chọn điểm khác.
4. **Đếm điểm chạm:** **2 điểm là đủ để kẻ** (người dùng bộ skill chốt ngày 28/12/2026). Giá chạm lần thứ 3 và bật ra thì đường được kiểm thêm một lần, đáng tin hơn.
5. **Chờ phá:** một nến đóng cửa hẳn sang bên kia đường. Râu vượt không tính.
6. **Quyết định:** xem bảng hai loại đường bên dưới. Muốn vào thì chờ giá quay lại thử; dừng lỗ sau cản gần nhất, mục tiêu ở vùng cản kế tiếp.

| Số điểm chạm | Đọc đường | Vào lệnh |
|---|---|---|
| 2 | đủ để kẻ và canh phá, chưa được kiểm lần nào | vẫn cần bộ lọc xu hướng và điểm test lại |
| từ 3 | đã được giá kiểm, đáng tin hơn | như trên |

## Hai loại đường, hai công dụng

| Đường | Ví dụ khi khung 4h đang tăng | Phá đường thì |
|---|---|---|
| **Đường nhịp hồi** (ngược chiều 4h) | đường trên các đỉnh thấp dần của nhịp điều chỉnh | phá lên: canh mua sau khi test lại |
| **Đường dọc xu hướng** (cùng chiều 4h) | đường dưới các đáy cao dần | phá xuống: **cảnh báo** đà tăng yếu, siết dừng lỗ hoặc thoát lệnh mua; **không** mở lệnh bán khi 4h còn tăng |

Khung 4h giảm là ảnh gương. Muốn đánh đảo chiều phải đợi bộ lọc 4h đổi hướng.

Cách kẻ hai điểm và đường dọc xu hướng tham khảo video "Trendline – Đường xu hướng" của HEALER Financial (đọc qua phụ đề tự động); video vào ngay khi phá và kẻ được cả hai chiều, còn bộ skill giữ quy tắc chờ test lại và không đánh ngược 4h [ADD]. Chưa có thống kê.

## Vẽ bằng máy trên H4, H1, 15m để so

```
python -B -I THU_MUC_SKILLS/chart-playbook/scripts/trendline.py --pairs EUR/USD,XAUUSD [--frames h4,h1,m15]
python -B -I THU_MUC_SKILLS/chart-playbook/scripts/trendline.py --csv nen.csv --name BTCUSDT
```

Mỗi khung một hình trong `trendline/<ngày-giờ>/`: mỗi phía nhiều nhất một đường (ưu tiên đường vừa phá còn hiệu lực, rồi đường còn nguyên gần giá), vòng tròn là điểm chạm, tam giác đỏ là nến phá; chữ in ra nói đường còn nguyên, đã phá, đã test hay phá hụt, và là loại nào so với bộ lọc H4. Đường được dựng **đúng như TPS** (`tps.py`, bộ đo chung `ky_thuat.py`), nên hai bên không kẻ hai kiểu; chỉ khác là lệnh này vẽ cả đường dọc xu hướng và thử mọi đỉnh làm đỉnh neo (TPS chỉ thử 4 đỉnh cao nhất). Nến đứng im (cao bằng thấp, hay gặp ngày lễ) bị bỏ, TPS cũng vậy (từ 1.15.1). Bộ lọc trong lệnh này chỉ xét giá so với EMA 34/89 của H4, chưa phải BIAS đầy đủ 4h + 1h.

**Tập kẻ:** tự kẻ trước trên biểu đồ của mình, rồi mới mở hình của máy. Lệch thì xem lệch ở điểm chọn, ở râu, hay ở số điểm chạm. Máy cũng chỉ là một cách đo, không phải đáp án đúng duy nhất.

## Quy tắc đo (TPS, lệnh vẽ và lệnh khảo sát dùng chung; viết cho đường giảm của nhịp hồi trong xu hướng tăng, bán là ảnh gương)

1. **Đỉnh neo:** đỉnh cao nhất trước nhịp hồi (TPS: một trong 4 đỉnh xoay cao nhất của 160 nến gần nhất; hai lệnh kia thử mọi đỉnh xoay). Từ đây đường đi xuống qua các đỉnh thấp dần.
2. **Điểm xoay:** đỉnh xoay lấy từ zigzag với ngưỡng đảo chiều 1.5 ATR của khung đang đọc (cùng ý với điểm xoay ở `chart-dow-structure`, nhưng ngưỡng nhỏ hơn vì đường nằm trong một nhịp hồi).
3. **Điểm chạm:** đỉnh xoay cách đường không quá 0.35 ATR. Cần **ít nhất 2 điểm chạm** kể cả đỉnh neo (người dùng chốt: không bắt buộc 3). Hai điểm đầu cách nhau từ 4 nến.
4. **Đủ dốc:** từ đỉnh neo xuống điểm chạm cuối giảm ít nhất 2 ATR. Đường gần như nằm ngang là cản ngang, không phải trendline.
5. **Đường còn nguyên:** trước khi phá, không nến nào đóng cửa trên đường quá 0.10 ATR, và không đỉnh nào cao hơn đỉnh neo quá 0.25 ATR (neo không còn là đỉnh của nhịp hồi thì thôi).
6. **Râu bất thường bị cắt:** râu dài hơn 1 ATR quá thân nến (cú giật tin tức, flash) không dùng để dựng đường hay làm điểm chạm; tài liệu gốc cũng dặn bỏ qua râu bất thường khi kéo Fibo [DOC tr.21, 31].
7. **Còn tươi:** điểm chạm cuối cách nến phá (hoặc cách hiện tại nếu chưa phá) tối đa 24 nến; đường cũ hơn thế không còn đại diện cho nhịp hồi hiện tại.
8. **Nhịp hồi có thật** (TPS và khảo sát): độ hồi không quá 100% đợt đi trước (quá thì không còn là nhịp hồi trong xu hướng tăng). Lệnh vẽ bỏ điều kiện này để vẽ được cả đường dọc xu hướng.

Nhiều đường cùng thỏa thì lấy đường có trạng thái xa nhất trong chuỗi (đã kích hoạt trước đã phá, đã phá trước đang chờ), rồi mới nhất, rồi nhiều điểm chạm nhất.

## Khảo sát các cặp và tìm điểm vào (không đòi đủ mọi yếu tố)

Người dùng hỏi "cặp nào vừa phá trendline", "cặp nào đang có trendline", hay nhờ tìm điểm vào theo phá trendline:

```
python -B -I THU_MUC_SKILLS/chart-playbook/scripts/quet_ky_thuat.py --loai trendline,pha-trendline [--pairs EUR/USD,GBPJPY] [--frames 1h,15m]
```

Chạy từ thư mục làm việc của người dùng; kết quả ở `ky-thuat/<ngày-giờ>/` (`index.html` có bảng và hình bấm phóng to, `khao-sat.md`). Bảng điểm vào liệt kê **mọi** cú phá mới (trong 8 nến): vào ở giá đóng cửa nến phá, dừng lỗ sau đáy (đỉnh) gần nhất, mục tiêu là đỉnh (đáy) cũ, RR đã trừ spread; cột *Thuận xu hướng* chỉ để cân nhắc, không lọc. Khác TPS: TPS đòi đủ mọi yếu tố (`chart-tps-scan`), lệnh này thì không. Đọc hình trước khi gửi và nói rõ đây là kịch bản, chưa backtest.

## Khi nào coi là bị phá, và khi nào đường hết ý nghĩa

- **Phá = một nến đóng cửa trên đường cộng 0.05 ATR.** Râu vượt đường không phải phá; nến đang chạy không phải phá (`chart-playbook`: chỉ nến đã đóng) [DOC tr.6, 40].
- Phá chưa phải điểm vào: theo quy tắc phá cản của bộ skill, vào sau khi giá **quay lại test** mức vừa phá và giữ được (`chart-setup-breakout-retest` [DOC tr.25]); TPS đòi thêm hình thành Dow (`chart-setup-tps`).
- **Nhịp hồi quá sâu:** phá đường sau nhịp hồi lấy lại từ 80% đợt đi trước không được tính là điểm vào (quy ước của người dùng, 28/12/2026); khảo sát `quet_ky_thuat.py` loại và liệt kê riêng. Đường vẫn vẽ để xem.
- **Phá hụt:** sau khi phá mà nến đóng cửa quay lại dưới đáy vùng test thì đường hết ý nghĩa; một nến phá mới là một lần phá mới.
- **Đường không dùng được khi:** có ít hơn 2 điểm chạm, quá thoải, đã bị đóng cửa vượt trước đó, đã quá 24 nến kể từ điểm chạm cuối, hoặc giá đã chạy quá xa (không đuổi, `chart-trend-filter`).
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

- **Không nói đường 2 điểm là chắc chắn:** nêu số điểm chạm để người dùng tự cân.
- **Không coi râu vượt đường là phá.**
- **Không vẽ lại đường sau khi biết kết quả cho "đẹp".** Đường chỉ được xác định bằng nến đã có tại thời điểm đó.
- **Không gọi phá trendline một mình là tín hiệu đạt chuẩn.** Lệnh khảo sát vẫn nêu điểm vào cho mọi cú phá vì người dùng muốn tự quyết, nhưng phải nói rõ thiếu gì (ngược xu hướng, chưa test lại, RR dưới 1); kèo đúng quy tắc thì theo `chart-setup-breakout-retest` hoặc `chart-setup-tps`. Backtest cơ học chưa thấy lợi thế.

## Tệp đi kèm

- `chart-playbook/scripts/quet_ky_thuat.py` (khảo sát các cặp, điểm vào; `selftest`), `chart-playbook/scripts/ky_thuat.py` (bộ đo chung), `chart-playbook/scripts/trendline.py` (vẽ H4, H1, 15m; `selftest`), `chart-playbook/scripts/tps.py` (dựng đường, `explain`, `detect`), `chart-playbook/references/rules-spec.yaml` (mục `tps`, tham số), `chart-playbook/references/glossary.md`.
- Skill liên quan: `chart-setup-tps`, `chart-setup-breakout-retest`, `chart-dow-structure`, `chart-trend-filter`.
- `evals/`: hai tình huống (nói đúng quy tắc vẽ và phá; từ chối coi hai điểm hoặc râu là trendline bị phá).
