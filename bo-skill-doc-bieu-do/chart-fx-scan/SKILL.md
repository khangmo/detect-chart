---
name: chart-fx-scan
description: "Rà soát cả danh sách 24 cặp FOREX của người dùng (8 tiền chính USD, EUR, GBP, JPY, AUD, NZD, CAD, CHF; danh sách đầy đủ ở thân skill) để tìm cơ hội vào lệnh: tải nến công khai, chạy bộ skill chart-* cho từng cặp (xu hướng chính 4h + 1h, vào lệnh 15m, chỉ nến đã đóng), xếp loại CÓ KẾ HOẠCH, SẮP KÍCH HOẠT, THEO DÕI, KÍCH HOẠT NHƯNG KHÔNG VÀO ĐƯỢC, ĐỨNG NGOÀI, rồi vẽ hình kế hoạch (điểm vào, dừng lỗ, mục tiêu, đường đi bằng mũi tên) và lập nhận định đầy đủ cho các cặp có thể vào lệnh, kể cả phải chờ (cả nhóm THEO DÕI). Dùng khi người dùng nói 'rà soát forex', 'quét các cặp forex', 'scan forex', 'hôm nay forex có kèo nào', 'cặp nào vào lệnh được', 'tìm cơ hội vào lệnh trên các cặp', 'vẽ biểu đồ điểm vào cho các cặp', kể cả khi không nêu danh sách cặp. Không dùng cho một cặp riêng lẻ (dùng chart-playbook), crypto hay vàng. Không đặt lệnh, không bảo đảm lợi nhuận. EN: scan the user's 24 FX pairs for entry opportunities with the chart-* skills."
metadata:
  version: "1.10.0"
  language: "vi, kèm tóm tắt EN"
  source: "Bộ skill chart-*; danh sách 24 cặp do người dùng cung cấp ngày 2026-12-21; không có trang nguồn trong tài liệu gốc (chỉ dạy crypto)"
---

# Rà soát FOREX: quét 24 cặp rồi tìm cơ hội vào lệnh

> **EN TL;DR.** When the user asks you to scan their FX pairs for entry opportunities, scan ALL 24 pairs listed below with `chart-playbook/scripts/scan_fx.py`. It downloads public candles (Yahoo Finance, read-only GET), runs the chart-* analysis on each pair (4h + 1h main trend, 15m entry, closed candles only), and buckets every pair: READY (a trigger candle just closed, RR after spread is acceptable, nothing blocks it), NEAR (waiting for one more closed candle), WATCH, BLOCKED (triggered but RR or a playbook filter says no) and OUT (stand aside). Then follow `chart-playbook` for the pairs worth attention (full 8-point report with charts). Every READY pair, and every NEAR or WATCH pair that is not blocked right now, also gets a plan chart (`render_chart.py plan`): entry (or a reference trigger level while waiting), stop-loss and target drawn as straight lines with arrows; a pair that is blocked, or has no setup passing RR even at the best possible entry, gets no plan chart and the reason is stated. A WATCH pair that has not broken P1 yet has no target (no Fibo extension before the break): its chart shows only the stop and a direction arrow, never an RR. The script adds no entry rules of its own. Most pairs normally end up in WATCH or OUT, and that is a valid result. The mechanical backtest found no edge, and scanning 24 pairs makes chance signals more likely: present everything as conditional scenarios, never as signals or advice, and never place orders.

**Nhãn nguồn:** [DOC tr.N] tài liệu gốc · [BASE] kiến thức nền · [ADD] bổ sung của người soạn bộ skill. Skill này là [ADD] hoàn toàn: tài liệu gốc chỉ dạy crypto và còn khuyên chưa vững crypto thì đừng sang forex vì ký quỹ làm cháy tài khoản nhanh [DOC tr.54, 68]; skill này chỉ gom việc chạy bộ quy tắc sẵn có cho nhiều cặp, không thêm quy tắc vào lệnh nào.

## Danh sách cặp (của người dùng)

Khi được nhờ rà soát forex mà người dùng không nêu cặp nào, quét **đủ 24 cặp** này, không bỏ cặp nào và không thêm cặp nào:

```
EUR/USD, GBP/USD, USD/JPY, AUD/USD, USD/CAD, USD/CHF, NZD/USD,
EUR/GBP, EUR/JPY, EUR/AUD, EUR/CAD, EUR/CHF, EUR/NZD,
GBP/JPY, GBP/AUD, GBP/CAD, GBP/CHF, GBP/NZD,
AUD/JPY, AUD/CAD, AUD/CHF, AUD/NZD,
NZD/JPY, NZD/CAD
```

