---
name: chart-risk-plan
description: "Kế hoạch vốn và kỷ luật giao dịch: mức lỗ cố định mỗi lệnh, công thức khối lượng theo khoảng cách dừng lỗ, RR tối thiểu 1:1 (ưu tiên 1:2), kỳ vọng mỗi lệnh và tỷ lệ thắng hòa vốn, chốt 50% rồi dời dừng lỗ về hòa vốn, hạn mức ngày/tháng, nghỉ sau 3 lần dính dừng lỗ, không bình quân giá xuống, nhật ký và quy trình kiểm chứng 6 tháng. Dùng mỗi khi người dùng chuẩn bị vào lệnh, hỏi 'vào bao nhiêu', 'all-in được không', 'cắt lỗ thế nào', 'dừng lỗ xa quá', 'DCA có nên không', 'đặt TP thế nào', hoặc muốn đánh giá một hệ thống giao dịch. EN: position sizing, fixed risk per trade, limits, journaling and validation."
metadata:
  version: "1.12.4"
  language: "vi, kèm tóm tắt EN"
  source: "Jesse Livermore Fibo.pdf, Bài 4 và 7 (tr.35-37, 51-65, 73-76)"
---

# Kế hoạch vốn và kỷ luật

> **EN TL;DR.** Before any entry define entry, stop and target with RR of at least 1:1 (prefer 1:2), then size the position from a fixed money risk: `position = risk_amount / (stop_distance_pct + round_trip_cost_pct)`, RR counted after fees or spread, capped at about 10% of equity per trade; a wide stop means a smaller position. Take 50% off at the first target and move the stop to entry. Stop trading an asset after 3 consecutive stop-outs, respect daily and monthly limits, never average down, never go all-in, keep a journal, and validate any system for at least 6 months before trusting it. Track expectancy, not only win rate.

**Nhãn nguồn:** [DOC tr.N] tài liệu gốc · [BASE] kiến thức nền · [ADD] bổ sung của người soạn.

## Vì sao đặt phần này lên hàng đầu

Tài liệu nói thẳng: mọi thứ là xác suất, công việc của trader là kiểm soát rủi ro [DOC tr.73]; quan trọng nhất là quản trị tiền và đi tiền; còn tiền thì còn giao dịch [DOC tr.59]. Phần kỹ thuật (EMA, Fibo, phân kỳ) có thể sai bất cứ lúc nào, còn phần này là thứ giữ bạn sống sót khi nó sai. Bộ skill coi đây là nền tảng chính, và ưu tiên nó hơn mọi lời khuyên "thấy kèo sáng thì vào mạnh".

## 1. Trước khi vào lệnh

Phải có đủ ba thứ: điểm vào, dừng lỗ, chốt lời [DOC tr.36]. Rồi:
- **RR ≥ 1:1**, ưu tiên 1:2 (cắt 50$ thì chốt 100$) [DOC tr.36]. Tính **sau phí và spread** [ADD], xem mục 2.
- **Nghĩ tới kịch bản thua trước:** thua thì mất bao nhiêu, tâm lý có chịu được không, rồi mới vào [DOC tr.57].
- Đặt dừng lỗ ở hỗ trợ gần nhất [DOC tr.37]; dừng lỗ là bắt buộc, không có "thần kỳ" nào thay được [DOC tr.38, 42].
- **Ghi khoảng cách dừng lỗ theo cả % và ATR của khung chính** [ADD]. Dừng lỗ nhỏ hơn 1 ATR dễ bị quét bởi nhiễu bình thường của một nến, dù RR trên giấy rất đẹp (ví dụ RR 16 với dừng lỗ 0,75 ATR). Dừng lỗ xa thì công thức khối lượng tự nhỏ lại; dừng lỗ gần thì khối lượng chạm trần 10% vốn nên mức lỗ thực tế còn nhỏ hơn mức đã định.
- **Mục tiêu có RR < 1 với dừng lỗ đã chọn thì bỏ**; không còn mục tiêu nào đạt chuẩn thì kèo chưa đủ chuẩn (`chart-fib-extension`).

## 2. Mức lỗ cố định và khối lượng

```
khối_lượng (tiền) = mức_lỗ_tiền / (khoảng_cách_dừng_lỗ_% + phí_khứ_hồi_%)    (khoảng_cách = |vào − dừng_lỗ| / vào)
RR sau phí        = (quãng_lãi − phí_khứ_hồi) / (quãng_lỗ + phí_khứ_hồi)
khối_lượng ≤ 10% vốn / lệnh (trần mặc định, hồ sơ crypto)         [10%: DOC tr.57–58; dùng làm trần: ADD]
```

