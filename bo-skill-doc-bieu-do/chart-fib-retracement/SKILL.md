---
name: chart-fib-retracement
description: "Đo độ hồi của xu thế cấp 2 (C2) so với xu thế cấp 1 (C1) bằng Fibonacci retracement để đánh giá sức mạnh phe mua/bán: hồi nông (từ 50% trở xuống) thì xu thế cũ còn khỏe, hồi sâu thì yếu, hồi quá 76.4% thì C2 có thể thành C1 mới. Gồm cách chọn điểm neo, bảng quy đổi nhãn Fibo sang độ hồi %, và vì sao mức Fibo không phải điểm mua tự động. Dùng khi người dùng hỏi về nhịp hồi, 'hồi tới 61.8 có mua được không', 'kéo Fibo thế nào', 'đà giảm/tăng còn mạnh không', 'phe mua/bán yếu hay mạnh', 'cặp nào đang hồi về 50 hay 61.8'. EN: retracement depth as a trend-strength gauge, not an entry trigger."
metadata:
  version: "1.16.1"
  language: "vi, kèm tóm tắt EN"
  source: "Jesse Livermore Fibo.pdf, Bài 1A (tr.2-9)"
---

# Fibonacci retracement: đo độ hồi của C2

> **EN TL;DR.** Once C1 (primary leg) has a clear pivot, measure how much of it the counter-move C2 has retraced: `depth = |C2_extreme - C1_end| / |C1_start - C1_end|`. Depth up to 50% = SHALLOW (the old trend is still strong); 50-76.4% = DEEP (the old trend continues weakly at best); above 76.4% = REVERSAL RISK (C2 may become the new C1, make no decision); from 80% the structure is void (user rule). A Fibonacci level is a contested zone, not an automatic buy or sell point. Always report depth in percent, never only the chart label, because the source uses two drawing directions that invert the labels. C1 must run in the direction of the EMA trend (a counter-trend swing is C2, not C1), and the depth is measured on two swing scales; if the labels differ (say shallow on the primary scale and deep on the detail scale), report both numbers and use the more cautious, deeper label.

**Nhãn nguồn:** [DOC tr.N] tài liệu gốc · [BASE] kiến thức nền · [ADD] bổ sung của người soạn.

## Mục đích và vì sao dùng như bộ lọc

Tài liệu coi Fibo retracement là "thước đo tâm lý": nhịp hồi chỉ lấy lại một phần nhỏ quãng giảm nghĩa là phe mua yếu và phe bán còn mạnh (ví dụ ly bia: người khát uống cạn ngay, người đã no chỉ nhấp môi) [DOC tr.4]. Đây là một quy tắc kinh nghiệm hợp lý nhưng chưa có thống kê; câu "Fibonacci là công cụ duy nhất đo được tâm lý thị trường" là khẳng định quá mạnh. Dùng nó để **chấm sức mạnh nhịp hồi**, và để quyết định có tin một setup cùng hướng C1 hay không, không dùng nó làm tín hiệu vào lệnh.

Bản chất các mức Fibo chỉ là hỗ trợ/kháng cự chia theo tỷ lệ [DOC tr.3]. Cản có thể gãy; nó là vùng tranh chấp của hai phe chứ không phải chỗ để "múc", và người giao dịch nhỏ không quyết định được thắng thua tại đó [DOC tr.7].

## Điều kiện áp dụng

