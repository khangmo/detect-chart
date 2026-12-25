---
name: chart-trendline
description: "Vẽ và kiểm tra đường xu hướng (trendline) theo cách bộ skill dò được bằng máy: trong xu hướng tăng là đường nối 2 đỉnh (trong xu hướng giảm là 2 đáy) của nhịp hồi, không được đâm xuyên qua nến nào cho tới đúng nến phá; khi nào coi là bị phá (nến đóng cửa vượt đường, râu không tính), khi nào đường hết ý nghĩa; quan hệ với setup B và mẫu TPS. Dùng khi người dùng hỏi 'vẽ trendline thế nào', 'đường xu hướng đi qua đâu', 'phá trendline chưa', 'trendline có hợp lệ không', 'phá trend', hoặc trước khi dùng phá trendline làm tín hiệu vào lệnh. EN: how the bundle draws a trendline through two pullback swings without cutting any candle, and decides that it is broken."
metadata:
  version: "1.13.0"
  language: "vi, kèm tóm tắt EN"
  source: "Jesse Livermore Fibo.pdf tr.17, 25, 31, 37, 67 (phá trendline là một cách vào lệnh, ví dụ REQBTC, ONTBTC, NULSBTC; tài liệu không dạy cách vẽ); hai đỉnh và không cắt nến là luật người dùng chốt ngày 25/12/2026; số đo là [ADD]"
---

# Đường xu hướng (trendline): cách vẽ và khi nào coi là bị phá

> **EN TL;DR.** The course names a trendline break as one of three entry methods and shows examples [DOC tr.17, 25, 31, 37, 67] but never teaches how to draw the line. The user's rule: two swing points are enough, but the line must not cut through any candle before the candle that breaks it. In an uptrend pullback it joins a swing high to a later, lower swing high; no candle body may cross it (wicks may poke at most 0.2 ATR) until one candle closes above it. That break must come after the pullback low, and price must not close back far below it. Downtrend: mirror, through two swing lows. `chart-playbook/scripts/tps.py explain` shows the line found for any candle.

**Nhãn nguồn:** [DOC tr.N] tài liệu gốc · [BASE] kiến thức nền · [ADD] bổ sung của người soạn.

## Vì sao cần skill này

Tài liệu liệt kê phá trendline cạnh phá cản Dow và vùng giá trị EMA như ba cách vào lệnh [DOC tr.25, 37], và có ví dụ phá trendline giảm (REQBTC tr.17, ONTBTC tr.31, NULSBTC tr.67), nhưng **không nói vẽ đường thế nào**. Trendline vốn chủ quan. Bộ skill chọn một cách đo cố định để mọi kết luận "đã phá trendline" tái lập được và kiểm được bằng máy. Nó phục vụ biến thể phá trendline của `chart-setup-breakout-retest` và mẫu `chart-setup-tps`.

## Quy tắc vẽ (đường giảm của nhịp hồi trong xu hướng tăng; bán là ảnh gương)

1. **Hai đỉnh là đủ:** một đỉnh của nhịp hồi (từ đỉnh neo trở đi, trước đáy hồi) và một đỉnh thấp hơn phía sau, cách nhau ít nhất 6 nến, chênh ít nhất 0.4 ATR. Đỉnh ở đây là đỉnh nhìn thấy được: cao hơn 2 nến mỗi bên. [2 điểm: người dùng; ngưỡng: ADD]
2. **Không đâm xuyên qua giá:** từ đỉnh thứ nhất tới nến phá, không thân nến nào vượt qua đường (dung sai 0.05 ATR), râu chỉ được lố tối đa 0.2 ATR. Đường cắt qua nến là đường sai, kể cả khi đi qua đúng hai đỉnh. [người dùng; dung sai: ADD]
3. **Phá = một nến đóng cửa trên đường cộng 0.05 ATR.** Râu vượt không phải phá; nến đang chạy không phải phá [DOC tr.6, 40].
4. **Cú phá phải đúng lúc:** xảy ra sau đáy hồi và sau đỉnh thứ hai; với TPS, không cách nến vào quá 16 nến. [ADD]
5. **Không phá hụt:** sau nến phá, không nến nào đóng cửa quay hẳn về phía cũ (hơn 0.5 ATR dưới đường). [ADD]