**Phí và spread** [ADD; tài liệu gốc không nói tới]. Bỏ qua phí thì RR đẹp hơn thật và khi thua mất nhiều hơn đã định: phí 0.1% mỗi chiều với dừng lỗ 1% làm một kèo RR 1.0 chỉ còn 0.67, và thua thì mất 1.2 lần mức định trước. `chart_calc.py analyze` trừ phí theo loại tài sản đoán từ tên mã, là **giả định**: crypto 0.1% mỗi chiều (mức spot cơ bản phổ biến), cặp tiền 2 pip khứ hồi, vàng XAUUSD 0.005% mỗi chiều (khoảng 0.36 USD/oz khứ hồi; 1 pip vàng = 0.10 USD/oz), mã khác (bạc, chỉ số, cổ phiếu) không đoán. **Hỏi phí thật của người dùng** rồi truyền `--fee PHẦN_TRĂM_MỖI_CHIỀU` và `--spread-pips SỐ_PIP` (0 = không tính); báo cáo luôn nói đã trừ gì. Dừng lỗ càng ngắn thì phí chiếm càng lớn.

**Trần 10% là quy tắc của giao dịch spot, không áp cho FX và vàng ký quỹ** [ADD]. Dừng lỗ càng gần thì công thức càng đòi khối lượng lớn: dừng lỗ 0.87% cho mức lỗ 0.5% vốn cần giá trị danh nghĩa bằng 57% vốn (USDJPY mẫu, đã gồm spread 2 pip: 5.662 trên vốn 10.000). Trần 10% sẽ chặn còn 1.000 và chỉ mất 8.83 thay vì 50, hỏng mục đích của mức lỗ cố định. Vì vậy hồ sơ `fx` của `chart_calc.py analyze` không đặt trần (ghi đè được bằng `--cap-pct X`, và `size EQUITY RISK ENTRY STOP 0` cho lệnh `size`); thay vào đó phải kiểm riêng:
- **Ký quỹ:** ký quỹ cần = giá trị danh nghĩa (theo tiền tài khoản) / đòn bẩy của sàn, cộng các lệnh đang mở, phải nhỏ hơn nhiều vốn khả dụng.
- **Đổi ra lot** (1 lot chuẩn = 100.000 đơn vị tiền cơ sở): USD là tiền cơ sở (USDJPY) thì đơn vị bằng giá trị danh nghĩa; USD là tiền định giá (EURUSD) thì đơn vị bằng giá trị danh nghĩa chia giá vào; cặp chéo cần thêm tỷ giá. Ví dụ và công thức tổng quát: `chart-playbook/references/fx-profile.md` mục 6.
- **Trượt giá, khe giá, swap và phí funding** không có trong công thức (spread và phí sàn thì có, mục trên): mức lỗ thực vẫn có thể lớn hơn mức đã định, nhất là quanh tin lớn và khi mở tuần.
- **Nhiều cặp cùng chiều USD (hoặc JPY)** là một vị thế gộp; mức lỗ mỗi lệnh không còn bảo vệ được tổng rủi ro.

**Vàng XAUUSD: tính lot và lot tối thiểu** [ADD]. 1 lot = 100 oz, tối thiểu và bước 0.01 lot = 1 oz (quy ước phổ biến; kiểm lại với sàn). `số lot = mức_lỗ / (|vào − dừng_lỗ| + phí) / 100`, làm tròn **xuống** 0.01. Ví dụ mức lỗ 50 USD, vào 3600, dừng lỗ 3565 (35 USD), phí 0.36: 50 / 35.36 / 100 = 0.014 → 0.01 lot, mất 35.36. Cùng mức lỗ đó mà dừng lỗ cách 126 USD thì ra 0.004 lot, dưới mức tối thiểu: **không vào được**, vì 0.01 lot mất khoảng 126 USD, gấp 2.5 lần mức đã định. Khi đó bỏ kèo hoặc chờ nhịp có dừng lỗ gần hơn một cách có lý do cấu trúc; **không** làm tròn lot lên, **không** kéo dừng lỗ lại gần cho vừa (dừng lỗ dưới 1 ATR khung chính dễ bị quét). `analyze` in số lot khi có `--risk` (và `--entry`, `--stop`); `analyze_gold.py` tính cho mọi dừng lỗ của kế hoạch.