Người dùng thêm hoặc bớt cặp thì sửa danh sách này VÀ `WATCHLIST` trong `chart-playbook/scripts/scan_fx.py` (`selftest` của script kiểm hai nơi khớp nhau). Chỉ muốn quét vài cặp trong một lần thì truyền `--pairs EUR/USD,GBP/JPY`.

Hồ sơ FX của bộ skill được hiệu chỉnh trên 9 cặp: EUR/USD, GBP/USD, USD/JPY, AUD/USD, USD/CAD, USD/CHF, NZD/USD, EUR/JPY, GBP/JPY. 15 cặp chéo còn lại nằm ngoài mẫu đó và được đánh dấu * trong bảng: các ngưỡng tính theo ATR nên không phụ thuộc đơn vị giá, nhưng chưa được kiểm trên chúng, nên nói rõ khi nhắc tới các cặp này [ADD]. Đã đo thêm ngày 21/12/2026 (`chart-playbook/references/fx-profile.md` mục 9): trên 15 cặp này EMA 89 "phẳng" ở 60% số nến 4h (9 cặp hiệu chỉnh: 52%) nên bảng bảo đứng ngoài nhiều hơn, và cờ quá xa EMA hiếm hơn (khoảng 1% số nến, so với 2.5% đến 3.6%); không đổi tham số nào.

## Quy trình

1. **Hỏi ngắn những gì thiếu (không chặn việc quét):** vốn và mức lỗ chấp nhận mỗi lệnh (chỉ cần khi có cặp CÓ KẾ HOẠCH; thiếu thì lấy 0.5% vốn làm ví dụ minh họa và nói rõ đó chỉ là ví dụ); spread thật của sàn, nhất là cặp chéo (spread khác thì RR khác); cặp nào vừa dính 3 lệnh dừng lỗ liên tiếp (cặp đó nghỉ, theo `chart-risk-plan` [DOC tr.25, 42, 57]). Múi giờ mặc định UTC+7.
2. **Quét.** Tạo một thư mục mới cho lượt quét (ví dụ `quet-forex/20261221-1400`) rồi chạy từ **thư mục làm việc của người dùng** (không phải thư mục skills, để kết quả và `nhận định/<MÃ>/` nằm trong thư mục làm việc). `THU_MUC_SKILLS` dưới đây là thư mục skills của agent (Claude Code: `.claude/skills` trong thư mục người dùng, tức `%USERPROFILE%\.claude\skills` trên Windows và `~/.claude/skills` trên Mac, Linux); nếu shell không tự đổi `~` hay biến môi trường thì viết đường dẫn đầy đủ. Python 3 với thư viện chuẩn là đủ; muốn có hình thì dùng Python có matplotlib và thêm `--render` (hình kế hoạch và ba hình khung) hoặc `--plan-only` (chỉ hình kế hoạch; cặp THEO DÕI luôn chỉ có hình kế hoạch):

   ```
   python -B -I THU_MUC_SKILLS/chart-playbook/scripts/scan_fx.py --out-dir quet-forex/20261221-1400 --tz 7 [--spread-pips 2] [--spread-map GBPNZD=4,EURNZD=4] [--render | --plan-only] [--keep N]
   ```

   Script tải nến của từng cặp bằng `chart-playbook/scripts/fetch_fx.py` (chỉ GET công khai tới Yahoo Finance: mã cặp, khung và khoảng thời gian, không có thông tin người dùng), chạy `analyze` cho từng cặp và in bảng; lần thử thật ngày 21/12/2026 mất chừng nửa phút cho 24 cặp (kể cả vẽ hình ba cặp), mạng chậm thì lâu hơn. Ghi `quet.md`, `quet.json` và, trong thư mục từng cặp, nến (CSV), `a.json` (kết quả `analyze --json`) và `bao-cao.txt` (báo cáo đầy đủ của cặp), cùng `ke-hoach.json` (kế hoạch để vẽ) với cặp có thể vào lệnh. Cặp nào tải hoặc phân tích lỗi thì nằm ở nhóm LỖI DỮ LIỆU và các cặp khác vẫn chạy; Yahoo chặn hoặc giới hạn tần suất thì nhờ người dùng xuất CSV nến 15m, 1h, 4h từ nền tảng của họ rồi chạy lại với `--no-fetch`.
