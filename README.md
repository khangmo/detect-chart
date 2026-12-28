# Build Skill Detect Chart — Bộ skill đọc biểu đồ (`chart-*`)

> **Phiên bản bộ skill:** `v1.16.0` (cập nhật 28/12/2026)  
> Bộ **14 skill Markdown** theo định dạng mở `SKILL.md` hướng dẫn AI agent đọc biểu đồ giá **crypto**, **ngoại hối (FX)** và (từ v1.11) **vàng XAUUSD** theo hướng top-down: cấu trúc Dow, bộ lọc xu hướng EMA 34/89, Fibonacci thoái lui & mở rộng, phân kỳ MACD, vùng gom/xả, kế hoạch quản lý vốn cố định, và (từ v1.10) mẫu **TPS (Thùng Phá Sảnh)** do người dùng đặt tên.

Nội dung được tóm lược bằng lời riêng từ tài liệu *Jesse Livermore Fibo* (76 trang, khóa học Telegram tháng 5–6/2018), có gắn nhãn nguồn rõ ràng để phân biệt quy tắc gốc và phần bổ sung.

> **Lưu ý:** Bộ skill chỉ hỗ trợ **phân tích và lập kế hoạch giao dịch có điều kiện**, không đặt lệnh, không hứa hẹn lợi nhuận và **không phải lời khuyên đầu tư**.

---

## Bộ skill làm được gì

| Việc | Skill | Script |
|---|---|---|
| Nhận định một mã: xu hướng, Down, Fibo, điểm vào, dừng lỗ, mục tiêu, khối lượng, kèm hình | `chart-playbook` và các skill nhỏ | `chart_calc.py`, `render_chart.py`, `analyze_gold.py` (vàng) |
| Quét 24 cặp FX và vàng tìm điểm vào | `chart-fx-scan` | `scan_fx.py` |
| Tìm mẫu TPS (một cặp hoặc 24 cặp) | `chart-setup-tps`, `chart-tps-scan` | `tps.py`, `scan_tps.py` |
| Khảo sát riêng từng kỹ thuật: trendline, phá trendline, phá Down, Fibo hồi, Fibo mở rộng | `chart-trendline`, `chart-dow-structure`, `chart-fib-*` | `quet_ky_thuat.py`, `trendline.py` |
| Bảng biểu đồ HTML của tất cả các cặp | `chart-fx-grid` | `grid_fx.py` |
| Vốn, khối lượng, kỷ luật, nhật ký | `chart-risk-plan` | (không cần) |

## Quy ước chính

- **Chỉ dùng nến đã đóng.** Râu nến và nến đang chạy chưa phải tín hiệu.
- **Hai khung đồng thuận mới có hướng:** ngược hướng, hoặc khung bối cảnh chưa rõ, thì đứng ngoài.
- **Down hỏng khi C2 hồi từ 80% quãng C1 trở lên**, ở mọi cỡ sóng (người dùng chốt 28/12/2026): không lấy điểm vào, dừng lỗ hay mục tiêu từ Down đó, kể cả Fibo mở rộng. Mốc 76.4% của tài liệu (chưa quyết định) giữ nguyên; TPS chặt hơn (61.8%).
- **Down đọc được ở sóng nhỏ:** thang chi tiết, khung vào lệnh, mẫu 1-2-3 của nhịp hồi, "hình thành Dow" của TPS.
- **Fibo mở rộng** chỉ kéo sau khi giá phá điểm cuối C1, neo một lần từ đầu chu kỳ.
- **Vào lệnh:** dừng lỗ đặt trước, từ 1 ATR khung chính; RR sau phí từ 1:1; mức lỗ cố định mỗi lệnh; không đuổi giá quá xa EMA.
- **TPS đòi đủ mọi yếu tố;** khảo sát từng kỹ thuật (`quet_ky_thuat.py`) thì dễ tính hơn và để người dùng tự quyết.

---

## Cấu trúc kho lưu trữ

