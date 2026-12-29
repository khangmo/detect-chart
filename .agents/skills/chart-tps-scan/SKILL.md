---
name: chart-tps-scan
description: "Rà soát cả danh sách 24 cặp FOREX của người dùng để tìm mẫu TPS (Thùng Phá Sảnh): tải nến công khai, lọc xu hướng 4h, dò trên nến 15m đã đóng (đường xu hướng của nhịp hồi, phá đường và vượt EMA34, test lại hộp, hình thành Dow), xếp loại CÓ TPS, SẮP KÍCH HOẠT, THEO DÕI, KHÔNG VÀO ĐƯỢC, ĐÃ QUA, KHÔNG CÓ TPS, vẽ hình kế hoạch (đường xu hướng, hộp, mức Dow, điểm vào, dừng lỗ, mục tiêu) và lập nhận định có điều kiện. Dùng khi người dùng nói 'rà soát các cặp FOREX xem có cặp nào theo mô hình TPS không', 'quét TPS', 'cặp nào đang có Thùng Phá Sảnh', 'TPS forex hôm nay', kể cả khi không nêu danh sách cặp. Không dùng cho một cặp riêng lẻ (dùng chart-setup-tps), cho tìm cơ hội theo setup A, B (dùng chart-fx-scan), crypto hay vàng. Không đặt lệnh, không bảo đảm lợi nhuận. EN: scan the user's 24 FX pairs for the TPS pattern."
metadata:
  version: "1.16.0"
  language: "vi, kèm tóm tắt EN"
  source: "Bộ dò chart-playbook/scripts/tps.py và scan_tps.py; định nghĩa TPS từ lời và ảnh của người dùng [ADD]"
---

# Rà soát FOREX tìm mẫu TPS (Thùng Phá Sảnh)

> **EN TL;DR.** When the user asks to scan their FX pairs for the TPS pattern, scan ALL 24 pairs below with `chart-playbook/scripts/scan_tps.py`. It downloads public candles (Yahoo Finance, read-only GET), filters by the 4h trend (4h close above both EMA 34 and 89 for buys, below both for sells), and looks for the pattern on closed 15m candles: a descending (or ascending) line through the pullback's lower highs (3+ touches), a close that breaks the line and reclaims EMA 34, a retest of the box, then a close beyond the high (low) made after the break, which is the trigger. Buckets: HAS TPS (trigger just closed, RR after spread acceptable, nothing blocks it), ABOUT TO TRIGGER (testing the box), WATCH (line ready or broken, waiting), TRIGGERED BUT BLOCKED, PASSED (older than 2 bars: do not chase), NO TPS. TPS is rare: "no pair has it" is the normal answer. All thresholds are the bundle's own additions from the user's description and example images; there are no statistics, and scanning 24 pairs invites chance signals. Present scenarios, never signals; never place orders.

**Nhãn nguồn:** [DOC tr.N] tài liệu gốc · [BASE] kiến thức nền · [ADD] bổ sung của người soạn. Skill này và mẫu TPS là [ADD] hoàn toàn (xem `chart-setup-tps`); tài liệu gốc chỉ dạy crypto và còn khuyên chưa vững crypto thì đừng sang forex [DOC tr.54, 68].

## Danh sách cặp (của người dùng)

Khi được nhờ rà soát TPS mà người dùng không nêu cặp nào, quét **đủ 24 cặp** (cùng danh sách với `chart-fx-scan`), không bỏ cặp nào và không thêm cặp nào:

```
EUR/USD, GBP/USD, USD/JPY, AUD/USD, USD/CAD, USD/CHF, NZD/USD,
EUR/GBP, EUR/JPY, EUR/AUD, EUR/CAD, EUR/CHF, EUR/NZD,
GBP/JPY, GBP/AUD, GBP/CAD, GBP/CHF, GBP/NZD,
AUD/JPY, AUD/CAD, AUD/CHF, AUD/NZD,
NZD/JPY, NZD/CAD
```

Chỉ muốn vài cặp thì truyền `--pairs EUR/USD,GBP/JPY`. 15 cặp chéo nằm ngoài mẫu hiệu chỉnh của hồ sơ FX (dấu *): nói rõ khi nhắc tới chúng [ADD].