- Ví dụ của tài liệu: vốn 10.000$, mỗi lệnh chuẩn 1.000$ (10% vốn), thắng +100$, thua −50$. Dừng lỗ cách điểm vào 10% thì vào 500$ thay vì 1.000$ để vẫn chỉ mất 50$ [DOC tr.57–59]. Mức lỗ 50$ trên 10.000$ là **0.5% vốn** (do người soạn quy đổi) [ADD].
- Nếu người dùng chưa cho mức lỗ, hỏi; chỉ khi bắt buộc mới dùng 0.5% làm ví dụ và nói rõ đó là ví dụ. Script từ chối mức lỗ không nhỏ hơn vốn (thường do nhập ngược hai số) và nhắc khi mức lỗ vượt 2% vốn [ADD]: nhắc lại điều đó cho người dùng, không tự hạ số của họ.
- **Đo lỗ theo đồng tiền dùng để tính vốn.** Ví dụ tr.35: tính vốn bằng USD thì cắt khi USD hụt 3%, dù cặp ALT/BTC mới lỗ 1% [DOC tr.35].
- Tài khoản càng lớn thì % mỗi lệnh càng nhỏ: 25% của 1k khác 25% của 10k [DOC tr.39].
- **Không all-in.** Tài liệu có một câu khuyên all-in khi "thấy kèo sáng" (tr.39), mâu thuẫn với kế hoạch vốn ở tr.57–59; bộ skill theo kế hoạch vốn. Phép thử nhanh: lệnh dùng X% vốn với dừng lỗ cách s% làm mất X × s% vốn khi dính dừng lỗ. All-in (100% vốn) với dừng lỗ 8% là mất 8% vốn trong một lệnh, gấp 16 lần mức 0.5% của ví dụ [ADD]. Vốn 2.000$ và mức lỗ 0.5% (10$) với dừng lỗ 8% và phí 0.2% khứ hồi cho khối lượng ≈122$, nằm dưới trần 10% vốn (200$).

## 3. Bảng 10 lệnh, kỳ vọng và hòa vốn

Ví dụ tr.58 (10 lệnh/tháng, thắng +100$, thua −50$, RR 1:2): thắng 9/10 → +850$ (8.5%) · 8/10 → +700$ · 7/10 → +550$ · 6/10 → +400$ (4%) · 5/10 → +250$ · 4/10 → +100$ · 3/10 → −50$ · 2/10 → −200$ · 1/10 → −350$ · 0/10 → −500$ (−5%).

- Tài liệu: từ 6/10 trở lên là hệ thống đạt chuẩn ("xác suất chiến thắng > 1" = số lệnh thắng/thua > 1); thực tế kỳ vọng rơi vào khoảng 3–4 trong bảng, tức 4–5.5%/tháng; các trường hợp thắng ≤ 5/10 thì bỏ [DOC tr.36, 58].
- Kỳ vọng mỗi lệnh (đơn vị R = mức lỗ một lệnh): `E = p × RR − (1 − p)`. Hòa vốn: `p* = 1 / (1 + RR)`. Với RR 1:2, hòa vốn ở khoảng 33% (3.3/10), nên 4/10 đã có lãi nhẹ. Ví dụ p = 60%: `E = 0.6×2 − 0.4 = +0.8R`, tức +40$ mỗi lệnh, +400$ cho 10 lệnh, khớp dòng 6/10 [ADD].
- Vì vậy khi đánh giá một hệ thống, ghi **cả tỷ lệ thắng, RR trung bình và kỳ vọng**, không chỉ một con số.

## 4. Quản lý lệnh đang chạy

- **Chốt 50% khi có lãi** (tại mục tiêu 1), rồi **dời dừng lỗ về điểm vào**: phần còn lại hết rủi ro, và không còn cảnh đang lãi thành cắt lỗ [DOC tr.62–63]. Nếu chạm mục tiêu 1 mà giá không đi tiếp thì phần còn lại về hòa vốn.
- **Cắt khi đường giá đi sai kế hoạch**, kể cả chưa chạm dừng lỗ [DOC tr.61]. Dừng lỗ vẫn phải đặt sẵn.
- Đặt cảnh báo giá thay vì nhìn chart liên tục [DOC tr.63]. Chốt lời rất khó; chấp nhận không chốt được đỉnh [DOC tr.63–64].
- Điểm cắt lỗ của lệnh đang giữ dài hạn là dưới hỗ trợ, tức Dow đã chuyển giảm; sau đó chờ dấu hiệu gom mới vào lại [DOC tr.61].
- **Trả lời về lệnh đang giữ thì kèm hình ba khung của mã đó** (1.12.4; `chart-playbook/SKILL.md`, mục Hình minh họa) và nói giá vào, dừng lỗ của người dùng nằm ở đâu so với các mức trên hình. Chỉ tính khối lượng thì không cần hình [ADD].