3. **Đọc bảng** (đúng như script in, không tự xếp lại):

   | Nhóm | Nghĩa | Việc làm |
   |---|---|---|
   | CÓ KẾ HOẠCH | nến kích hoạt (setup A hoặc B) vừa đóng cửa, RR sau phí đạt chuẩn, dừng lỗ từ 1 ATR khung chính, không điều kiện nào chặn | làm nhận định đầy đủ (bước 4); nêu điểm vào, dừng lỗ, mục tiêu, RR, khối lượng |
   | SẮP KÍCH HOẠT | A: giá đang hồi về vùng hai EMA · B: giá đang ở vùng test lại | nêu mức giá và nến cần chờ; **chưa phải điểm vào** |
   | THEO DÕI | có hướng nhưng chưa tới lúc (chờ nhịp hồi, chờ nến phá, chờ test lại) | một dòng: chờ gì, ở mức nào |
   | KÍCH HOẠT NHƯNG KHÔNG VÀO ĐƯỢC | đã có nến kích hoạt nhưng RR chưa đạt chuẩn, hoặc quá xa EMA, phân kỳ ngược hướng còn hiệu lực, C2 hồi quá 76.4%, khung vào ngược phía (B) | nêu lý do; bỏ qua, chờ nhịp hồi kế tiếp; không đổi ngưỡng để "ra thêm kèo" |
   | ĐỨNG NGOÀI | BIAS không có hướng (hai khung ngược nhau, EMA phẳng, giá giữa hai EMA) | một dòng lý do |

   **Hình kế hoạch cho cặp có thể vào lệnh (kể cả phải chờ).** Cặp CÓ KẾ HOẠCH, SẮP KÍCH HOẠT và THEO DÕI mà lúc này không bị điều kiện nào chặn đều có một hình kế hoạch (tệp `<MÃ>_<thời điểm>_<khung>_ke-hoach.png` trong `nhận định/<MÃ>/`): đường thẳng có mũi tên từ **điểm vào (số 1)** tới **mục tiêu (số 2, xanh)** và tới **dừng lỗ (số 3, đỏ)**, kèm các mức giá, RR sau phí, mốc hủy và thẻ điều kiện. Setup A vẽ trên khung vào lệnh (15m), setup B trên khung chính (1h). Cặp CÓ KẾ HOẠCH vào ở giá đóng cửa của nến kích hoạt; cặp SẮP KÍCH HOẠT dùng một **mốc kích hoạt tham khảo** (A: EMA xa giá hơn trong hai EMA khung vào; B: P1) làm điểm vào, đó là điểm vào tốt nhất có thể: nến kích hoạt đóng cửa càng xa mốc thì RR càng kém, nên RR trên hình là RR tối đa và phải tính lại khi nến kích hoạt đã đóng. Cặp THEO DÕI còn nhiều bước chờ (chờ nhịp hồi về EMA, chờ nến phá P1, hoặc chờ giá quay lại test): hình ghi các bước đó, mốc vào và dừng lỗ sẽ dịch theo giá và EMA; chờ nhịp hồi thì chỉ có dừng lỗ rộng theo cấu trúc vì cực trị của nhịp hồi sắp tới chưa biết; **chưa phá P1 thì chưa có mục tiêu**: Fibo extension chỉ có sau khi nến đóng cửa phá đỉnh hoặc đáy C1, nên hình chỉ có dừng lỗ và một mũi tên chỉ hướng đi, không có mức giá mục tiêu hay RR nào (đừng tự kéo extension cho đủ). **Không vẽ** kế hoạch cho cặp đang bị chặn (quá xa EMA, phân kỳ ngược hướng, C2 hồi quá 76.4%...) hoặc cặp mà dù vào ở mốc tốt nhất cũng không có phương án dừng lỗ từ 1 ATR khung chính nào cho RR ≥ 1 sau phí: bảng nêu lý do ở mục 'Kế hoạch tham khảo'. Hình chỉ trình bày kế hoạch đã tính cho bảng (cùng hàm `entry_rr` và `analyze --entry --stop`), không thêm quy tắc và không đổi nhóm của cặp nào. Muốn vẽ lại riêng một cặp: `python -B -I THU_MUC_SKILLS/chart-playbook/scripts/render_chart.py plan --spec THU_MUC_CAP/ke-hoach.json --analysis THU_MUC_CAP/a.json --dir THU_MUC_CAP`.