- C1 đã xác nhận với điểm xoay rõ (`chart-dow-structure`). Chưa thấy đỉnh/đáy rõ thì chưa vẽ; giá đi tiếp thì kéo điểm neo theo [DOC tr.9].
- **Mỗi C1 một Fibo.** Mỗi nhịp chính mới có lần kéo riêng (ví dụ ở tr.6: để xác định đoạn E, kéo từ đáy D lên đỉnh C). Không chồng nhiều Fibo rồi tìm chỗ các mức giao nhau coi là cản mạnh [DOC tr.3].
- Mọi khung đều dùng được nhưng chỉ đọc một khung trong một phép đo [DOC tr.9].
- **C1 cùng hướng với xu thế EMA khung chính** (crypto 4h, FX 1h; các ví dụ ghi H4 là bộ khung crypto). Nhịp gần nhất ngược xu thế là C2, không phải C1; lấy nhầm sẽ cho độ hồi vô lý (trên 100%). Cách chọn C1 nằm ở `chart-dow-structure`.
- **Đo ở hai thang** (chính 5×ATR và chi tiết 3×ATR). Cùng một thị trường có thể cho nhãn khác nhau vì C1 mỗi thang một khác (BTCUSDT H4 ngày 15/12/2026: thang chính C1 64.603 → 40.833, hồi 43,2% → NÔNG; thang chi tiết C1 51.100 → 45.649, hồi 56,8% → SÂU). Báo cả hai con số, dùng nhãn thận trọng (sâu hơn) để quyết định, và nói rõ hai nhãn khác nhau [ADD]. Với khung D1 làm bối cảnh có thể thấy C1 lớn hơn nữa (87.396 → 40.833, hồi 22,1%).

## Công thức

```
depth = |C2_extreme − C1_end| / |C1_start − C1_end|
```
- Xu thế giảm: C1 từ H xuống L, đỉnh tạm của C2 là X → `depth = (X − L) / (H − L)`.
- Xu thế tăng: C1 từ L lên H, đáy tạm của C2 là X → `depth = (H − X) / (H − L)`.
- Khi C2 còn đang chạy, ghi `depth_max_so_far`; chỉ chốt khi C2 kết thúc.

## Phân loại và hành động

| depth | Nhãn | Ý nghĩa | Hành động |
|---|---|---|---|
| ≤ 50% | NÔNG | C2 yếu; xu thế C1 còn khỏe, đà đi tiếp có thể mạnh [DOC tr.5–6] | Ưu tiên setup A/B cùng hướng C1 |
| 50–76.4% | SÂU | C2 mạnh hơn; nếu C1 vẫn tiếp diễn thì không đủ lực đi sâu [DOC tr.6] | Giảm khối lượng hoặc đứng ngoài |
| > 76.4% | RỦI RO ĐẢO CHIỀU | Phe đối lập hưng phấn; C2 có thể thành C1 mới; tài liệu: "không đưa ra quyết định gì" [DOC tr.8] | Chờ cấu trúc Dow mới |
| từ 80% | RỦI RO ĐẢO CHIỀU, Down hỏng | Quy ước của người dùng (28/12/2026): Down đó không còn giá trị | Bỏ điểm vào, dừng lỗ, mục tiêu dựng trên nó; chờ Down mới |

"Vùng 50 là ranh giới quan trọng" [DOC tr.5]. Ba nhãn NÔNG/SÂU/RỦI RO là cách gọi của người soạn [ADD]; các ngưỡng 50% và 76.4% là của tài liệu, mốc 80% là của người dùng.

## Quy đổi nhãn Fibo ↔ độ hồi (rất dễ nhầm)

Nhãn đảo tùy nhãn 0 nằm ở đầu nào của C1. **Nhìn vị trí nhãn 0 trên hình, đừng suy từ chiều tay kéo.** Trong bộ skill, "xuôi chiều" và "ngược chiều" là chiều đi từ nhãn 0 sang nhãn 1.

- **Nhãn 0 ở *đầu* C1 (xuôi chiều):** `depth = 1 − nhãn`. Các hình ví dụ trong tài liệu (tr.4, 5, 7) theo cách này.
- **Nhãn 0 ở *cuối* C1 (ngược chiều):** `depth = nhãn`.
- Tài liệu dặn "C1 tăng thì kéo từ trên xuống, C1 giảm thì kéo từ dưới lên" và nói hai cách đều được vì Fibo đối xứng [DOC tr.5]. MT4 và TradingView thường đặt nhãn 0 ở điểm **thả chuột**, nên kéo đúng lời dặn này cho nhãn 0 ở *đầu* C1, khớp với các hình [ADD, sửa cách đọc trước đây; hãy kéo thử trên phần mềm của bạn].