```text
detect-chart/
├── bo-skill-doc-bieu-do/          # Gói 14 skill tự chứa (chép thư mục này để cài cho agent)
│   ├── README.md                  # Tài liệu chi tiết đầy đủ & lịch sử phiên bản
│   ├── AGENTS.md                  # Hướng dẫn nhanh một trang cho AI agent
│   ├── check_bundle.py            # Kiểm tra cấu trúc, liên kết, YAML và cú pháp script
│   ├── Prompt for User.txt        # Prompt mẫu cho từng skill và prompt tổng hợp
│   ├── vi-du-hinh/                # Ảnh PNG minh họa mẫu (LINKUSDT, USDJPY)
│   ├── chart-playbook/            # Skill điều phối trung tâm, references/, scripts/, evals/
│   ├── chart-fx-scan/             # Quét 24 cặp tiền FX và vàng XAUUSD
│   ├── chart-fx-grid/             # Trang HTML biểu đồ 1d, 4h, 1h, 15m của mọi cặp (grid_fx.py)
│   ├── chart-setup-tps/           # Mẫu TPS (Thùng Phá Sảnh): định nghĩa, trạng thái, bộ dò tps.py
│   ├── chart-tps-scan/            # Quét 24 cặp FX tìm mẫu TPS (scan_tps.py)
│   ├── chart-trendline/           # Cách vẽ và kiểm đường xu hướng, khi nào coi là bị phá
│   ├── chart-dow-structure/       # Điểm xoay, C1/C2, trạng thái cấu trúc
│   ├── chart-trend-filter/        # Bộ lọc EMA 34/89 trên hai khung xu hướng chính
│   ├── chart-fib-retracement/     # Đo độ hồi C2 so với C1
│   ├── chart-fib-extension/       # Mục tiêu chốt lời 100 / 161.8 / 261.8 neo từ đầu chu kỳ
│   ├── chart-setup-ema-value-zone/# Setup A: hồi về vùng giá trị EMA
│   ├── chart-setup-breakout-retest/# Setup B: phá cản rồi test lại
│   ├── chart-divergence-accumulation/ # Phân kỳ/hội tụ MACD, gom/xả (Setup C)
│   └── chart-risk-plan/           # Rủi ro cố định, khối lượng, RR, nhật ký giao dịch
├── backtest/                      # Mã nguồn, dữ liệu và báo cáo backtest cơ học (BAO-CAO.md)
├── TPS/                           # Ảnh ví dụ mẫu TPS của người dùng
├── hinh/                          # Hình trích xuất tham khảo từ tài liệu gốc
├── Jesse Livermore Fibo.pdf       # Tài liệu gốc (76 trang)
└── Jesse-Livermore-Fibo-review.html # Bản review có hình minh họa
```

---

## Danh sách 14 skill