4. **Nhận định đầy đủ cho từng cặp CÓ KẾ HOẠCH và SẮP KÍCH HOẠT** theo `chart-playbook`, dùng dữ liệu đã có trong thư mục cặp (không tải lại, để nến khớp bảng):
   - đọc `bao-cao.txt` của cặp (cùng nội dung `chart_calc.py analyze`); với cặp CÓ KẾ HOẠCH, chạy lại `python -B -I THU_MUC_SKILLS/chart-playbook/scripts/chart_calc.py analyze --dir THU_MUC_CAP --symbol EURUSD --market margin --tz 7 --entry GIÁ --stop GIÁ [--equity VỐN --risk MỨC_LỖ]` với phương án dừng lỗ mà bảng nêu (thêm `--spread-pips` cùng giá trị đã dùng khi quét) để có RR sau phí và khối lượng (FX: đổi ra lot theo sàn và kiểm ký quỹ, xem `chart-risk-plan`);
   - hình: `--render` đã vẽ hình kế hoạch và ba hình khung của các cặp đó vào `nhận định/<MÃ>/`; chưa có thì `render_chart.py plan` (ở trên) và `python -B -I THU_MUC_SKILLS/chart-playbook/scripts/render_chart.py auto --analysis THU_MUC_CAP/a.json --dir THU_MUC_CAP --headline "KẾT LUẬN: ..."`; xem hình rồi mới gửi (số trên hình phải khớp bảng, mũi tên đúng phía); mặc định thư mục `nhận định/<MÃ>/` chỉ giữ bộ hình mới nhất của mỗi cặp (từ 1.9.2: vẽ lần quét sau thì hình lần trước của cặp đó bị thay, cặp không được vẽ lần này giữ hình cũ; `--keep N` giữ N bộ, `--keep 0` không dọn), nên gửi hình cho người dùng ngay trong lượt này và đổi tên tệp nếu họ muốn giữ;
   - viết báo cáo 8 mục của `chart-playbook` (nêu rõ nến kích hoạt hoặc nến đang chờ, theo `chart-playbook/references/entry-timing.md`).
5. **Các cặp còn lại:** mỗi cặp một dòng (nhóm, lý do hoặc mức đang chờ); không viết nhận định dài cho cặp ĐỨNG NGOÀI.
6. **Kiểm tra chéo trước khi trả lời:**
   - **Dữ liệu cũ:** bảng cảnh báo khi nến vào lệnh cuối đóng cửa cách đây hơn 3 giờ (thường là cuối tuần). Khi đó mọi kết quả chỉ là lần đóng cửa gần nhất: không nói "vào ngay", dặn quét lại khi thị trường mở.
   - **Trùng đồng tiền:** nhiều cặp cùng hướng một đồng tiền (ví dụ ba cặp đều là USD yếu đi) là gần như một ý tưởng; đừng cộng dồn rủi ro vượt hạn mức ngày/tháng của `chart-risk-plan`.
   - **Nến chưa đóng, tin tức:** chỉ nến đã đóng được dùng; lịch tin tức và quyết định lãi suất nằm ngoài bộ skill, nhắc người dùng tự kiểm.
   - **Spread:** RR trong bảng dùng spread giả định (mặc định 2 pip); cặp chéo như GBP/NZD, EUR/NZD thường rộng hơn cặp chính [BASE]. Có số thật của sàn thì quét lại với `--spread-pips` hoặc `--spread-map`.

## Định dạng trả lời

```
# Quét FOREX · {n} cặp · nến đã đóng đến {thời điểm, múi giờ} · nguồn Yahoo Finance
TÓM TẮT: CÓ KẾ HOẠCH {a} · SẮP KÍCH HOẠT {b} · THEO DÕI {c} · KHÔNG VÀO ĐƯỢC {d} · ĐỨNG NGOÀI {e}
1. CÓ KẾ HOẠCH: từng cặp theo mẫu báo cáo của chart-playbook (kèm hình kế hoạch và ba hình khung), hoặc "không có cặp nào"
2. SẮP KÍCH HOẠT: cặp · hướng · mức giá và nến cần chờ · mức hủy · kế hoạch tham khảo (mốc kích hoạt, dừng lỗ, mục tiêu, RR tối đa) kèm hình kế hoạch;
   cặp không vẽ được thì nêu lý do (đang bị chặn, hoặc không phương án đạt chuẩn)
3. THEO DÕI: một dòng mỗi cặp (chờ gì, ở mức nào), kèm hình kế hoạch nếu có (chưa phá P1 thì nói rõ chưa có mục tiêu); KHÔNG VÀO ĐƯỢC: một dòng mỗi cặp
4. ĐỨNG NGOÀI: danh sách ngắn, nhóm theo lý do
CẢNH BÁO: dữ liệu cũ (nếu có), trùng đồng tiền, spread giả định, cặp chéo ngoài mẫu hiệu chỉnh (*)
Giả định và giới hạn: không phải lời khuyên đầu tư; backtest chưa thấy lợi thế
```

Trả lời "không có cặp nào đủ điều kiện hôm nay" khi đúng như vậy: bộ quy tắc được thiết kế để bỏ qua nhiều thời điểm [DOC tr.23, 37, 42] và ép ra một lệnh là làm trái ý tưởng gốc.

