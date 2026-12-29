---
name: chart-setup-ema-value-zone
description: "Setup vào lệnh thuận xu hướng tại 'vùng giá trị' EMA 34/89: giá hồi về hoặc thủng nhẹ EMA nhưng không giữ được đà ngược, rồi một nến khung vào lệnh (crypto 1h hoặc 4h; FX 15m hoặc 1h) đóng cửa lại phía thuận xu thế trên cả hai EMA. Gồm máy trạng thái chờ-kích hoạt-vô hiệu, dừng lỗ, chốt lời, điều kiện không dùng (đi ngang, ba lần dính dừng lỗ) và bản gương cho chiều bán. Dùng khi xu hướng chính (hai khung) đã rõ và người dùng hỏi điểm vào, pullback, 'giá về EMA có mua không', 'bật EMA 89', 'canh vào lệnh ở khung nhỏ'. EN: trend-continuation entry when price re-closes beyond EMA 34/89 after a pullback."
metadata:
  version: "1.16.0"
  language: "vi, kèm tóm tắt EN"
  source: "Jesse Livermore Fibo.pdf, Bài 2 và 5 (tr.23-26, 37-42)"
---

# Setup A: vào lệnh tại "vùng giá trị" EMA 34/89

> **EN TL;DR.** Precondition: `chart-trend-filter` says LONG_ONLY (the main trend is up on both frames: crypto 1d + 4h, FX 4h + 1h) and the entry frame has pulled back to or below its EMA 34/89. Trigger: a candle on the entry frame (crypto 1h or 4h; FX 15m or 1h) closes above BOTH EMAs after at least one close below one of them. Stop: below the pullback low (nearest previous support). Target: `chart-fib-extension` or the nearest resistance, RR at least 1:1 after fees or spread. Cancel if a close during the pullback breaks the last swing low before it (the entry frame's structure is broken), if the EMAs go flat, or after 3 consecutive stop-outs on the same asset. Mirror image for shorts where allowed. It whipsaws in sideways markets. While price is stretched far from the EMAs (more than 4 ATR from EMA 34 or 6 ATR from EMA 89) there is nothing to do at the current price: the setup exists precisely to wait for the pullback to the value zone.

**Nhãn nguồn:** [DOC tr.N] tài liệu gốc · [BASE] kiến thức nền · [ADD] bổ sung của người soạn.

## Ý tưởng và vì sao hiệu quả (theo tài liệu)

Trong chu kỳ tăng, giá có thể lao xuống thủng EMA nhưng không khẳng định được xu thế giảm rồi quay lên đóng cửa trên EMA; khi đó giá thường tăng tiếp mạnh và có thể phá đỉnh cũ. Chu kỳ giảm làm gương [DOC tr.23]. Điểm vào kiểu này cho lệnh *sớm hơn* và dừng lỗ *ngắn hơn* so với chờ phá trendline hay phá cản Dow [DOC tr.25]. Về bản chất đó vẫn là hành vi giá: sau khi bị phá, ngưỡng cản (ở đây là EMA) kéo giá quay lại, rồi giá tiếp tục xu thế [DOC tr.25].

Cái giá phải trả: cách chơi này "chết sặc tiết" khi thị trường đi ngang, vì giá đảo lên xuống quanh EMA liên tục [DOC tr.25].

## Điều kiện tiên quyết

1. `chart-trend-filter` cho `BIAS = LONG_ONLY` (hoặc `SHORT_ONLY` cho bản gương) trên khung chính (crypto 4h, FX 1h), và hai khung xu hướng chính không ngược nhau.
2. Cấu trúc Dow còn nguyên: nhịp hồi chưa phá đáy swing gần nhất của C1 (`chart-dow-structure`).
3. (Khuyến nghị) độ hồi C2 ở mức NÔNG hoặc SÂU nhưng chưa quá 76.4% (`chart-fib-retracement`). Từ 80% thì Down đó không còn giá trị (quy ước của người dùng, 28/12/2026): không lấy đỉnh, đáy của nó làm mục tiêu hay dừng lỗ.
4. Chưa dính 3 dừng lỗ liên tiếp trên mã này.

## Máy trạng thái (bản mua; bán thì đảo dấu)

Làm việc trên **khung vào lệnh**: crypto 1h, FX 15m (tài liệu: H1 hoặc M15 [DOC tr.40]); hoặc ngay trên **khung chính** (crypto 4h, FX 1h) khi muốn vào kiểu swing [ADD]. Ví dụ và bảng dưới đây ghi H1 và H4 là bộ khung crypto; FX đọc theo vai trò (khung vào lệnh = M15, khung chính = H1, bối cảnh = H4).

*Vào lệnh ngay trên khung chính:* truyền cùng một tệp CSV cho `--primary` và `--entry-frame`. Trạng thái `PULLED_BACK` không hiện ra riêng, vì lúc nến khung chính đóng cửa giữa hai EMA thì chính khung chính đã `UNCLEAR` nên BIAS là `STAND_ASIDE`; đó là lúc chờ. Khi một nến khung chính đóng cửa lại trên cả hai EMA và EMA 89 vẫn dốc đủ, BIAS có hướng và setup A báo `TRIGGER`. Dừng lỗ nằm dưới nhịp hồi của khung chính nên xa hơn (nhiều ATR khung nhỏ), khối lượng vì thế nhỏ hơn; mục tiêu thường lớn hơn nên RR có thể tốt hơn, nhưng vẫn phải kiểm tra RR như thường.

| Trạng thái | Điều kiện | Việc làm |
|---|---|---|
| `WAIT_PULLBACK` | giá khung vào đang trên cả hai EMA | chưa có gì; theo dõi |
| `PULLED_BACK` | có ít nhất một nến đóng cửa dưới EMA 34 hoặc dưới EMA 89 | ghi **đáy nhịp hồi** (`pullback_low`, gốc đặt dừng lỗ, cập nhật khi thấp hơn) và **mốc hủy** = đáy swing gần nhất hình thành trước nhịp hồi trên khung vào (đứng yên trong suốt nhịp hồi) |
| `TRIGGER` | một nến đóng cửa trên **cả** EMA 34 và EMA 89 sau khi ở `PULLED_BACK` | vào lệnh ở giá đóng cửa của nến đó, hoặc giá mở cửa nến kế, sau khi kiểm RR bên dưới [DOC tr.40; thời điểm vào: ADD]; ví dụ có hình: `chart-playbook/references/entry-timing.md` (A1) |
| `INVALID` | từ khi nhịp hồi bắt đầu có nến đóng cửa **dưới mốc hủy** (cấu trúc của khung vào đã gãy) [ADD]; `BIAS` của khung chính đổi, hoặc hai khung xu hướng chính thành ngược nhau; EMA 89 đi ngang; đã đủ 3 dừng lỗ | hủy; quay lại `chart-trend-filter` |

**Vì sao mốc hủy không phải đáy nhịp hồi:** đáy nhịp hồi được cập nhật mỗi khi giá xuống thấp hơn, nên giá không bao giờ "đóng cửa dưới" nó được. Mốc hủy phải là một đáy đã có sẵn từ trước: đáy swing gần nhất trước nhịp hồi (điểm xoay 3×ATR của khung đang chạy setup, bán thì là đỉnh swing), đúng với điều kiện tiên quyết 2. Bản 1.6.1 trở về trước ghi điều kiện hủy theo đáy nhịp hồi.

Lệnh `chart_calc.py analyze` trả trạng thái này cho khung vào, cả bản mua lẫn bản bán (gương): `WAIT_PULLBACK` (kèm số nến đã ở cùng phía xu thế), `PULLED_BACK` (kèm cực trị nhịp hồi và mốc hủy), `TRIGGER` hoặc `INVALID` (nhịp hồi đã phá mốc hủy). Các điều kiện hủy còn lại thì đọc ở dòng `BIAS` và nhật ký lệnh. Khi đang `WAIT_PULLBACK` mà giá khung vào **quá xa EMA** (xem `chart-trend-filter`) thì chưa có gì để làm ở giá hiện tại; đó chính là tình huống mà setup này tồn tại để chờ: giá phải hồi về vùng giá trị rồi đóng cửa lại phía xu thế mới vào. Ví dụ BTCUSDT H1 lúc 13:00 ngày 15/12/2026: 31 nến liên tiếp đóng cửa dưới cả hai EMA và giá thấp hơn EMA 34 là 4,1 ATR → `WAIT_PULLBACK`, chưa có setup A.

## Kế hoạch lệnh

- **Dừng lỗ:** dưới hỗ trợ gần nhất trước đó, tức dưới `pullback_low` [DOC tr.37]. Có thể thêm đệm nhỏ (khoảng 0.1–0.3 × ATR(14)) để tránh bị quét râu [ADD, tùy chọn].
- **Điểm hội tụ (điểm cộng, người dùng chốt 27/12/2026) [ADD]:** chấm thêm 0-2 điểm cho một setup A, đo trên **khung chính** (FX 1h, crypto 4h, vàng 4h):
  - +1 **Fibo**: C2 hồi **38.2% đến 50%** của C1 (hai thang cho hai số thì lấy mức sâu hơn);
  - +1 **cản cũ**: một đỉnh (mua) hoặc đáy (bán) cũ **đã bị phá bằng nến đóng cửa** nằm cách điểm hồi xa nhất không quá **0.5 ATR**.
  Chỉ là ghi chú (`Hội tụ 2/2`): không đổi điều kiện vào lệnh, dừng lỗ, mục tiêu, khối lượng hay cách xếp nhóm; 0/2 vẫn vào như thường. Chưa có số liệu nào cho thấy điểm cao thắng nhiều hơn; ghi lại để sau này đếm. Ý tưởng tham khảo video "Tuyệt kĩ vùng chí mạng" của HEALER Financial (09/2021, phụ đề tự động), video đòi cả ba hội tụ còn bộ skill chỉ cộng điểm.
- **Chốt lời:** vùng cản hoặc đỉnh cũ gần nhất, đặc biệt vùng "đu đỉnh", vùng kẹt hàng [DOC tr.10, 37]. Chỉ khi giá đã phá đỉnh hoặc đáy C1 mới dùng thêm `chart-fib-extension`. RR tối thiểu 1:1, ưu tiên 1:2.
- **Khối lượng:** theo `chart-risk-plan`; dừng lỗ xa thì giảm khối lượng.
- **Sau khi có lãi:** chốt 50% rồi dời dừng lỗ về điểm vào [DOC tr.62–63].
- **Hạn mức:** dính dừng lỗ 3 lần liên tiếp thì dừng vào lệnh và quan sát vì thị trường đang đi ngang [DOC tr.25, 42].
- **Kiểm tra RR ngay khi `TRIGGER`** [ADD]: `TRIGGER` chỉ là tín hiệu hình thức, chưa phải kèo đạt chuẩn. Lấy cực trị nhịp hồi (đỉnh nhịp hồi khi bán, đáy nhịp hồi khi mua) làm gốc cho hai phương án dừng lỗ: **sát** = cực trị ± 0.3 ATR khung vào, **rộng** = P2 (cực trị C2 của thang chi tiết) ± 0.25 ATR khung chính. Tính RR (sau phí và spread, xem `chart-risk-plan`) tới từng cản gần nằm giữa giá vào và điểm cuối C1 rồi tới chính điểm cuối C1. Kèo **đạt chuẩn** khi có phương án dừng lỗ từ 1 ATR khung chính trở lên mà RR tới điểm cuối C1 ≥ 1. Không có phương án nào đạt: bỏ qua kèo này và chờ nhịp hồi kế tiếp (giá hồi về vùng từ EMA gần giá nhất của khung vào tới P2, rồi một nến khung vào đóng cửa lại phía thuận xu thế). Khi đó vào ở EMA gần giá nhất thường cho RR tốt hơn vào ngay ở giá hiện tại. `chart-playbook/scripts/render_chart.py` làm đúng phép tính này ở hình khung vào lệnh.

## Khi không dùng

- EMA 89 trên khung chính đi ngang, hoặc giá cắt qua lại EMA nhiều lần: sideway, đứng ngoài [DOC tr.23, 25]. `analyze` ghi số lần giá đổi phía so với hai EMA trong 13 nến đóng cửa cuối; từ 3 lần là cờ cảnh báo (không tự đổi `BIAS`).
- Khung chính và khung vào ngược nhau [DOC tr.40]; hoặc khung bối cảnh ngược khung chính (xung đột tầng 1) [ADD].
- Giá nằm giữa EMA 34 và EMA 89 trên khung chính [DOC tr.37].
- Có phân kỳ MACD rõ sau một đợt tăng dài (tài liệu: tốt nhất ở H4): không mua mới (`chart-divergence-accumulation`).
- Khung vào đã giữ cùng phía xu thế một thời gian dài và giá quá xa EMA: không có nhịp hồi để vào; không bắt chạy theo (chờ `PULLED_BACK` rồi `TRIGGER`).

## Đầu ra

**Luôn kèm hình khi có nến (1.12.4)**, kể cả khi người dùng chỉ hỏi có vào ở vùng EMA được chưa: chỉ đọc chữ thì họ thấy rất khó hiểu. Lưu kết quả `chart_calc.py analyze --dir THU_MUC --symbol X --market spot|margin --tz 7 --json` ra `a.json` (UTF-8), rồi chạy `python -B -I THU_MUC_SKILLS/chart-playbook/scripts/render_chart.py auto --analysis a.json --dir THU_MUC --only primary,entry` (vàng: `analyze_gold.py --render`). Xem lại hình, gửi cho người dùng, mỗi hình một câu nói nhìn vào đâu. Chi tiết: `chart-playbook/SKILL.md`, mục Hình minh họa.

```
SETUP A (LONG): state=TRIGGER · frame=H1 · H4 BIAS=LONG_ONLY
pullback_low=8040 · mốc hủy (đáy swing trước nhịp hồi)=7960 · trigger candle close=8095 (> EMA34 8062 và EMA89 8071)
vào 8095 · dừng lỗ 8020 (0.93%) · TP1 8350 (RR 2.6 sau phí 0.1%/chiều; trước phí 3.4) · TP2 8800 (theo cản cũ; chưa phá đỉnh C1 nên chưa kéo extension)
vô hiệu nếu: H1 đóng cửa < 7960 trước khi vào, hoặc H4 mất EMA 89
đã dùng: không đệm ATR; thời điểm vào = đóng cửa nến kích hoạt [ADD]; phí giả định 0.1%/chiều [ADD]
```

Bản có kiểm tra RR khi `TRIGGER` (dữ liệu thật, LINKUSDT H1 với H4 làm khung chính, nến đã đóng đến 16/12/2026 14:00 UTC+7; ví dụ minh họa một thời điểm, không phải khuyến nghị):

```
SETUP A (SHORT): state=TRIGGER nhưng RR KHÔNG ĐẠT · frame=H1 · H4 BIAS=SHORT_ONLY
nhịp hồi 4 nến, đỉnh 7.087; nến kích hoạt đóng cửa 6.973 (< EMA34 7.004 và EMA89 7.082)
dừng lỗ sát 7.111 (2.0% = 0.8 ATR H4, dễ bị quét): RR sau phí 0.1%/chiều tới 6.908 / 6.858 / 6.737 = 0.34 / 0.67 / 1.46
dừng lỗ rộng 7.234 (3.7% = 1.5 ATR H4): RR = 0.19 / 0.37 / 0.81
kết luận: không phương án nào đạt (sát: nhỏ hơn 1 ATR; rộng: RR tới điểm cuối C1 < 1) → bỏ qua; chờ hồi vào 7.004–7.190 rồi bán lại (hủy nếu H1 đóng cửa trên đỉnh swing 7.190)
```

Bộ khung FX (dữ liệu thật, USDJPY, nến đã đóng đến 17/12/2026 10:00 UTC+7; H4 bối cảnh UP, H1 chính UP, M15 vào lệnh; ví dụ minh họa một thời điểm, không phải khuyến nghị):

```
SETUP A (LONG): state=PULLED_BACK · frame=M15 · H1 BIAS=LONG_ONLY (xu hướng chính: H4 UP + H1 UP, đồng thuận)
nhịp hồi 1 nến M15 đóng cửa giữa hai EMA (EMA34 162.127 > giá 162.108 > EMA89 162.083); cực trị nhịp hồi 162.086
chờ: một nến M15 đóng cửa trên cả hai EMA → TRIGGER; vô hiệu nếu đóng cửa dưới 161.818 (đáy swing trước nhịp hồi) trước khi kích hoạt
```

Hình `USDJPY_20261217-1000_15m.png` ở `vi-du-hinh/` vẽ đúng trạng thái này.

## Ví dụ từ tài liệu

- BTCUSDT H1 tăng (tr.24): giá phá đỉnh, hồi lao xuống dưới EMA nhưng không giữ được đà giảm; vùng mua là lúc quay lại trên EMA; dừng lỗ dưới đáy nhịp hồi; sau đó phá đỉnh cũ và lên ≈9000. Bản giảm: giá hồi lên phá EMA nhưng không duy trì, điểm bán khống khi quay lại dưới EMA, đáy cũ bị phá.
- ETHBTC (tr.26): bám EMA 89 đi lên, mỗi lần chạm là một điểm bật.
- EOSBTC (tr.41): H4 trên EMA, M15 chờ vượt lên trên EMA 34/89 mới mua.
- BTCUSD (tr.42): H4 dưới EMA, M15 chỉ canh bán khống khi giá hồi lên chạm EMA rồi quay xuống.

## Hạn chế cần nói rõ

Ví dụ trong tài liệu đều là đoạn xu thế đẹp, không có thống kê tần suất bị quật. Chỉ dùng như một kịch bản, kiểm chứng trước khi dùng tiền thật (`chart-playbook/references/validation-protocol.md`).

## Liên quan

`chart-trend-filter`, `chart-fib-extension`, `chart-risk-plan`, `chart-setup-breakout-retest` (kịch bản khác thuận xu hướng); `chart-playbook/references/entry-timing.md` (thời điểm vào lệnh, kèm ví dụ có hình A1 và E1).
