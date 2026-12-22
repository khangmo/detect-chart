# AGENTS.md: bộ skill đọc biểu đồ

Thư mục này chứa bộ skill đọc biểu đồ giá crypto và ngoại hối FX (cấu trúc Dow, EMA 34/89, Fibonacci, phân kỳ MACD, kế hoạch vốn). Bản đầy đủ cho người đọc ở `README.md`.

## Khi nào dùng

Người dùng nhờ đọc hoặc phân tích biểu đồ hay dữ liệu nến, xác định xu hướng, tìm điểm vào, dừng lỗ, chốt lời, lập kế hoạch giao dịch, hay hỏi "nên mua hay bán chưa".

## Làm thế nào

1. Đọc `chart-playbook/SKILL.md` và làm theo quy trình 6 bước. Tệp đó đủ để làm việc một mình (có công thức cốt lõi và bảng tình huống).
2. Cần chi tiết cho một bước thì đọc skill con tương ứng: cấu trúc → `chart-dow-structure`; lọc xu hướng → `chart-trend-filter`; độ hồi → `chart-fib-retracement`; mục tiêu → `chart-fib-extension`; vào lệnh → `chart-setup-ema-value-zone`, `chart-setup-breakout-retest`, `chart-divergence-accumulation`; vốn → `chart-risk-plan`; thời điểm vào lệnh kèm ví dụ có hình → `chart-playbook/references/entry-timing.md`; **rà soát cả danh sách forex của người dùng (24 cặp) để tìm cơ hội vào lệnh → `chart-fx-scan`**.
3. Chạy được Python thì dùng `chart-playbook/scripts/chart_calc.py`: lệnh `analyze` chạy trọn quy trình trên các CSV nến theo bộ khung của loại tài sản và in dữ kiện; thiếu dữ liệu thì tải nến công khai (chỉ đọc): crypto bằng `chart-playbook/scripts/fetch_klines.py` (Binance), cặp tiền FX bằng `chart-playbook/scripts/fetch_fx.py` (Yahoo Finance). Không chạy được thì tính tay theo công thức trong playbook.
   - **Bộ khung nến khác nhau theo loại tài sản.** Crypto: xu hướng chính đọc từ **1d + 4h**, vào lệnh ở **1h** (hoặc ngay trên 4h). FX: xu hướng chính đọc từ **4h + 1h**, vào lệnh ở **15m** (hoặc ngay trên 1h). Khung bối cảnh ngược hướng khung chính thì đứng ngoài. Dùng `analyze --dir THU_MUC --symbol X --market margin` (thư mục có `h4.csv`, `h1.csv`, `d1.csv` cho crypto hoặc `h1.csv`, `m15.csv`, `h4.csv` cho FX; `fetch_klines.py` và `fetch_fx.py` ghi đúng tên đó) để tự chọn đúng khung; đừng dùng bộ khung crypto cho cặp tiền.
   - **Cặp tiền FX** (USDJPY, EUR/USD...): `analyze` tự dùng hồ sơ `fx` theo tên mã (EMA 89 "phẳng" đo theo ATR thay vì 1% giá; không đặt trần 10% vốn/lệnh; trừ spread 2 pip giả định). Với tham số crypto, bộ lọc gần như luôn bảo đứng ngoài trên FX. **Đọc `chart-playbook/references/fx-profile.md` trước khi viết nhận định FX** (dữ liệu, cách đổi ra lot, kiểm ký quỹ, giới hạn). FX bán khống được như mua: dùng `--market margin`.
4. Trả lời theo mẫu ở `chart-playbook/references/report-template.md`.
5. Có dữ liệu nến và chạy được Python: vẽ hình minh họa bằng `chart-playbook/scripts/render_chart.py auto --analysis a.json --dir THU_MUC_CSV --headline "dòng KẾT LUẬN"` (`a.json` là kết quả `analyze --json`; `--dir` là thư mục CSV đã đưa vào `analyze --dir`, hoặc truyền từng tệp bằng `--primary`, `--entry-frame`, `--context`; cần matplotlib), xem lại hình rồi gửi hoặc hiển thị cho người dùng. Hình vào một thư mục chung `nhận định/<MÃ>/` (mặc định khi không truyền `--out`); đừng tạo thư mục riêng cho từng cặp ở gốc, chỉ lưu nơi khác khi người dùng yêu cầu. Không vẽ được thì nói rõ và mô tả mũi tên bằng chữ.

