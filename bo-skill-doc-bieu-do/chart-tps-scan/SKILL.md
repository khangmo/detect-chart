---
name: chart-tps-scan
description: "Rà soát cả danh sách 24 cặp FOREX của người dùng tìm mẫu TPS (Thùng Phá Sảnh) theo luật họ chốt, trên nến 15m và 1h: CÓ TPS, CHỜ PHÁ DOW, ĐÃ QUA, KHÔNG CÓ TPS, kèm điểm vào, dừng lỗ, đỉnh neo, 2R, cờ cần cân nhắc và hình. Có chế độ tìm lại cả quá khứ (backtest) với trang xem lọc và phóng to hình. Dùng khi người dùng nói 'rà soát các cặp FOREX xem có cặp nào theo mô hình TPS không', 'quét TPS', 'cặp nào đang có Thùng Phá Sảnh', 'TPS forex hôm nay', 'tìm TPS trong quá khứ', 'backtest TPS', kể cả khi không nêu danh sách cặp. Không dùng cho một cặp riêng lẻ (dùng chart-setup-tps), cho setup A, B (dùng chart-fx-scan), crypto hay vàng. Không đặt lệnh, không bảo đảm lợi nhuận. EN: scan or backtest the user's 24 FX pairs for the TPS pattern on 15m and 1h."
metadata:
  version: "1.13.0"
  language: "vi, kèm tóm tắt EN"
  source: "Bộ dò chart-playbook/scripts/tps.py và scan_tps.py; luật TPS do người dùng chốt ngày 25/12/2026 [ADD]"
---

# Rà soát FOREX tìm mẫu TPS (Thùng Phá Sảnh)

> **EN TL;DR.** When the user asks to scan their FX pairs for TPS, scan ALL 24 pairs below with `chart-playbook/scripts/scan_tps.py --out-dir NEW_FOLDER --render`. It downloads public candles (Yahoo Finance, read-only GET) and applies the user's rules on closed 15m and 1h candles (see `chart-setup-tps`): every case with at least one of the three optional conditions is shown; concerns are flags, not filters. Buckets per pair and frame: HAS TPS (Dow just broken), WAITING FOR THE DOW BREAK, PASSED (do not chase), NONE. To search the past (about 60 days of 15m data), add `--backtest`: it writes a filterable gallery `index.html` with a full-screen viewer, a CSV list and a results table. The backtest showed no edge on 15m and a weak one on 1h; say so. Present scenarios, never signals; never place orders.

**Nhãn nguồn:** [DOC tr.N] tài liệu gốc · [BASE] kiến thức nền · [ADD] bổ sung của người soạn. Mẫu TPS là [ADD] hoàn toàn (xem `chart-setup-tps`); tài liệu gốc chỉ dạy crypto và còn khuyên chưa vững crypto thì đừng sang forex [DOC tr.54, 68].

## Danh sách cặp (của người dùng)

Khi được nhờ rà soát TPS mà người dùng không nêu cặp nào, quét **đủ 24 cặp** (cùng danh sách với `chart-fx-scan`, không có vàng), không bỏ cặp nào và không thêm cặp nào:

```
EUR/USD, GBP/USD, USD/JPY, AUD/USD, USD/CAD, USD/CHF, NZD/USD,
EUR/GBP, EUR/JPY, EUR/AUD, EUR/CAD, EUR/CHF, EUR/NZD,
GBP/JPY, GBP/AUD, GBP/CAD, GBP/CHF, GBP/NZD,
AUD/JPY, AUD/CAD, AUD/CHF, AUD/NZD,
NZD/JPY, NZD/CAD
```

Chỉ muốn vài cặp thì truyền `--pairs EUR/USD,GBP/JPY`. 15 cặp chéo nằm ngoài mẫu hiệu chỉnh của hồ sơ FX (dấu *): nói rõ khi nhắc tới chúng [ADD].

## Quét hiện tại

1. **Hỏi ngắn những gì thiếu (không chặn việc quét):** spread thật của sàn, nhất là cặp chéo; vốn và mức lỗ mỗi lệnh nếu người dùng muốn biết khối lượng (`chart-risk-plan`); cặp nào vừa dính 3 lệnh dừng lỗ liên tiếp. Múi giờ mặc định UTC+7.
2. **Quét.** Chạy từ **thư mục làm việc của người dùng** (không phải thư mục skills), mỗi lượt một thư mục mới đặt tên theo ngày giờ. `THU_MUC_SKILLS` là thư mục skills của agent (Claude Code: `%USERPROFILE%\.claude\skills` trên Windows, `~/.claude/skills` trên Mac và Linux):

   ```
   python -B -I THU_MUC_SKILLS/chart-playbook/scripts/scan_tps.py --out-dir quet-tps/20261228-0900 --render [--spread-pips 1.5] [--spread-map GBPNZD=4] [--tz 7]
   ```

   Script tải nến bằng `fetch_fx.py` (chỉ GET công khai tới Yahoo Finance, không có thông tin người dùng), dò cả 15m và 1h, chạy `analyze` cho cặp có ca (để gắn cờ phân kỳ, bộ skill chính), ghi `tps.md`, `tps.json`, và trong thư mục từng cặp `a.json`, `bao-cao.txt`, `tps-ke-hoach.json`. `--no-fetch` dùng lại nến đã tải trong `--out-dir`. Lượt cũ trong cùng thư mục cha tự rút về tóm tắt (`--keep-scans 0` là không dọn). Spread mặc định 2 pip.