| Skill | Chức năng chính | Khi nào dùng |
|---|---|---|
| `chart-playbook` | Quy trình 6 bước, thời điểm vào lệnh (kèm 12 ví dụ ảnh), bảng tình huống, script & evals | Điểm vào chung cho mọi yêu cầu đọc biểu đồ / lập kế hoạch |
| `chart-fx-scan` | Quét 24 cặp FX và vàng XAUUSD, xếp nhóm (Có kế hoạch / Sắp kích hoạt / Theo dõi / Không vào được / Đứng ngoài) và vẽ hình kế hoạch | "Rà soát forex", "quét các cặp", "cặp nào vào lệnh được" |
| `chart-fx-grid` | Một trang HTML: mỗi cặp FX và vàng một dòng, bốn hình 1d, 4h, 1h, 15m | "Vẽ chart tất cả các cặp forex" |
| `chart-setup-tps` | **Mẫu TPS (Thùng Phá Sảnh)** của người dùng: 4h giá trên (dưới) cả EMA34 và EMA89, 15m có đường xu hướng của nhịp hồi, nến phá đường và vượt EMA34, test lại hộp, hình thành Dow; bộ dò `tps.py` (mọi ngưỡng là `[ADD]`, chưa có thống kê) | "TPS", "Thùng Phá Sảnh", "có TPS không" |
| `chart-tps-scan` | Quét 24 cặp FX tìm TPS và xếp nhóm (Có TPS / Sắp kích hoạt / Theo dõi / Không vào được / Đã qua / Không có), vẽ hình có đường xu hướng, hộp và mức Dow, báo mức hiếm | "Rà soát các cặp FOREX xem có cặp nào theo mô hình TPS không" |
| `chart-trendline` | Cách vẽ và kiểm đường xu hướng của nhịp hồi (từ 2 điểm chạm, cắt râu bất thường) và khi nào coi là bị phá; khảo sát các cặp và tìm điểm vào theo phá trendline | "Vẽ trendline thế nào", "phá trendline chưa" |
| `chart-dow-structure` | Điểm xoay, sóng C1/C2, trạng thái cấu trúc; Down hỏng khi C2 hồi từ 80%; đọc Down ở sóng nhỏ | Xác định xu hướng, "phá Down chưa", "cặp nào vừa phá Down" |
| `chart-trend-filter` | Lọc xu hướng chính bằng EMA 34/89 trên hai khung (chỉ mua / chỉ bán / đứng ngoài) | Hỏi xu hướng chính, trước mọi setup |
| `chart-fib-retracement` | Đo độ hồi C2 so với C1 (nông / sâu / rủi ro đảo chiều / từ 80% là Down hỏng) | Đánh giá sức mạnh nhịp hồi |
| `chart-fib-extension` | Mục tiêu chốt lời 100 / 161.8 / 261.8 neo từ đầu chu kỳ (chỉ sau khi phá đỉnh/đáy C1, và Down đầu chu kỳ không hồi từ 80%) | Xác định điểm chốt lời (TP) |
| `chart-setup-ema-value-zone` | **Setup A:** vào lệnh tại vùng giá trị EMA | Xu hướng rõ, chờ giá hồi về EMA |
| `chart-setup-breakout-retest` | **Setup B:** phá cản rồi test lại (hủy nếu C2 đã hồi từ 80%) | Breakout, retest, phá trendline |
| `chart-divergence-accumulation` | Phân kỳ/hội tụ MACD, cấu trúc gom/xả (**Setup C**) | Kiểm tra phân kỳ, khả năng đảo chiều |
| `chart-risk-plan` | Quản lý mức lỗ cố định, tính khối lượng, RR sau phí, nhật ký | Hỏi "vào bao nhiêu", cắt lỗ, tránh all-in / DCA |

---

## Bộ khung nến mặc định

Xu hướng chính được đọc từ **hai khung** (bối cảnh + chính); ngược hướng nhau, hoặc khung bối cảnh chưa rõ, thì kết luận là **đứng ngoài**. Mọi quyết định chỉ dùng **nến đã đóng cửa**.

| Loại tài sản | Xu hướng chính | Khung vào lệnh | Hồ sơ tham số |
|---|---|---|---|
| **Crypto** | `1d` (bối cảnh) + `4h` (chính) | `1h` (hoặc ngay trên `4h`) | `crypto` (mặc định) |
| **Ngoại hối (FX)** | `4h` (bối cảnh) + `1h` (chính) | `15m` (hoặc ngay trên `1h`) | `fx` (`[ADD]`, tự nhận theo tên mã) |
| **Vàng XAUUSD** | `1d` (bối cảnh) + `4h` (chính) | `1h` (hoặc ngay trên `4h`) | `gold` (`[ADD]`, giá chỉ số Binance, có lot) |

### Nhãn nguồn quy tắc
- **`[DOC tr.N]`**: Có trong tài liệu gốc, trang N.
- **`[BASE]`**: Kiến thức nền tảng chuẩn (Dow, MACD 12/26/9…).
- **`[ADD]`**: Bổ sung của người soạn (tham số ATR, hồ sơ FX và vàng, bộ khung hai tầng, lọc phí…).
- **`[VÍ DỤ]`**: Ảnh chụp biểu đồ do người dùng cung cấp để minh họa thời điểm vào lệnh (không phải bằng chứng thống kê).

---

## Cách cài đặt & sử dụng

### 1. Nạp cho AI agent
- **Agent hỗ trợ `SKILL.md`** (như Claude Code): chép **đủ cả 14 thư mục `chart-*`** trong `bo-skill-doc-bieu-do/` vào thư mục skills của agent (ví dụ `~/.claude/skills/` hoặc `.claude/skills/`), rồi chạy `python -B chart-playbook/scripts/kiem_tra_may.py` từ thư mục đó. Cách đóng gói và mang sang máy khác: [README của gói](bo-skill-doc-bieu-do/README.md).
- **Agent không hỗ trợ skills**: cho agent đọc [AGENTS.md](bo-skill-doc-bieu-do/AGENTS.md) hoặc dán nội dung `bo-skill-doc-bieu-do/chart-playbook/SKILL.md` vào system prompt.

