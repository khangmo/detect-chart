---
name: chart-setup-tps
description: "Nhận diện mẫu TPS (Thùng Phá Sảnh) mà người dùng đặt tên: khung 4h giá nằm trên cả EMA34 và EMA89 (dưới cả hai khi bán); trên khung 15m nhịp hồi có đường xu hướng nối các đỉnh thấp dần chạm vùng EMA34, một nến đóng cửa phá đường và vượt EMA34, giá quay lại test hộp rồi hình thành Dow (đóng cửa vượt đỉnh vừa lập sau cú phá). Gồm máy trạng thái (đường đang hình thành, đã phá, đang test, kích hoạt, đã qua), dừng lỗ sát và rộng, mục tiêu đầu là đỉnh neo, bộ dò tps.py và lệnh giải thích vì sao một cặp không có TPS. Dùng khi người dùng nhắc 'TPS', 'Thùng Phá Sảnh', 'có TPS không', 'phá trendline rồi test lại EMA34 có Dow', hoặc nhờ kiểm một biểu đồ 15m theo mẫu này. Mẫu hiếm, mọi ngưỡng là [ADD] suy từ lời và ảnh của người dùng, chưa có thống kê. EN: TPS pattern (trendline break plus EMA34 reclaim, retest, Dow formation, filtered by the 4h trend) with a detector."
metadata:
  version: "1.16.1"
  language: "vi, kèm tóm tắt EN"
  source: "Lời mô tả và 8 ảnh ví dụ của người dùng (không có tài liệu viết); ba cách vào lệnh riêng lẻ trong Jesse Livermore Fibo.pdf tr.25, 37, 40"
---

# Mẫu TPS (Thùng Phá Sảnh)

> **EN TL;DR.** "TPS" is the user's name (a poker straight flush: rare and strongest) for a rare confluence of three entry methods the course lists separately [DOC tr.25, 37, 40]: a Dow break, a trendline break, and the EMA value zone. Long version: the 4h close is above both EMA 34 and EMA 89; on 15m a pullback forms a descending line through lower highs (at least 2 touches) that converges with EMA 34; one candle closes above the line and above EMA 34; price returns to test the "box" around the broken line and EMA 34 and holds (no close below EMA 89 minus 0.25 ATR); then a candle closes above the high made after the break (higher low, then higher high = Dow formed). That candle is the trigger. Short is the mirror. Stops: tight (beyond the test extreme) and wide (beyond the pullback extreme); first target is the anchor high; no Fibonacci extension until price breaks it. There is no written source: every threshold is [ADD], inferred from the user's spoken description and 8 example images that were chosen after the fact, so there are no statistics. Run `chart-playbook/scripts/tps.py` or scan all FX pairs with `chart-tps-scan`.

**Nhãn nguồn:** [DOC tr.N] tài liệu gốc · [BASE] kiến thức nền · [ADD] bổ sung của người soạn. Tài liệu gốc không có TPS. Tên và ý nghĩa là của người dùng; cách đo từng bước dưới đây là [ADD], nên khi nói với người dùng hãy nêu rõ chỗ nào là lời của họ, chỗ nào là cách bộ skill đo.

## Nguồn gốc và mức bằng chứng