## Những điều không làm

- **Không tự chọn cặp** "đẹp" ngoài kết quả quét, không bỏ cặp bất tiện, không thêm cặp ngoài danh sách khi người dùng chưa nói.
- **Không coi SẮP KÍCH HOẠT là điểm vào.** Điểm vào là nến đã đóng cửa kích hoạt; xem `chart-playbook/references/entry-timing.md`. Mốc tham khảo trên hình kế hoạch cũng vậy: là điểm vào tốt nhất có thể, RR trên hình là RR tối đa, giá thật là giá đóng cửa của nến kích hoạt.
- **Không tự đặt điểm vào, dừng lỗ hay mục tiêu** cho cặp mà bảng không vẽ kế hoạch (đang bị chặn, hoặc không phương án đạt chuẩn), kể cả khi người dùng muốn thấy hình: nói lý do và dặn chờ quét lại. Hình chỉ vẽ con số có trong bảng; mũi tên là kịch bản có điều kiện, không phải dự báo. Cặp THEO DÕI chưa phá P1 cũng vậy: không ghi mục tiêu hay RR, dù người dùng đòi "kéo extension" (extension chỉ có sau khi phá).
- **Không đổi ngưỡng hay quy tắc để có thêm kèo** (ví dụ nới "quá xa EMA", bỏ lọc phân kỳ). Bảng là đầu ra của bộ quy tắc như nó đang có.
- **Không bịa số.** Mọi giá, RR trong câu trả lời lấy từ kết quả quét hoặc `analyze`; tải không được thì nói thẳng và xin CSV.
- **Không đặt lệnh, không hứa lợi nhuận, không nói bộ skill có lợi thế.** Backtest cơ học (`chart-playbook/references/backtest-summary.md`): Forex lỗ trung bình, crypto lãi nhờ lệnh bán trong một giai đoạn giảm mạnh, không hơn vào ngẫu nhiên một cách rõ ràng. Quét 24 cặp là 24 lần thử: tín hiệu do ngẫu nhiên không hiếm.
- **Không đụng vào biểu đồ đang mở của người dùng** (đổi mã, khung, chỉ báo, layout); dữ liệu lấy từ script hoặc CSV.
- **Nhớ giới hạn của dữ liệu:** Yahoo dựng lại nến (không khối lượng, lệch vài pip so với sàn), nến 15m chỉ có 60 ngày gần nhất, endpoint không chính thức nên có thể đổi hoặc chặn. Chưa xét swap, trượt giá, ký quỹ, tin tức.

## Tệp đi kèm

- `chart-playbook/scripts/scan_fx.py`: bộ quét (`list` in danh sách cặp, `selftest` kiểm không cần mạng, `--help` xem hết tùy chọn); ghi `ke-hoach.json` cho cặp có thể vào lệnh; `--render` vẽ hình kế hoạch và ba hình khung, `--plan-only` chỉ vẽ hình kế hoạch, `--keep N` giữ N bộ hình mới nhất mỗi cặp ở `nhận định/<MÃ>/` (mặc định 1).
- `chart-playbook/scripts/fetch_fx.py`, `chart-playbook/scripts/chart_calc.py`, `chart-playbook/scripts/render_chart.py`: tải nến, phân tích, vẽ hình (script quét gọi lại đúng các script này; `render_chart.py plan` vẽ hình kế hoạch; `render_chart.py prune` dọn các bộ hình cũ đã có, mặc định chỉ liệt kê).
- `chart-playbook/references/entry-timing.md`, `chart-playbook/references/fx-profile.md`, `chart-playbook/references/backtest-summary.md`, `chart-playbook/references/report-template.md`: thời điểm vào lệnh, hồ sơ FX và cách đổi ra lot, kết quả backtest, mẫu báo cáo.
- `evals/`: ba tình huống kiểm hành vi của agent (quét theo đúng danh sách và không bịa số; kết quả có dữ liệu cũ và trùng đồng tiền; hình kế hoạch chỉ cho cặp có thể vào, kể cả THEO DÕI; không tự đặt số cho cặp bị chặn và không ghi mục tiêu khi chưa phá P1).

Skill liên quan: `chart-playbook` (điều phối từng cặp), `chart-trend-filter`, `chart-setup-ema-value-zone`, `chart-setup-breakout-retest`, `chart-risk-plan`. Quét tìm riêng **mẫu TPS (Thùng Phá Sảnh)** của người dùng (không phải setup A hay B) là skill `chart-tps-scan`; lượt quét này không dò TPS.
