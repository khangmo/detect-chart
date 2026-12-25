---
name: chart-setup-tps
description: "Nhận diện mẫu TPS (Thùng Phá Sảnh) của người dùng trên nến 15m hoặc 1h theo luật họ chốt: giá cùng phía EMA34 và EMA89 ở 15m, 1h, 4h; EMA34 cùng phía EMA89 ở khung vào; phá Dow 1-2-3 (đáy, đỉnh, đáy cao hơn, đóng cửa vượt đỉnh). Điều kiện phụ: phá trend (đường qua 2 đỉnh không cắt nến), hồi về VGT, test lại; đạt 1/3 trở lên thì đưa ra, người dùng tự quyết. Có dừng lỗ sát và rộng, đỉnh neo, 2R, bộ dò tps.py và lệnh giải thích vì sao có hoặc không. Dùng khi người dùng nhắc 'TPS', 'Thùng Phá Sảnh', 'có TPS không', 'phá trend phá Dow', hoặc nhờ kiểm một biểu đồ theo mẫu này. Chưa được chứng minh có lợi thế. EN: the user's TPS pattern (EMA 34/89 alignment on 15m, 1h and 4h, Dow 1-2-3 break, optional trendline break, value zone and retest) with a detector."
metadata:
  version: "1.13.0"
  language: "vi, kèm tóm tắt EN"
  source: "Lời mô tả, 8 ảnh ví dụ và các góp ý của người dùng khi xem hình dò ra (22 đến 25/12/2026); ba cách vào lệnh riêng lẻ trong Jesse Livermore Fibo.pdf tr.25, 37, 40"
---

# Mẫu TPS (Thùng Phá Sảnh)

> **EN TL;DR.** "TPS" (straight flush) is the user's name for a pattern the course does not teach. The user fixed the rules on 25 December 2026. Mandatory, at the close of the entry candle (15m or 1h, closed candles only): price is above EMA 34 and EMA 89 on 15m, 1h and 4h (below both for sells); EMA 34 is above EMA 89 on the entry frame (below for sells); and a Dow 1-2-3 break (pullback low, a high, a higher low, then the first close above that high). Three optional conditions: a trendline through two pullback highs that no candle cuts until the breaking close; a pullback down to the EMA 34 zone; a retest. Show every case with at least one of the three, mark what is missing, and let the user decide: concerns (short stop, near anchor, stretched price, divergence) are flags, never filters. Stops: tight (beyond point 3) or wide (beyond point 1); reference targets: the anchor high and 2R. Backtest (60 days, 24 pairs): no edge on 15m, a small and statistically weak one on 1h. Run `chart-playbook/scripts/tps.py`, or scan all FX pairs with `chart-tps-scan`.

**Nhãn nguồn:** [DOC tr.N] tài liệu gốc · [BASE] kiến thức nền · [ADD] bổ sung của người soạn. Tài liệu gốc không có TPS. Tên và các điều kiện là của người dùng; cách đo từng điều kiện là [ADD], nên khi nói với người dùng hãy nêu rõ chỗ nào là lời của họ, chỗ nào là cách bộ skill đo.

## Nguồn gốc và mức bằng chứng

- **Lời người dùng (22/12/2026):** TPS = Thùng Phá Sảnh (bài mạnh nhất của poker). Nền: thị trường có xu hướng mạnh, lệnh theo xu hướng chính, thưởng thêm nếu dừng lỗ ngắn. Ba dấu hiệu: phá Dow, phá trend, VGT (vùng giá trị EMA). Tám ảnh ví dụ trong thư mục `TPS/` của họ (M5 và M15, mua), chọn sau khi biết kết quả.
- **Người dùng chốt lại (25/12/2026)** sau khi xem hàng trăm ca dò ra: chỉ bắt buộc ba điều kiện ở mục dưới; các điều kiện còn lại thiếu 1 đến 2 vẫn đưa ra ("không loại bỏ gì cả, có hình dáng của TPS cứ gửi tôi, tôi là người quyết định có vào lệnh hay không"); đường xu hướng chỉ cần 2 đỉnh (hoặc 2 đáy) nhưng không được đâm xuyên qua giá, chỉ cắt giá ở đúng cú phá; vào ở 15m hoặc 1h.
- **Tài liệu gốc** chỉ liệt kê ba cách vào lệnh riêng (phá cản Dow, phá trendline, hành vi giá và vùng giá trị EMA) [DOC tr.25, 37, 40], không dạy vẽ trendline và không nhắc TPS.
- **Backtest ngày 25/12/2026** (24 cặp, nến 27/10 đến 24/12, spread 1.5 pip, chốt 2R, dừng lỗ sát; "ngẫu nhiên" = vào ở nến bất kỳ cũng thỏa điều kiện EMA với cùng dừng lỗ và chốt lời):