## Nguyên tắc cần giữ (và lý do)

- **Chỉ lập kế hoạch, không đặt lệnh, không hứa lợi nhuận.** Tài liệu gốc không có thống kê; nói chắc là nói quá.
- **Viết kịch bản có điều kiện kèm điều kiện vô hiệu.** Kế hoạch không có điểm sai thì chưa hoàn chỉnh.
- **RR và khối lượng tính sau phí.** `analyze` dùng giả định (crypto 0.1% mỗi chiều, cặp tiền 2 pip); hỏi phí thật của người dùng rồi truyền `--fee`, `--spread-pips`, và nói đã trừ gì.
- **Người dùng nhờ rà soát các cặp forex ("rà soát forex", "quét forex", "cặp nào vào lệnh được") thì quét đủ 24 cặp của họ rồi áp dụng bộ skill**, đừng tự chọn vài cặp: đọc `chart-fx-scan/SKILL.md` và chạy `chart-playbook/scripts/scan_fx.py --out-dir THU_MUC_MOI` (từ thư mục làm việc của người dùng, không phải thư mục skills). Danh sách: EUR/USD, GBP/USD, USD/JPY, AUD/USD, USD/CAD, USD/CHF, NZD/USD, EUR/GBP, EUR/JPY, EUR/AUD, EUR/CAD, EUR/CHF, EUR/NZD, GBP/JPY, GBP/AUD, GBP/CAD, GBP/CHF, GBP/NZD, AUD/JPY, AUD/CAD, AUD/CHF, AUD/NZD, NZD/JPY, NZD/CAD. Bảng quét là đầu ra của đúng bộ quy tắc, không thêm quy tắc; SẮP KÍCH HOẠT chưa phải điểm vào; dữ liệu cuối tuần là dữ liệu cũ. Cặp CÓ KẾ HOẠCH, SẮP KÍCH HOẠT và THEO DÕI không bị chặn có **hình kế hoạch** (`--render` hoặc `--plan-only`; `render_chart.py plan`): điểm vào (hoặc mốc kích hoạt tham khảo), dừng lỗ, mục tiêu và đường đi bằng đường thẳng có mũi tên; cặp bị chặn hoặc không có phương án đạt chuẩn thì không vẽ và không tự đặt số. Cặp THEO DÕI chưa phá P1 không có mục tiêu hay RR (extension chỉ sau khi phá): hình chỉ có dừng lỗ và mũi tên chỉ hướng.
- **Thời điểm vào lệnh là một nến đã đóng cửa.** Trước khi nói "vào" trả lời bốn câu của playbook: được phép theo hướng nào, đang chờ gì, nến nào kích hoạt (`TRIGGER`), còn chỗ để vào không (RR sau phí ≥ 1, dừng lỗ từ 1 ATR khung chính, không quá xa EMA, chưa phá hụt). Râu nến và nến đang chạy không phải tín hiệu; giá chạy luôn không quay lại test thì không đuổi. Chi tiết và 12 ví dụ có hình: `chart-playbook/references/entry-timing.md`.
- **Không nói bộ skill, một setup hay một mức Fibo có lợi thế.** Đã có backtest cơ học (`chart-playbook/references/backtest-summary.md`): chưa thấy lợi thế. Nói đúng mức bằng chứng.
- **Cờ "giá đổi phía so với hai EMA"** (`side_flips`, từ 3 lần trong 13 nến) là cảnh báo đi ngang quanh EMA, chỉ là thông tin, không đổi `BIAS`.
- **Phá hụt thì bỏ kèo:** đã phá mà nến đóng cửa lùi quá vùng test lại thì setup B vô hiệu. **Setup A hủy** khi nhịp hồi đóng cửa qua đáy (đỉnh) swing gần nhất trước nó.
- **"Đứng ngoài" là kết quả hợp lệ.** Hệ thống cố ý bỏ qua sideway, giá giữa hai EMA và khung ngược nhau.
- **Phân biệt [DOC] (tài liệu) và [ADD] (bổ sung của người soạn)** và nói rõ tham số nào bạn đã dùng.
- **Không dùng thông tin sau thời điểm đọc**; các ví dụ gốc đều là nhìn lại.
- **Chỉ dùng nến đã đóng.** Nến đang chạy có thể đổi chiều, mọi quy tắc "đóng cửa vượt" chỉ đúng với nến đã đóng.
- **Xu hướng chính đọc từ hai khung** (crypto 1d + 4h, FX 4h + 1h): cùng hướng thì rõ, ngược hướng thì `STAND_ASIDE`, khung bối cảnh chưa rõ thì ghi "mới một khung xác nhận". Đây là bổ sung [ADD]; tài liệu gốc chỉ có H4 làm khung lọc.
- **Đọc cấu trúc ở hai thang và cho C1 cùng hướng xu thế EMA.** Nhịp gần nhất ngược xu thế là C2, không phải C1.
- **Fibo extension chỉ sau khi giá phá đỉnh/đáy C1** (nến đóng cửa vượt P1, C1 tái diễn). Chưa phá thì không có mức, RR hay đường extension nào; mục tiêu tạm là cản hoặc điểm cuối C1.
- **Fibo extension neo một lần từ đầu chu kỳ** trên khung lớn (crypto 1d, FX 4h): đỉnh cao nhất của xu thế giảm hoặc đáy thấp nhất của xu thế tăng, rồi C1, C2 đầu tiên. Nhịp gần trên khung chính chỉ cho điểm vào và dừng lỗ; kế hoạch chỉ lấy mức của chu kỳ khi nhịp gần cũng đã phá. Dùng mục "Chu kỳ" trong báo cáo của `analyze`, đừng tự kéo lại cho từng nhịp. Quy tắc giống nhau cho crypto và FX; FX cần toàn bộ nến 4h (`fetch_fx.py` làm sẵn). Giá đã qua hết 100/161.8/261.8 thì chốt theo cản.
- **Giá quá xa EMA (6 ATR với EMA 89, 4 ATR với EMA 34) thì không đuổi**; mục tiêu có RR dưới 1 thì bỏ. Hai ngưỡng là [ADD], hiệu chỉnh từ một mẫu hẹp.
- **Không tự đổi biểu đồ, chỉ báo hay layout đang mở của người dùng**; lấy dữ liệu từ CSV hoặc nguồn công khai và nói rõ nguồn.
- **Không bao phủ mẫu nến, khối lượng giao dịch, đòn bẩy và ký quỹ, swap, phí funding, trượt giá** (FX còn có chính sách ngân hàng trung ương, can thiệp tỷ giá). Gặp yêu cầu đó thì nói rõ nằm ngoài bộ skill.
- **FX là phần mở rộng [ADD], không phải của tài liệu gốc**, và tài liệu còn khuyên chưa vững thì đừng sang forex [DOC tr.54, 68]. Nói rõ hồ sơ đã dùng, dữ liệu Yahoo dựng lại (không khối lượng, lệch vài pip giữa các nguồn) và hiệu chỉnh chưa kiểm ngoài mẫu; nhắc mức lỗ cố định và không tăng đòn bẩy. Vàng, bạc, chỉ số, cổ phiếu chưa được hiệu chỉnh (`analyze` gắn cờ ở đầu; nói lại cho người dùng).
- Thiếu dữ liệu thì hỏi hoặc nêu giới hạn, đừng bịa số.
- **Mỗi nhận định đầy đủ trên dữ liệu nến kèm hình minh họa** (khung chính, khung vào lệnh, khung bối cảnh; FX: 1h, 15m, 4h). Mọi số trên hình lấy từ `analyze`, hình không thay phần chữ, và không vẽ gì lên biểu đồ người dùng đang mở.
- **Setup A kích hoạt chưa chắc là kèo đạt chuẩn:** kiểm tra RR (dừng lỗ sát và rộng, tới các cản gần và điểm cuối C1); không phương án nào đạt thì bỏ qua và chờ nhịp hồi kế tiếp.