Nhiều đường cùng thỏa thì lấy đường nhiều điểm chạm nhất (đỉnh cách đường không quá 0.35 ATR), rồi đường dài nhất. Không có đường nào thỏa thì nói là **không kẻ được đường sạch**, đừng kẻ đại một đường cho có.

## Sau khi phá

- Phá trendline một mình chưa phải điểm vào. Setup B chờ giá **quay lại test** mức vừa phá và giữ được (`chart-setup-breakout-retest` [DOC tr.25]); TPS đòi **phá Dow** (`chart-setup-tps`), phá trend và test lại là điều kiện phụ.
- Chỉ dùng phá trendline theo hướng mà bộ lọc xu hướng cho phép. Phá theo hướng ngược xu thế lớn là đánh ngược xu thế, nguồn thua lỗ lớn mà tài liệu cảnh báo [DOC tr.40].

## Cách kiểm bằng máy

```
python -B -I THU_MUC_SKILLS/chart-playbook/scripts/tps.py explain --dir THU_MUC_CAP --tf 15m [--at "2026-12-23 22:00"]
```

In ba điều kiện bắt buộc của TPS, cấu trúc đỉnh đáy, rồi đường xu hướng tìm được (hai đỉnh, số điểm chạm, nến phá) hoặc "không có đường". Lệnh chỉ xét đường khi hai điều kiện EMA của TPS đạt; ngoài trường hợp đó thì dò bằng mắt theo quy tắc trên. Đổi ngưỡng bằng `--params` và nói với người dùng đã đổi gì.

**Luôn kèm hình khi có nến (1.12.4):** ca TPS thì `scan_tps.py --pairs CẶP --out-dir THU_MUC --no-fetch --render` (nến nằm ở `THU_MUC/<CẶP>/`) vẽ đường, điểm phá và mức Dow. Không có ca nào thì vẽ khung đang đọc bằng `render_chart.py auto --only entry` rồi nói đường đi qua hai đỉnh nào và phá ở nến nào, hoặc vì sao không kẻ được (`chart-playbook/SKILL.md`, mục Hình minh họa).

## Khi người dùng tự vẽ

Người dùng đưa đường của họ (hai điểm giá, hoặc ảnh) thì dùng đường của họ để trả lời "phá chưa", và nói rõ nếu đường đó cắt qua nến trước điểm phá. Không vẽ gì lên biểu đồ đang mở của họ.

## Những điều không làm

- **Không kẻ đường đâm xuyên qua nến** rồi gọi là trendline.
- **Không coi râu vượt đường là phá.**
- **Không vẽ lại đường sau khi biết kết quả cho "đẹp".** Đường chỉ được xác định bằng nến đã có tại thời điểm đó.
- **Không dùng phá trendline một mình làm tín hiệu vào lệnh.** Cần bộ lọc xu hướng và điểm vào theo `chart-setup-breakout-retest` hoặc `chart-setup-tps`; backtest cơ học của bộ quy tắc chưa thấy lợi thế.

## Tệp đi kèm

- `chart-playbook/scripts/tps.py` (dựng đường, `explain`), `chart-playbook/references/rules-spec.yaml` (mục `tps`, tham số), `chart-playbook/references/glossary.md`.
- Skill liên quan: `chart-setup-tps`, `chart-setup-breakout-retest`, `chart-dow-structure`, `chart-trend-filter`.
- `evals/`: hai tình huống (nói đúng quy tắc vẽ và phá; râu chọc qua chưa phải phá và đường cắt nến là đường sai).