## Quy trình

1. **Hỏi ngắn những gì thiếu (không chặn việc quét):** vốn và mức lỗ chấp nhận mỗi lệnh (chỉ cần khi có cặp CÓ TPS; thiếu thì lấy 0.5% vốn làm ví dụ và nói rõ đó chỉ là ví dụ); spread thật của sàn, nhất là cặp chéo; cặp nào vừa dính 3 lệnh dừng lỗ liên tiếp (cặp đó nghỉ, `chart-risk-plan`). Múi giờ mặc định UTC+7.
2. **Quét.** Tạo thư mục mới cho lượt quét (ví dụ `quet-tps/20261222-1400`) rồi chạy từ **thư mục làm việc của người dùng** (không phải thư mục skills, để kết quả và `nhận định/<MÃ>/` nằm trong thư mục làm việc). `THU_MUC_SKILLS` là thư mục skills của agent (Claude Code: `%USERPROFILE%\.claude\skills` trên Windows, `~/.claude/skills` trên Mac và Linux). Cần Python 3; có matplotlib thì thêm `--render` để vẽ hình:

   ```
   python -B -I THU_MUC_SKILLS/chart-playbook/scripts/scan_tps.py --out-dir quet-tps/20261222-1400 --tz 7 [--spread-pips 2] [--spread-map GBPNZD=4] [--render [--full]] [--keep-scans N]
   ```

   Script tải nến bằng `fetch_fx.py` (chỉ GET công khai tới Yahoo Finance: mã cặp, khung và khoảng thời gian, không có thông tin người dùng), bỏ nến đứng im (cao bằng thấp, hay gặp ngày lễ) rồi dò TPS cho từng cặp, chạy `analyze` cho cặp có TPS hoặc đang hình thành (khung 1h để lấy ATR, quá xa EMA, phân kỳ), ghi `tps.md`, `tps.json` và trong thư mục từng cặp `a.json`, `bao-cao.txt`, `tps-ke-hoach.json`. Mất chừng vài chục giây cho 24 cặp (chủ yếu là tải). Muốn dùng lại nến đã tải (kể cả thư mục của một lượt `chart-fx-scan`): thêm `--no-fetch` và `--out-dir` trỏ vào thư mục đó (script ghi thêm tệp vào đó). Yahoo chặn hoặc giới hạn thì nhờ người dùng xuất CSV nến 15m, 1h, 4h rồi dùng `--no-fetch`. Quét xong, các lượt cũ hơn trong cùng thư mục cha tự rút về `tps.md`, `tps.json` và `tps-ke-hoach.json` (cùng cách với `chart-fx-scan`; đặt tên lượt quét theo dạng `YYYYMMDD-HHMM`; `--keep-scans 0` là không dọn).
3. **Đọc bảng** (đúng như script in, không tự xếp lại):

   | Nhóm | Nghĩa | Việc làm |
   |---|---|---|
   | CÓ TPS · CÓ KẾ HOẠCH | nến kích hoạt đã đóng (tối đa 2 nến trước), RR tới đỉnh neo ≥ 1 sau spread, có dừng lỗ từ 1 ATR 1h, không bị chặn | nhận định đầy đủ: đường, nến phá, test, mức Dow, vào, hai dừng lỗ, mục tiêu 1, RR, khối lượng, cờ cảnh báo |
   | TPS SẮP KÍCH HOẠT | đã phá đường và đang test hộp, chờ nến đóng cửa vượt (thủng) mức Dow | nêu mức Dow, hộp, mốc hủy; **chưa phải điểm vào** |
   | THEO DÕI | đường đủ điểm chạm và giá đã về VGT, hoặc đã phá và chờ quay lại test | một dòng: chờ gì, ở mức nào |
   | KÍCH HOẠT NHƯNG KHÔNG VÀO ĐƯỢC | đã kích hoạt nhưng quá xa EMA, phân kỳ ngược hướng, RR chưa tới 1, giá đã vượt đỉnh neo, hoặc mọi dừng lỗ dưới 1 ATR 1h | nêu lý do; bỏ qua; không đổi ngưỡng để "ra thêm kèo" |
   | ĐÃ QUA | kích hoạt cách đây vài nến tới 4 giờ | nêu để biết, **không đuổi** |
   | KHÔNG CÓ TPS | 4h giữa hai EMA (không xét) hoặc 4h có hướng mà chưa có đường nào đủ điều kiện | nhóm lý do, một dòng mỗi nhóm |

   Báo cáo luôn có dòng **mức hiếm**: số lần TPS kích hoạt trong dữ liệu đã tải của chính lượt quét; đó là thước đo để người dùng không kỳ vọng nhiều cặp mỗi ngày.