- **Lời người dùng (22/12/2026):** TPS = Thùng Phá Sảnh (thùng phá sảnh là bài mạnh nhất, rất hiếm). Điều kiện nền: thị trường có xu hướng mạnh; lệnh vào theo xu hướng chính; thưởng thêm nếu dừng lỗ ngắn. Ba điều kiện: phá Dow, phá trend (trendline), VGT (vùng giá trị EMA). Mô tả bằng lời, kiểu Sonic R kết hợp trendline với Dow: (1) H4 giá trên EMA 34 và 89; (2) M15 giá vượt EMA34, quay lại test, rồi hình thành Dow; (3) đồng thời giá vừa phá trend, quay lại test, hình thành Dow; trùng nhau thì thành TPS, "mà hiếm lắm".
- **Tám ảnh ví dụ** (thư mục `TPS/` của người dùng, 2020, M5 và M15, mua và bán): dạng chung là nhịp hồi nông, đường xu hướng đi qua các đỉnh thấp dần, giá nén vào dải EMA, một nến phá đường, "hộp" test lại ngay dưới điểm phá, rồi đi tiếp 25 đến 145 pip. Ảnh chọn sau khi biết kết quả nên **không cho biết tỷ lệ thắng**.
- **Tài liệu gốc** chỉ liệt kê ba cách vào lệnh riêng (phá cản Dow, phá trendline, hành vi giá và vùng giá trị EMA) [DOC tr.25, 37, 40], không dạy vẽ trendline và không nhắc "hộp" hay TPS. Bộ skill trước đó chỉ có setup A (vùng giá trị EMA, `chart-setup-ema-value-zone`) và B (phá cản rồi test lại, `chart-setup-breakout-retest`); thiếu bộ dò trendline, nay là `chart-trendline`.
- Backtest cơ học của bộ quy tắc chính chưa thấy lợi thế (`chart-playbook/references/backtest-summary.md`); TPS chưa được backtest. Trên nến 15m đã lưu (686 ngày-cặp: 9 cặp chính 59 ngày mỗi cặp, 15 cặp chéo khoảng 10 ngày mỗi cặp), bộ dò tìm thấy 6 lần TPS kích hoạt: cỡ 0.26 lần mỗi cặp mỗi tháng (đo với đường từ 3 điểm chạm; mặc định nay là 2 nên sẽ gặp nhiều hơn, chưa đo lại), hay chừng một lần mỗi 5 ngày trên cả danh sách 24 cặp (đo 22/12/2026). Mỗi lượt quét in lại con số này từ chính dữ liệu đã tải (mặc định khoảng 10 ngày nến 15m, nên chỉ là ước lượng thô).

## Định nghĩa dùng trong bộ skill (MUA; BÁN là ảnh gương, đổi đỉnh thành đáy)

0. **Lọc 4h (xu hướng mạnh, lệnh theo xu hướng chính):** nến 4h đã đóng gần nhất có giá đóng cửa trên cả EMA34 và EMA89 (mua) hoặc dưới cả hai (bán). Giữa hai EMA thì không xét. **Khung vào lệnh (26/12/2026):** TPS dò trên 1h hoặc 15m, đường xu hướng và Dow đo ngay trên khung đó. Vào ở 1h: chỉ cần 4h, không xét 15m. Vào ở 15m: cần cả 4h và 1h cùng chiều (1h chưa cùng chiều thì bị chặn).
1. **Đường xu hướng giảm** của nhịp hồi trên khung vào lệnh (1h hoặc 15m; các bước dưới viết cho 15m) (cách vẽ ở `chart-trendline`): từ đỉnh neo (đỉnh cao nhất trước nhịp hồi) qua các đỉnh thấp dần, tối thiểu 2 điểm chạm (người dùng: TPS không bắt buộc 3 điểm), dốc xuống ít nhất 2 ATR, không nến nào đóng cửa vượt đường trước khi phá; nhịp hồi đã về vùng EMA34 (VGT).
2. **Phá đường và vượt EMA34 cùng lúc:** một nến đóng cửa trên đường (cộng 0.05 ATR) và trên EMA34, trong 8 nến trước đó có nến đóng cửa dưới EMA34 (có cú vượt thật), đường và EMA34 cách nhau tối đa 0.8 ATR lúc phá (hai mức trùng nhau), EMA34 không thấp hơn EMA89 quá 0.3 ATR (xu hướng mạnh cả ở 15m).
3. **Quay lại test "hộp":** hộp là vùng quanh mức đường tại nến phá và EMA34 (đỉnh hộp = cao nhất của hai mức cộng 0.3 ATR; đáy hộp = thấp nhất của đường, EMA34, EMA89 trừ 0.25 ATR, tức VGT). Giá phải rời hộp ít nhất 0.5 ATR rồi quay lại chạm hộp, trong 16 nến sau nến phá. Không nến nào đóng cửa dưới đáy hộp (nếu có: phá hụt, bỏ).
4. **Hình thành Dow:** đáy test cao hơn đáy nhịp hồi (đáy cao hơn), rồi một nến đóng cửa vượt đỉnh cao nhất sau cú phá và vượt đỉnh thấp cuối của nhịp hồi; nến đó đến sau nến test ít nhất 1 nến và trong 12 nến sau lần test. **Đó là nến kích hoạt.**