| Khung · điều kiện phụ | Số ca | Chạm 2R | Lãi/lỗ TB | Ngẫu nhiên |
|---|---|---|---|---|
| 15m · 3/3 | 316 | 33% | −0.08R | −0.06R |
| 15m · 2/3 | 309 | 32% | −0.14R | −0.03R |
| 15m · 1/3 | 123 | 26% | −0.29R | −0.08R |
| 1h · 3/3 | 105 | 41% | +0.17R | +0.02R |
| 1h · 2/3 | 102 | 36% | +0.01R | +0.16R |
| 1h · 1/3 | 32 | 47% | +0.34R | +0.15R |

  Đọc: **15m không hơn vào ngẫu nhiên**. 1h đủ 3/3 nhỉnh hơn nhưng 105 ca, trong hai tháng, sau khi đã thử hai bộ luật, nên chưa đủ để kết luận; 1h đạt 2/3 lại kém ngẫu nhiên, nhóm 1/3 chỉ 32 ca. Đỉnh neo thường quá gần điểm vào (trung vị khoảng 0.55R).

## Luật (MUA; BÁN là ảnh gương, đổi đỉnh thành đáy)

**Bắt buộc**, tính tại giá đóng cửa của nến vào (15m hoặc 1h), chỉ dùng nến đã đóng:

1. **Giá trên cả EMA34 và EMA89 ở 15m, 1h và 4h.** Hai khung còn lại lấy nến đã đóng gần nhất tới lúc vào, và giá vào cũng phải nằm trên hai EMA của khung đó. Trong nhịp hồi giá vẫn được thủng EMA.
2. **EMA34 trên EMA89 ở khung vào.**
3. **Phá Dow 1-2-3:** đáy hồi (1), đỉnh (2), đáy cao hơn (3), rồi một nến đóng cửa vượt đỉnh (2), lần đầu. Đó là **nến vào**.

**Điều kiện phụ** (đạt từ 1/3 thì đưa ra, ghi rõ thiếu gì):

- **Phá trend:** đường qua 2 đỉnh của nhịp hồi (cách vẽ: `chart-trendline`) không cắt thân nến nào cho tới nến phá; nến phá đóng cửa vượt đường, sau đáy (1) và không quá 16 nến trước nến vào; sau đó không nến nào đóng cửa quay hẳn về phía cũ.
- **Hồi về VGT:** đáy (1) chạm vùng EMA34.
- **Test lại:** đỉnh (2) đã vượt EMA34, rồi đáy (3) quay về EMA34 hoặc đường vừa phá.

**Cách đo [ADD]:** điểm xoay nhỏ lấy bằng zigzag đảo chiều 1 ATR của khung vào; đỉnh neo là đỉnh cao nhất trong 96 nến trước nhịp hồi; nhịp hồi giảm từ đỉnh neo ít nhất 2 ATR; đáy (1) cách nến vào không quá 48 nến; phá đỉnh (2) trong 16 nến sau đáy (3); nến vào phải còn dưới đỉnh neo. Tham số đầy đủ: `PARAMS` trong `chart-playbook/scripts/tps.py` và mục `tps` của `chart-playbook/references/rules-spec.yaml`.

## Trạng thái

| Trạng thái (`tps.py`) | Nhóm trong `chart-tps-scan` | Nghĩa |
|---|---|---|
| `TRIGGER` | CÓ TPS | nến phá Dow vừa đóng (tối đa 2 nến trước) |
| `PENDING` | CHỜ PHÁ DOW | đã có 1-2-3, chờ một nến đóng cửa vượt đỉnh (2): **chưa phải điểm vào** |
| `PASSED` | ĐÃ QUA | phá Dow cách đây vài nến (tối đa 16): không đuổi |
| `NONE` | KHÔNG CÓ TPS | kèm lý do: chưa cùng phía EMA, EMA34 chưa đúng phía EMA89, chưa có cấu trúc |

## Điểm vào, dừng lỗ, mục tiêu