## 5. Hạn mức và lúc phải nghỉ

- **Dính dừng lỗ 3 lần liên tiếp trên một mã** (hoặc thua 2–3 lệnh liên tiếp trên một altcoin) → coi là sideway, nghỉ, quan sát [DOC tr.25, 42, 57].
- **Hạn mức ngày:** đặt trước một mức thua và một mức thắng; chạm là nghỉ, "ăn bao nhiêu là đủ rồi đóng máy" [DOC tr.60]. Tài liệu minh họa bằng 200$ cho tài khoản nhỏ; người dùng tự chọn mức của mình.
- **Hạn mức tháng:** vốn lớn đặt hạn mức % theo tháng, thực hiện % theo ngày; cuối tháng đánh giá, âm thì xem lại quy trình và hệ thống, dương thì rút lãi, để lại gốc [DOC tr.57]. Ví dụ tài liệu: kỳ vọng 10%/tháng, lỗ tối đa 5%/tháng [DOC tr.57].
- Vốn nhỏ: mục tiêu lớn → chia nhỏ → đặt thời gian → % hoàn thành mỗi ngày; tăng dần quy mô rồi giảm dần % mục tiêu khi vốn lớn lên [DOC tr.57, 62].

## 6. Không làm

- **Không bình quân giá xuống.** "Bình quân bao nhiêu cho đủ?" [DOC tr.51–54].
- Không đánh ngược xu thế để "gỡ"; không bắt đỉnh bắt đáy; không tăng đòn bẩy; không đổi hệ thống liên tục vì một lần thua [DOC tr.72–73, 76].
- Chưa vững crypto thì đừng sang forex (ký quỹ, cháy tài khoản là bốc hơi) [DOC tr.54, 68]. Bộ skill vẫn có hồ sơ FX theo yêu cầu của người dùng, nhưng đó là phần mở rộng [ADD] chưa kiểm chứng, và lời cảnh báo này của tài liệu gốc vẫn đứng: với FX, mức lỗ cố định, dừng lỗ đặt sẵn và hạn mức ngày càng không được bỏ.
- Không tin lời hứa "ngày 100–200$ dễ thôi", "x2 x5 x10": đó là lời chat, không phải kết quả kiểm chứng; chỉ tính đường ăn mà không tính đường thua là lý do nhiều người cháy tài khoản [DOC tr.38–39, 62–63].

## 7. Nhật ký và kiểm chứng

- Ghi nhật ký sau **mỗi lần phá kỷ luật** và cả các lệnh thắng, vì thói quen thua lỗ không được đánh giá nghiêm túc thì không thành phản xạ [DOC tr.57]. Hành vi nào lặp lại dẫn đến thua thì bỏ ngay [DOC tr.57].
- Hệ thống phải được kiểm nghiệm ít nhất **6 tháng**, tuân thủ tuyệt đối, mang lại lợi nhuận ròng ổn định [DOC tr.36–37]. Mẫu nhật ký và cách kiểm chứng: `chart-playbook/references/validation-protocol.md`.
- Mất khoảng 3 năm luyện đến mức thành phản xạ mới có thể rời bỏ quy tắc [DOC tr.59].

## Đầu ra (bảng kế hoạch một lệnh)

```
RISK PLAN: vốn 10000 · mức lỗ 50 (0.5%)
vào 100 · dừng lỗ 90 (10.0%) · phí 0.1%/chiều (0.2% khứ hồi, giả định) → khối lượng 50 / 10.2% = 490 (trần 10% không vướng)
TP1 120 (RR 1.94 sau phí) chốt 50% rồi dời dừng lỗ về 100 · TP2 140 (RR 3.90)
kỳ vọng nếu p = 45%: E = 0.45×1.94 − 0.55 = +0.32R
hạn mức: đã dính 1/3 lần dừng lỗ liên tiếp trên mã này; ngày chưa chạm hạn mức
lưu ý: kế hoạch minh họa, không phải lời khuyên đầu tư
```

## Liên quan

Mọi setup (`chart-setup-ema-value-zone`, `chart-setup-breakout-retest`, `chart-divergence-accumulation`) kết thúc bằng bước dùng skill này; `chart-fib-extension` cung cấp mục tiêu.