**Hình của nhịp hồi (người dùng đồng ý 27/12/2026).** Đường và Dow đúng nhưng hình nhịp hồi xấu thì không phải TPS, không báo và cũng không theo dõi:

- **Hồi quá sâu:** lấy lại hơn 61.8% đợt đẩy (`max_retr`). Chặt hơn mốc chung 80% của người dùng nên giữ nguyên.
- **Hồi quá lâu:** số nến hồi hơn 3 lần số nến đẩy (`max_time`).
- **Khung vào lệnh mất xu hướng:** hơn nửa số nến của nhịp hồi đóng cửa ngược phía cả EMA34 lẫn EMA89 (`max_wrong_ema`).

Đợt đẩy tính từ đáy (bán: đỉnh) lớn gần nhất trước đỉnh neo, là điểm đảo chiều từ 4 ATR (`leg_atr`), tới đỉnh neo. Ba điều trên là lời người dùng; các con số là [ADD], chưa được người dùng chấm từng hình và chưa có backtest. Đặt tham số bằng 0 để tắt một điều kiện.

Râu nến dài hơn 1 ATR quá thân nến bị cắt khi dựng đường và đo Dow (râu bất thường, tài liệu gốc cũng dặn bỏ qua râu bất thường khi kéo Fibo [DOC tr.21, 31]); dừng lỗ vẫn tính trên đỉnh đáy thật.

**Nến đứng im** (cao bằng thấp; nguồn giá vẫn ghi trong ngày lễ, có khi lệch giá) bị bỏ trước khi dò, để không thành điểm chạm hay cú phá giả (từ 1.15.1, người dùng chốt ngày 28/12/2026). Các giới hạn tính bằng số nến ở trên chỉ đếm nến còn lại; riêng tuổi của nến kích hoạt (còn là kèo hay đã qua) vẫn tính cả chúng, để kèo cũ qua ngày lễ không hiện thành kèo mới [ADD].

## Trạng thái và nhóm kết quả

| Trạng thái | Nghĩa | Nhóm trong `chart-tps-scan` |
|---|---|---|
| `LINE` | đường đủ điểm chạm, giá đã về VGT, chưa có nến phá, đường hội tụ với EMA34 | THEO DÕI |
| `BROKEN` | đã phá đường và EMA34, chờ giá rời hộp rồi quay lại test | THEO DÕI |
| `TESTING` | đang test hộp, chờ nến đóng cửa vượt mức Dow | SẮP KÍCH HOẠT (chưa phải điểm vào) |
| `TRIGGER` | nến kích hoạt vừa đóng cửa (tối đa 2 nến trước), RR tính lại ở giá hiện tại | CÓ TPS · CÓ KẾ HOẠCH hoặc KHÔNG VÀO ĐƯỢC |
| `PASSED` | đã kích hoạt cách đây hơn 2 nến | ĐÃ QUA (không đuổi) |
| `FAILED`, `STALE` | đóng cửa thủng đáy hộp, đáy test không cao hơn đáy nhịp hồi, hoặc quá hạn chờ test (16 nến) hay chờ Dow (12 nến) | bỏ |

## Điểm vào, dừng lỗ, mục tiêu