- **Vào:** giá đóng cửa của nến phá Dow (hoặc mở cửa nến kế).
- **Hai dừng lỗ:** sát = sau điểm (3) cộng đệm 0.25 ATR; rộng = sau điểm (1) cộng đệm 0.25 ATR. Người dùng chọn.
- **Mục tiêu tham khảo:** đỉnh neo, và 2R (hai lần khoảng cách tới dừng lỗ sát). Đỉnh neo hay quá gần: nêu RR tới đó. Chưa phá đỉnh neo thì **chưa có Fibo extension** (`chart-fib-extension`).
- **Cờ, không loại ca nào** (người dùng tự quyết): đỉnh neo dưới 1R; dừng lỗ sát dưới 1 ATR khung 1h; giá quá xa EMA (4 ATR với EMA34, 6 ATR với EMA89); nến phá Dow dài trên 3 ATR (thường là tin tức); phân kỳ MACD ngược hướng ở 1h; bộ skill chính (4h + 1h) đứng ngoài hoặc ngược hướng. Đây là các quy tắc chung của bộ skill, với TPS chỉ để cân nhắc (người dùng chốt 25/12/2026).

## Cách chạy

```
python -B -I THU_MUC_SKILLS/chart-playbook/scripts/tps.py detect --dir THU_MUC_CAP                      # m15.csv, h1.csv, h4.csv
python -B -I THU_MUC_SKILLS/chart-playbook/scripts/tps.py explain --dir THU_MUC_CAP --tf 1h [--at "2026-12-23 22:00"]   # vì sao có hay không
python -B -I THU_MUC_SKILLS/chart-playbook/scripts/tps.py history --dir THU_MUC_CAP [--spread-pips 2]    # mọi ca trong nến đã lưu, kèm kết quả
python -B -I THU_MUC_SKILLS/chart-playbook/scripts/scan_tps.py --pairs CẶP --out-dir THU_MUC --render     # tải nến một cặp, bảng và hình
```

Nến lấy bằng `fetch_fx.py` (`m15.csv`, `h1.csv`, `h4.csv`). `--params min_optional=2` chỉ đưa ca đạt từ 2/3; đổi ngưỡng nào thì nói với người dùng. Dữ liệu mẫu thật: `evals/gbpchf-tps-user-example/files/` (GBP/CHF 1h BÁN, nến mở 22:00 UTC+7 ngày 23/12/2026, đúng ca người dùng vẽ: vào 1.10372, đỉnh 2 1.10411, điểm 3 1.10584, điểm 1 1.10751, đáy neo 1.10337).

## Trả lời người dùng

Nêu theo thứ tự: khung vào và phía; ba điều kiện bắt buộc; điểm neo, 1, 2, 3; điều kiện phụ đạt và thiếu; điểm vào (hoặc mức đang chờ), hai dừng lỗ kèm pip, đỉnh neo kèm RR, 2R; các cờ. **Luôn kèm hình khi có nến:** `scan_tps.py --pairs CẶP --out-dir THU_MUC --no-fetch --render` (nến nằm ở `THU_MUC/<CẶP>/`) vẽ `<MÃ>_<thời điểm>_15m_tps.png` hoặc `_1h_tps.png` vào `nhận định/<MÃ>/`; không có ca nào thì dùng `tps.py explain` để nói thiếu gì và vẽ khung vào bằng `render_chart.py auto --only entry`. Luôn nói: đây là kịch bản có điều kiện, TPS chưa được chứng minh có lợi thế.

## Những điều không làm

- **Không tự loại ca người dùng muốn xem.** Cờ để họ cân nhắc, không phải bộ lọc.
- **Không tự đổi ba điều kiện bắt buộc hay ngưỡng** khi người dùng không yêu cầu; họ yêu cầu thì đổi và nói đã đổi gì.
- **Không nói TPS "thắng nhiều" hay "chắc ăn".** Ảnh ví dụ chọn sau khi biết kết quả; backtest 15m không hơn ngẫu nhiên.
- **Không coi CHỜ PHÁ DOW là điểm vào**, không đuổi ca ĐÃ QUA.
- **Không vẽ Fibo extension** khi chưa phá đỉnh neo, không dùng extension để bắt đảo chiều.
- **Không đặt lệnh** thay người dùng.

## Tệp đi kèm

- `chart-playbook/scripts/tps.py` (bộ dò: `detect`, `explain`, `history`, `selftest`), `chart-playbook/scripts/scan_tps.py` (quét và `--backtest`), `chart-playbook/scripts/tps_chart.py` (hình và trang xem).
- `chart-playbook/references/rules-spec.yaml` (mục `tps`), `chart-playbook/references/glossary.md`, `chart-playbook/references/source-map.md` (mục 8).
- Skill liên quan: `chart-trendline`, `chart-tps-scan`, `chart-dow-structure`, `chart-trend-filter`, `chart-fib-extension`, `chart-risk-plan`.
- `evals/`: hai tình huống (đọc ca GBP/CHF trên nến thật; trả lời "TPS là gì, có chắc ăn không" đúng mức bằng chứng).