| Nhãn (0 ở đầu C1) | depth | Nhãn (0 ở cuối C1) |
|---|---|---|
| 0.786 (hoặc 0.764) | ≈ 21–24% | 0.236 |
| 0.618 | 38.2% | 0.382 |
| 0.5 | 50% | 0.5 |
| 0.382 | 61.8% | 0.618 |
| 0.236 | 76.4% | 0.764 (hoặc 0.786) |

Văn bản dùng 76.4 nhưng công cụ TradingView mặc định 78.6; chọn một mức và giữ nguyên [ADD]. **Luôn báo cáo `depth` theo %** và ghi cách vẽ đã dùng.

### Thao tác đo độ hồi trên phần mềm [ADD]

| Bước | MT4 | TradingView |
|---|---|---|
| 1. Chọn công cụ | Insert → Fibonacci → Retracement | *Fib Retracement* |
| 2. Kéo | giữa hai điểm xoay đầu và cuối của C1 | giữa hai điểm xoay đầu và cuối của C1 |
| 3. Kiểm nhãn 0 | xem nằm ở đầu hay cuối C1 | xem nằm ở đầu hay cuối C1; có tùy chọn *Reverse* để đảo |
| 4. Đọc độ hồi | đổi nhãn sang `depth` theo bảng trên | đổi nhãn sang `depth` theo bảng trên |

Công cụ này chỉ để đo độ hồi. Một số người kéo nó rồi lấy mức 161.8 làm mục tiêu; bộ skill không làm vậy, mục tiêu lấy bằng công cụ 3 điểm (`chart-fib-extension`).

## Cách đọc

- Trong xu thế giảm, nhịp hồi chỉ lấy lại ≤ 50%: phe mua "run sợ", đà giảm có thể mạnh [DOC tr.4–5]. Ở hình tr.5, C2 chạm nhãn 0.618 (hồi 38.2%), rồi giá thủng đáy.
- Nhịp giảm trong xu thế tăng chỉ về vùng 50% rồi nến ngày đóng cửa: phe bán chưa thắng thế, hai phe đang giằng co, đà giảm không mạnh (ETHUSDT D1, tr.6).
- Hồi sâu hơn một nửa rồi xu thế cũ vẫn đi tiếp: có thể thủng điểm cuối C1 nhưng không đủ mạnh để đi sâu [DOC tr.6].
- Vượt cản ở vùng 76.4%: phe hồi hưng phấn; chưa quyết định gì, vì C2 có khả năng thành C1 [DOC tr.8].
- Dùng để vẽ **kịch bản** (ví dụ ADAUSDT tr.7: sau cú giảm dài, kỳ vọng hồi nông tới ≈ nhãn 0.786 ≈ 0.3068) và luôn xem đó là kịch bản, "đúng hay sai thị trường sẽ trả lời" [DOC tr.8].

## Dùng đúng chỗ

- Là bộ lọc cho setup A và B (xu thế còn khỏe không); không phải điểm vào.
- Ngoài vai trò bộ lọc, độ hồi 38.2% đến 50% được cộng 1 **điểm hội tụ** cho setup A (chỉ ghi chú, xem `chart-setup-ema-value-zone`).
- Khi giá chạm một mức Fibo: chờ nến đóng cửa xác nhận, xem giá có "đục" qua được không [DOC tr.7].
- Có nhiều Fibo từ nhiều khung cho cùng một vùng: coi như một dải, đừng cộng điểm "mạnh hơn" khi chưa kiểm chứng.

## Đầu ra