### 2. Ví dụ câu lệnh
Bộ đầy đủ (mỗi skill một nhóm prompt và 9 prompt tổng hợp nhiều skill): [Prompt for User.txt](bo-skill-doc-bieu-do/Prompt%20for%20User.txt).

- **Phân tích crypto:**
  > Dùng skill `chart-playbook` nhận định BTC/USDT trên Binance (1d, 4h, 1h), thị trường có bán khống, vốn 10.000$, lỗ tối đa 0,5%/lệnh, chỉ dùng nến đã đóng, kèm 3 hình minh họa.
- **Phân tích ngoại hối (FX):**
  > Dùng skill `chart-playbook` nhận định USD/JPY (4h, 1h, 15m) kèm hình minh họa.
- **Phân tích vàng:**
  > Dùng skill `chart-playbook` nhận định XAUUSD, vốn 10.000$, lỗ tối đa 50$ mỗi lệnh, có bán khống, kèm hình minh họa.

  Một lệnh chạy tay: `python bo-skill-doc-bieu-do/chart-playbook/scripts/analyze_gold.py --out-dir du_lieu_xau --equity 10000 --risk 50 --render`. Giá là **chỉ số XAUUSDT của Binance**, không phải giá sàn; lot = 100 oz, tối thiểu 0.01.
- **Quét 24 cặp FX và vàng XAUUSD:**
  > Dùng skill `chart-fx-scan` rà soát các cặp forex để tìm cơ hội vào lệnh. Vốn 10.000 USD, lỗ tối đa 0,5% mỗi lệnh, spread mặc định 1,5 pip.
- **Khảo sát từng kỹ thuật, không đòi đủ mọi yếu tố** (kẻ trendline, phá trendline, phá Down, Fibo hồi, Fibo mở rộng):
  > Cặp nào vừa phá trendline hoặc phá Down? Cho điểm vào, dừng lỗ và vẽ hình.

- **Quét mẫu TPS (Thùng Phá Sảnh) trên 24 cặp FX:**
  > Hãy rà soát tất cả các cặp FOREX xem có cặp nào theo mô hình TPS không?
- **Bảng biểu đồ tất cả các cặp:**
  > Vẽ biểu đồ tất cả các cặp forex và vàng XAUUSD (1d, 4h, 1h, 15m), gói vào một file HTML rồi gửi cho mình.
- **Kiểm kỹ một cặp trước khi vào lệnh (nhiều skill):**
  > Mình đang tính mua EUR/USD. Kiểm xu hướng hai khung và khung vào; Down (C2 hồi bao nhiêu %, còn giá trị không); phân kỳ; setup nào đang có; dừng lỗ, mục tiêu, RR sau phí, số lot với vốn 10.000$ và lỗ tối đa 50$. Kết luận VÀO, CHỜ hay BỎ, kèm hình.

### 3. Script Python tùy chọn & kiểm tra
Python 3.10 trở lên; thư viện chuẩn là đủ cho phân tích và tải dữ liệu, chỉ phần vẽ hình cần thêm `matplotlib`.

Các lệnh chạy cả danh sách (chạy từ thư mục làm việc của bạn; `SCRIPTS` = `bo-skill-doc-bieu-do/chart-playbook/scripts`):

| Lệnh | Ra gì |
|---|---|
| `python -B -I SCRIPTS/scan_fx.py --out-dir quet-forex/<ngày-giờ> --render` | bảng xếp nhóm 24 cặp và vàng, hình kế hoạch |
| `python -B -I SCRIPTS/scan_tps.py --out-dir quet-tps/<ngày-giờ> --render` | bảng TPS 24 cặp và hình |
| `python -B -I SCRIPTS/quet_ky_thuat.py [--loai pha-down,pha-trendline]` | trang `ky-thuat/<ngày-giờ>/index.html` |
| `python -B -I SCRIPTS/grid_fx.py [--pairs EUR/USD,XAUUSD]` | trang `bieu-do-fx/<ngày-giờ>/bieu-do.html` |

Cài và kiểm tra:

```bash
# Cài matplotlib (nếu muốn vẽ hình minh họa)
python -m pip install matplotlib

# Kiểm tra cấu trúc gói skill
python bo-skill-doc-bieu-do/check_bundle.py

# Chạy selftest công thức & dữ liệu mẫu
python bo-skill-doc-bieu-do/chart-playbook/scripts/chart_calc.py selftest
python bo-skill-doc-bieu-do/chart-playbook/scripts/fetch_klines.py selftest
python bo-skill-doc-bieu-do/chart-playbook/scripts/fetch_fx.py selftest
python bo-skill-doc-bieu-do/chart-playbook/scripts/fetch_gold.py selftest
python bo-skill-doc-bieu-do/chart-playbook/scripts/analyze_gold.py selftest
python bo-skill-doc-bieu-do/chart-playbook/scripts/scan_fx.py selftest
python bo-skill-doc-bieu-do/chart-playbook/scripts/tps.py selftest
python bo-skill-doc-bieu-do/chart-playbook/scripts/scan_tps.py selftest
python bo-skill-doc-bieu-do/chart-playbook/scripts/trendline.py selftest
python bo-skill-doc-bieu-do/chart-playbook/scripts/quet_ky_thuat.py selftest
python bo-skill-doc-bieu-do/chart-playbook/scripts/render_chart.py selftest
python bo-skill-doc-bieu-do/chart-playbook/scripts/grid_fx.py selftest
python bo-skill-doc-bieu-do/chart-playbook/scripts/calibrate_flat.py selftest

# Hoặc chạy một lượt tất cả, kèm kiểm máy
python -B bo-skill-doc-bieu-do/chart-playbook/scripts/kiem_tra_may.py --day-du
```

---

## Kết quả backtest cơ học & giới hạn

Theo báo cáo [backtest/BAO-CAO.md](backtest/BAO-CAO.md) (chạy trên nến đã đóng đến 17/12/2026, đã trừ phí):

| Thị trường | Số lệnh | Tỷ lệ thắng | Trung bình/lệnh | Khoảng tin cậy 95% |
|---|---|---|---|---|
| **Crypto** (6 mã, 10/2025 – 12/2026) | 143 | 46% | `+0,52R` | `−0,01` đến `+1,11` |
| **Forex** (9 cặp, 04/2025 – 12/2026) | 452 | 30% | `−0,22R` | `−0,39` đến `−0,03` |

- **Chưa có bằng chứng bộ luật này có lợi thế thống kê:** FX lỗ ở mọi biến thể; crypto có lãi chủ yếu nhờ lệnh bán trong một đợt giảm mạnh (nếu chỉ spot thì lỗ `−19R`) và chưa vượt trội rõ rệt so với vào lệnh ngẫu nhiên.
- **Hai thử nghiệm thêm cũng không thấy lợi thế:** mô-típ [nén rồi phá](backtest/nen-roi-pha/BAO-CAO.md) (21/12/2026) và [theo xu hướng D1 với dừng lỗ kéo theo](backtest/xu-huong-d1/BAO-CAO.md) (25/12/2026, −0,125R mỗi lệnh).
- **Các luật thêm sau đợt backtest** (khung bối cảnh chưa rõ thì đứng ngoài, TPS, khảo sát, mốc 80%) **chưa được backtest.**
- **Phạm vi không bao gồm:** mẫu nến đảo chiều, phân tích khối lượng giao dịch, tin tức vĩ mô, chính sách ngân hàng trung ương, swap, funding fee và trượt giá.
- **FX là phần mở rộng `[ADD]`:** không nằm trong tài liệu gốc và 15 cặp chéo trong danh sách quét 24 cặp nằm ngoài mẫu hiệu chỉnh ban đầu.
- **Vàng XAUUSD là phần mở rộng `[ADD]`:** đo trên khoảng một năm giá chỉ số (không phải giá sàn), chưa backtest riêng.

---

## Tài liệu tham khảo thêm

- Tài liệu chi tiết & lịch sử phiên bản (`v1.0` → `v1.16.0`): [bo-skill-doc-bieu-do/README.md](bo-skill-doc-bieu-do/README.md)
- Chỉ dẫn gọn cho AI agent: [bo-skill-doc-bieu-do/AGENTS.md](bo-skill-doc-bieu-do/AGENTS.md)
- Báo cáo kiểm thử quá khứ: [backtest/BAO-CAO.md](backtest/BAO-CAO.md)