- **Vào:** giá đóng cửa của nến kích hoạt (hoặc mở cửa nến kế); kế hoạch cho nhóm chờ lấy mức Dow làm mốc tham khảo (điểm vào tốt nhất có thể: đóng cửa càng xa mốc thì RR càng kém). Không đuổi: nến kích hoạt cách nến cuối quá 2 nến thì thôi.
- **Hai dừng lỗ:** sát = sau cực trị lần test cộng đệm 0.25 ATR(15m); rộng = sau cực trị nhịp hồi cộng đệm 0.25 ATR. Người dùng nói thưởng thêm nếu "SL ngắn", nhưng quy tắc của bộ skill là dừng lỗ từ 1 ATR khung chính (1h) vì dưới đó dễ bị nhiễu quét (`chart-playbook`, `chart-risk-plan`). **Hai điều này xung đột:** mặc định giữ quy tắc của bộ skill (CÓ TPS chỉ khi có dừng lỗ từ 1 ATR 1h cho RR ≥ 1); dừng lỗ sát dưới 1 ATR vẫn được nêu kèm RR và cờ "dễ bị quét"; người dùng chủ ý dùng dừng lỗ ngắn thì chạy với `--min-stop-atr 0` và nói rõ đó là lựa chọn của họ.
- **Mục tiêu 1 là đỉnh neo** (điểm cuối C1 của nhịp 15m, `chart-dow-structure`). Chưa phá đỉnh neo thì **chưa có Fibo extension** (quy tắc chung của bộ skill: chỉ kéo sau khi giá phá điểm cuối C1, neo một lần từ đầu chu kỳ, `chart-fib-extension`); đã phá thì chốt theo extension phải dựng riêng. RR trừ spread (2 pip mặc định); mục tiêu RR < 1 thì bỏ [DOC tr.36].
- **Không vào khi:** giá quá xa EMA ở phía thuận lệnh (4 ATR so với EMA34 hoặc 6 ATR so với EMA89 ở khung 1h hoặc 15m), phân kỳ MACD ngược hướng còn hiệu lực ở 1h, RR tới đỉnh neo chưa tới 1, giá đã vượt đỉnh neo. Cặp vừa dính 3 lệnh dừng lỗ liên tiếp thì nghỉ (`chart-risk-plan`).
- **Cờ cảnh báo (chỉ nêu, không đổi nhóm):** nến phá dài trên 3 ATR (thường là tin tức); bộ skill chính (4h + 1h) đứng ngoài hoặc ngược hướng.

## Cách chạy

```
python -B -I THU_MUC_SKILLS/chart-playbook/scripts/tps.py detect --dir THU_MUC_CAP --symbol EURJPY       # m15.csv và h4.csv trong thư mục; thêm --entry h1 để dò trên 1h
python -B -I THU_MUC_SKILLS/chart-playbook/scripts/tps.py explain --dir THU_MUC_CAP [--at "2026-11-03 14:30"]   # vì sao có hoặc không có TPS, lý do loại từng đường
python -B -I THU_MUC_SKILLS/chart-playbook/scripts/tps.py history --dir THU_MUC_CAP --start 2026-11-01    # đếm các lần TPS kích hoạt trong lịch sử đã lưu
python -B -I THU_MUC_SKILLS/chart-playbook/scripts/scan_tps.py --out-dir quet-tps/20261222-1400 --render   # quét 24 cặp (xem chart-tps-scan)
```

`detect` dùng nến 15m và 4h đã đóng (cột `closed` hoặc `--drop-last` nếu nến cuối đang chạy), đã bỏ nến đứng im. Tham số đổi bằng `--params min_touches=2,leave_atr=0.3` và phải nêu với người dùng; tên và giá trị mặc định ở `PARAMS` trong script và mục `tps` của `chart-playbook/references/rules-spec.yaml`. Dữ liệu mẫu thật để thử: `evals/eurjpy-tps-from-real-candles/files/` (EUR/JPY, nến kích hoạt mở 14:45 UTC+7 ngày 03/11/2026: đường 3 điểm chạm từ đỉnh neo 177.26, phá 14:15, test 14:30, mức Dow 176.763, dừng lỗ sát 176.664, rộng 176.494).

## Trả lời người dùng