4. **Hình.** Cặp CÓ TPS, SẮP KÍCH HOẠT và THEO DÕI có kế hoạch vẽ được có hình `<MÃ>_<thời điểm>_15m_tps.png` trong `nhận định/<MÃ>/` (`--render`): nến, EMA 34 và 89, **đường xu hướng và các điểm chạm**, nến phá, hộp test lại, đáy (đỉnh) test, mức Dow, nến kích hoạt, điểm vào (số 1), mục tiêu (số 2), dừng lỗ (số 3), RR sau phí và thẻ điều kiện. Hình chỉ vẽ con số đã tính cho bảng. `--full` vẽ thêm ba hình khung (1h, 15m, 4h) của bộ skill cho cặp CÓ TPS. `--render` còn vẽ **hình đủ yếu tố** trong thư mục cặp (`du-yeu-to.png`, ca 1h là `du-yeu-to-1h.png`) cho mọi ca còn đáng xem, **kể cả ca bị chặn**: đường của TPS, Fibo hồi, Fibo mở rộng, mức Dow; hình này không có điểm vào và không đổi nhóm của cặp nào. Người dùng muốn thấy mọi hình dáng giống TPS để tự quyết, nên gửi cả các hình đó, kèm lý do bị chặn. **Xem hình trước khi gửi:** số trên hình phải khớp bảng, đường đi qua đúng các đỉnh, mũi tên đúng phía. Muốn vẽ lại riêng một cặp: `python -B -I THU_MUC_SKILLS/chart-playbook/scripts/render_chart.py plan --spec THU_MUC_CAP/tps-ke-hoach.json --analysis THU_MUC_CAP/a.json --dir THU_MUC_CAP`.
5. **Nhận định cho từng cặp CÓ TPS và SẮP KÍCH HOẠT** theo `chart-setup-tps` (và mẫu báo cáo của `chart-playbook` khi cần nhận định đầy đủ): dùng dữ liệu đã có trong thư mục cặp (không tải lại để nến khớp bảng). Cần giải thích vì sao một cặp có hoặc không có TPS thì chạy `python -B -I THU_MUC_SKILLS/chart-playbook/scripts/tps.py explain --dir THU_MUC_CAP`.
6. **Các cặp còn lại:** một dòng mỗi cặp hoặc mỗi nhóm lý do. Không viết dài cho cặp KHÔNG CÓ TPS.
7. **Kiểm tra chéo trước khi trả lời:** dữ liệu cũ (nến cuối đóng cửa cách đây hơn 3 giờ, thường là cuối tuần: không nói "vào ngay", dặn quét lại khi thị trường mở); trùng đồng tiền (nhiều cặp cùng hướng một đồng tiền là gần như một ý tưởng, đừng cộng rủi ro, `chart-risk-plan`); bộ skill chính (`chart-fx-scan`) xếp cặp đó thế nào (TPS trên 15m đòi 4h và 1h cùng chiều, TPS trên 1h chỉ đòi 4h, nên vẫn có thể TPS báo mà bảng chính bảo đứng ngoài: nêu cả hai và nói rủi ro cao hơn); tin tức và quyết định lãi suất nằm ngoài bộ skill, nhắc người dùng tự kiểm; spread giả định 2 pip, cặp chéo thường rộng hơn.

## Định dạng trả lời