3. **Đọc bảng** (đúng như script in):

   | Nhóm | Nghĩa | Việc làm |
   |---|---|---|
   | CÓ TPS | nến phá Dow vừa đóng | nêu vào, hai dừng lỗ, đỉnh neo kèm RR, 2R, điều kiện thiếu, cờ; kèm hình |
   | CHỜ PHÁ DOW | đã có đáy, đỉnh, đáy cao hơn | nêu mức phải vượt (thủng); **chưa phải điểm vào**; kèm hình |
   | ĐÃ QUA | phá Dow cách đây vài nến | một dòng, **không đuổi** |
   | KHÔNG CÓ TPS | theo lý do | một dòng mỗi nhóm lý do |

4. **Hình** (`--render`): ca CÓ TPS, CHỜ PHÁ DOW, ĐÃ QUA có hình `<MÃ>_<thời điểm>_<khung>_tps.png` trong `nhận định/<MÃ>/`: nến, EMA 34 và 89, đỉnh neo và điểm 1-2-3, đường xu hướng và nến phá, mức Dow, điểm vào, hai dừng lỗ, đỉnh neo, 2R, danh sách điều kiện. Python đang chạy thiếu matplotlib thì tự gọi Python khác có (như `render_chart.py`). **Xem hình trước khi gửi**; đường xu hướng không được cắt nến trước điểm phá.
5. **Kiểm tra chéo trước khi trả lời:** dữ liệu cũ (cuối tuần, ngày nghỉ: không nói "vào ngay", dặn quét lại); trùng đồng tiền; tin tức và lãi suất (ngoài bộ skill, nhắc người dùng tự kiểm); spread giả định.

## Tìm lại quá khứ (backtest)

Khi người dùng nhờ "tìm TPS trong quá khứ", "backtest TPS":

```
python -B -I THU_MUC_SKILLS/chart-playbook/scripts/scan_tps.py --backtest --out-dir quet-tps/backtest-20261228 [--spread-pips 1.5] [--pairs ...]
```

Tải trọn nến 15m (59 ngày, Yahoo không cho hơn) và 250 ngày nến 1h, tìm mọi ca (không nhìn trước), ghi `tps.md` (bảng thống kê theo khung và số điều kiện phụ, có đối chứng vào ngẫu nhiên), `tin-hieu.csv`, hình trong `hinh/` và **`index.html`**: lọc theo cặp, khung, phía, số điều kiện, kết quả; bấm vào hình thì phóng to kín màn hình, phím ← → chuyển hình, Esc đóng. Mất vài phút và khoảng 70 MB cho 24 cặp. Gửi người dùng đường dẫn `index.html` và vài hình tiêu biểu **cả ca thắng lẫn ca thua**, không chọn ca đẹp.

## Định dạng trả lời (quét hiện tại)

```
# Rà soát TPS · {n} cặp · nến đã đóng đến {thời điểm, múi giờ} · nguồn Yahoo Finance
TÓM TẮT: CÓ TPS {a} · CHỜ PHÁ DOW {b} · ĐÃ QUA {c} · KHÔNG CÓ {d}
1. CÓ TPS: cặp · khung · hướng · đạt x/3 (thiếu gì) · vào · SL sát, rộng · đỉnh neo (RR) · 2R · cờ · hình; hoặc "không có"
2. CHỜ PHÁ DOW: cặp · khung · mức phải vượt/thủng · SL · đạt x/3 · hình
3. ĐÃ QUA: một dòng mỗi ca
CẢNH BÁO: dữ liệu cũ, trùng đồng tiền, spread giả định, cặp chéo (*)
Giới hạn: kịch bản có điều kiện; backtest 15m không hơn ngẫu nhiên, 1h chưa đủ mẫu; không phải lời khuyên đầu tư
```

## Những điều không làm

- **Không tự chọn cặp "đẹp"**, không bỏ cặp bất tiện, không thêm cặp ngoài danh sách khi người dùng chưa nói.
- **Không loại ca vì cờ** (dừng lỗ ngắn, đỉnh neo gần, xa EMA...): người dùng tự quyết; nhưng phải nêu cờ.
- **Không đổi ngưỡng** khi người dùng không yêu cầu.
- **Không coi CHỜ PHÁ DOW là điểm vào**, không đuổi ĐÃ QUA.
- **Không nói TPS có lợi thế**, không bịa số; tải không được thì nói thẳng và xin CSV nến 15m, 1h, 4h.
- **Không đặt lệnh, không động vào biểu đồ đang mở của người dùng.**
- Nhớ giới hạn dữ liệu: Yahoo dựng lại nến (lệch vài pip), nến 15m chỉ có 60 ngày, endpoint không chính thức.

## Tệp đi kèm

- `chart-playbook/scripts/scan_tps.py` (quét, `--backtest`, `selftest` không cần mạng), `chart-playbook/scripts/tps.py` (bộ dò), `chart-playbook/scripts/tps_chart.py` (hình và trang xem), `chart-playbook/scripts/fetch_fx.py`.
- `chart-playbook/references/fx-profile.md`, `chart-playbook/references/backtest-summary.md`.
- Skill liên quan: `chart-setup-tps` (luật), `chart-trendline`, `chart-fx-scan` (quét theo setup A và B), `chart-playbook`, `chart-risk-plan`.
- `evals/`: hai tình huống (quét đủ 24 cặp và trình bày đúng nhóm; không tự loại hay tự đổi luật).