Nêu theo thứ tự: 4h cho phép phía nào; trạng thái; đường (các điểm chạm, giờ), nến phá, hộp, lần test, mức Dow; kế hoạch (vào, hai dừng lỗ kèm ATR 1h, mục tiêu 1, RR sau phí) hoặc lý do không vào; cờ cảnh báo; điều kiện hủy (đóng cửa thủng đáy hộp). **Luôn kèm hình khi có nến (1.12.4):** `python -B -I THU_MUC_SKILLS/chart-playbook/scripts/scan_tps.py --pairs CẶP --out-dir THU_MUC --no-fetch --render` (nến nằm ở `THU_MUC/<CẶP>/`) vẽ `<MÃ>_<thời điểm>_15m_tps.png` vào `nhận định/<MÃ>/`; không có kế hoạch để vẽ thì vẽ khung 15m bằng `render_chart.py auto --only entry`. Cùng lệnh đó ghi thêm **hình đủ yếu tố** `THU_MUC/<CẶP>/du-yeu-to.png` (đường của TPS, Fibo hồi, Fibo mở rộng nếu chu kỳ đã tái diễn, mức Dow của TPS): chỉ để xem, không lọc thêm và không đổi kết quả TPS. Luôn nói: kịch bản có điều kiện, TPS hiếm và chưa có thống kê, định nghĩa là [ADD].

## Những điều không làm

- **Không nói TPS "thắng nhiều" hay "chắc ăn".** Ảnh ví dụ chọn sau khi biết kết quả; backtest của bộ quy tắc chính chưa thấy lợi thế; quét 24 cặp là 24 lần thử.
- **Không vẽ extension hay ghi RR tới mục tiêu xa khi chưa phá đỉnh neo.** Không dùng extension để bắt đảo chiều.
- **Không nới ngưỡng để "ra thêm TPS".** Người dùng tự yêu cầu nới thì chạy với `--params` và nói đã nới những gì, vì TPS càng nới càng không còn là mẫu hiếm.
- **Không coi `TESTING`, `BROKEN`, `LINE` là điểm vào.** Điểm vào là nến đã đóng cửa kích hoạt.
- **Không đuổi** TPS đã qua, và không đặt lệnh thay người dùng.

## Chỗ còn để ngỏ (hỏi người dùng khi họ muốn chỉnh)

1. "Giá vượt EMA34" là nến đóng cửa trên EMA34 (đang dùng) hay trên cả dải ba đường EMA34 thấp, đóng cửa, cao? 2. "Hình thành Dow" cần nến đóng cửa vượt đỉnh sau phá (đang dùng) hay chỉ cần đáy cao hơn? 3. Ví dụ AUDUSD và USDJPY khung 5 phút có đi cùng xu hướng 4h không (ảnh 5 phút chỉ là cùng mẫu ở khung nhỏ hơn; bộ dò chỉ chạy 15m)? 4. Dừng lỗ ngắn của TPS có được phép dưới 1 ATR 1h không (đang mặc định không)?

## Tệp đi kèm

- `chart-playbook/scripts/tps.py` (bộ dò, `selftest`), `chart-playbook/scripts/scan_tps.py` (quét nhiều cặp), `chart-playbook/scripts/render_chart.py` (hình kế hoạch TPS: lệnh `plan` với khóa `tps` trong tệp kế hoạch).
- `chart-playbook/references/rules-spec.yaml` (tham số), `chart-playbook/references/glossary.md` (TPS, VGT, hộp), `chart-playbook/references/source-map.md` (nguồn và mức bằng chứng).
- Skill liên quan: `chart-trendline`, `chart-tps-scan`, `chart-setup-ema-value-zone`, `chart-setup-breakout-retest`, `chart-dow-structure`, `chart-fib-extension`, `chart-risk-plan`.
- `evals/`: hai tình huống (đọc nến thật EUR/JPY và nêu đúng TPS kèm kế hoạch có điều kiện; trả lời "TPS là gì, có chắc ăn không" đúng mức bằng chứng).