**Luôn kèm hình khi có nến (1.12.4)**, kể cả khi người dùng chỉ hỏi nhịp hồi sâu hay nông: chỉ đọc chữ thì họ thấy rất khó hiểu. Lưu kết quả `chart_calc.py analyze --dir THU_MUC --symbol X --market spot|margin --tz 7 --json` ra `a.json` (UTF-8), rồi chạy `python -B -I THU_MUC_SKILLS/chart-playbook/scripts/render_chart.py auto --analysis a.json --dir THU_MUC --only primary` (vàng: `analyze_gold.py --render`). Xem lại hình, gửi cho người dùng, mỗi hình một câu nói nhìn vào đâu. Chi tiết: `chart-playbook/SKILL.md`, mục Hình minh họa.

```
RETRACEMENT: C1 10012.28 → 8965.60 (giảm, H1) · C2 high tạm 9365.43 · depth = 38.2% → NÔNG
đọc: phe mua yếu; xu thế giảm còn khỏe; 9365 (nhãn 0.618 khi kéo xuôi chiều) KHÔNG phải điểm mua
cách vẽ: nhãn 0 ở đầu C1; mức dùng: 23.6/38.2/50/61.8/76.4 [ADD]
```

Hai thang (BTCUSDT H4, 15/12/2026, xu thế giảm):

```
RETRACEMENT: thang chính C1 64603.12 → 40832.87 · C2 đỉnh 51100.24 · depth 43.2% → NÔNG
             thang chi tiết C1 51100.24 → 45649.23 · C2 đỉnh 48745.12 · depth 56.8% → SÂU
hai nhãn KHÁC NHAU → dùng nhãn thận trọng SÂU cho quyết định; bối cảnh D1: 22.1% → NÔNG
đọc: phe mua yếu ở thang lớn; ở thang nhỏ nhịp hồi mạnh hơn nhưng đã bị phá đáy C1 bằng nến đóng cửa
```

## Lỗi thường gặp

- Vẽ khi chưa có điểm xoay C1; vẽ từ một đỉnh cao bất kỳ xuống một đáy bất kỳ [DOC tr.7].
- Coi mức 61.8 (hay mức bất kỳ) là chỗ mua theo phản xạ [DOC tr.7].
- So sánh nhãn giữa hai chart vẽ khác chiều mà không đổi sang depth %.
- Chồng nhiều Fibo [DOC tr.3]; lẫn lộn khung.
- Tin tuyệt đối vào kết luận "tâm lý": đó là suy luận, không phải đo trực tiếp.

## Ví dụ từ tài liệu

BTCUSDT H1 (tr.4–5): depth 38.2% → nông → thủng đáy. ETHUSDT D1 (tr.6): depth 50% + nến ngày đóng cửa → chưa phe nào thắng. ADAUSDT H1 (tr.7): kịch bản hồi nông về nhãn 0.786. Số liệu đầy đủ ở `chart-playbook/references/worked-examples.md`.

## Fibo hồi trên nhiều cặp (quét bằng máy)

Người dùng hỏi "cặp nào đang hồi", "hồi tới đâu rồi" cho nhiều cặp:

```
python -B -I THU_MUC_SKILLS/chart-playbook/scripts/quet_ky_thuat.py --loai fibo-hoi [--pairs EUR/USD,GBPJPY] [--frames 1h,15m]
```

Bảng ghi độ hồi hiện tại và sâu nhất, hình vẽ bốn mức 38.2, 50, 61.8, 76.4. Đợt đẩy đo từ đáy lớn gần nhất trước đỉnh neo tới đỉnh neo (cùng cách đo với TPS) [ADD]. Đây là nhịp đang chạy ở khung 1h, 15m, **không phải** C2 so với C1 ở khung chính: câu hỏi về sức mạnh xu thế lớn vẫn trả lời bằng `chart_calc.py analyze`. Hồi quá 100% thì không còn là nhịp hồi.

## Liên quan

`chart-dow-structure` (xác định C1), `chart-setup-ema-value-zone`, `chart-setup-breakout-retest`, `chart-fib-extension`.