```
# Rà soát TPS · {n} cặp · nến đã đóng đến {thời điểm, múi giờ} · nguồn Yahoo Finance
TÓM TẮT: CÓ TPS {a} · SẮP KÍCH HOẠT {b} · THEO DÕI {c} · KHÔNG VÀO ĐƯỢC {d} · ĐÃ QUA {e} · KHÔNG CÓ TPS {f}
MỨC HIẾM: {x} lần TPS kích hoạt trong {y} ngày dữ liệu 15m của {z} cặp (cùng bộ dò)
1. CÓ TPS · CÓ KẾ HOẠCH: từng cặp (đường và điểm chạm, nến phá, test, mức Dow, vào, dừng lỗ sát và rộng kèm ATR 1h, mục tiêu 1, RR sau phí, khối lượng, cờ) kèm hình; hoặc "không có cặp nào"
2. SẮP KÍCH HOẠT: cặp · hướng · mức Dow · hộp · mốc hủy · kế hoạch tham khảo (RR tối đa) kèm hình
3. THEO DÕI: một dòng mỗi cặp · KHÔNG VÀO ĐƯỢC: một dòng mỗi cặp kèm lý do · ĐÃ QUA: nêu để biết
4. KHÔNG CÓ TPS: nhóm theo lý do (4h giữa hai EMA: ...; có hướng nhưng chưa có đường: ...)
CẢNH BÁO: dữ liệu cũ, trùng đồng tiền, spread giả định, cặp ngoài mẫu hiệu chỉnh (*), bộ skill chính đứng ngoài, dừng lỗ ngắn dưới 1 ATR 1h
Giả định và giới hạn: TPS là [ADD], chưa có thống kê, không phải lời khuyên đầu tư
```

Trả lời "hôm nay không cặp nào có TPS" khi đúng như vậy: mẫu hiếm, và ép ra một lệnh là làm trái ý tưởng gốc của bộ skill [DOC tr.23, 37, 42].

## Những điều không làm

- **Không tự chọn cặp** "đẹp", không bỏ cặp bất tiện, không thêm cặp ngoài danh sách khi người dùng chưa nói.
- **Không nới ngưỡng để ra thêm TPS** (`--params`, `--min-stop-atr 0`) khi người dùng không yêu cầu; nếu họ yêu cầu thì làm, nói đã đổi gì và rằng kết quả sẽ không còn là mẫu hiếm (hoặc là dừng lỗ dưới quy tắc 1 ATR của bộ skill).
- **Không coi SẮP KÍCH HOẠT, THEO DÕI là điểm vào.** Điểm vào là nến đã đóng cửa kích hoạt; mốc tham khảo trên hình là điểm vào tốt nhất có thể, RR trên hình là RR tối đa.
- **Không tự đặt điểm vào, dừng lỗ, mục tiêu** cho cặp mà bảng không vẽ kế hoạch; không ghi Fibo extension khi giá chưa phá đỉnh neo.
- **Không nói TPS có lợi thế.** Chưa có thống kê; ví dụ của người dùng chọn sau khi biết kết quả; quét 24 cặp là 24 lần thử.
- **Không bịa số.** Mọi giá, RR trong câu trả lời lấy từ kết quả quét; tải không được thì nói thẳng và xin CSV.
- **Không đặt lệnh, không động vào biểu đồ đang mở của người dùng** (đổi mã, khung, chỉ báo, layout); dữ liệu lấy từ script hoặc CSV.
- Nhớ giới hạn dữ liệu: Yahoo dựng lại nến (không khối lượng, lệch vài pip), nến 15m chỉ có 60 ngày gần nhất, endpoint không chính thức.

## Tệp đi kèm

- `chart-playbook/scripts/scan_tps.py` (bộ quét; `selftest` kiểm không cần mạng), `chart-playbook/scripts/tps.py` (bộ dò: `detect`, `explain`, `history`), `chart-playbook/scripts/fetch_fx.py`, `chart-playbook/scripts/chart_calc.py`, `chart-playbook/scripts/render_chart.py` (lệnh `plan` vẽ hình TPS).
- `chart-playbook/references/fx-profile.md`, `chart-playbook/references/backtest-summary.md`, `chart-playbook/references/report-template.md`.
- Skill liên quan: `chart-setup-tps` (định nghĩa), `chart-trendline`, `chart-fx-scan` (quét theo setup A và B), `chart-playbook`, `chart-risk-plan`.
- `evals/`: hai tình huống (quét đủ 24 cặp, nhận "không có" và không bịa; không tự nới ngưỡng để ra thêm TPS).
