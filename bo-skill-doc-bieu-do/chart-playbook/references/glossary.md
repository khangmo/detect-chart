# Thuật ngữ Việt - Anh

Tài liệu gốc viết bằng tiếng Việt chat, nhiều từ viết tắt. Bảng này giúp agent nối thuật ngữ với khái niệm chuẩn.

| Thuật ngữ trong tài liệu | Tiếng Anh / ý nghĩa |
|---|---|
| Xu thế cấp 1, C1 | Primary trend: nhịp chính (theo lý thuyết Dow) |
| Xu thế cấp 2, C2 | Secondary trend: nhịp điều chỉnh ngược chiều C1 |
| Điểm xoay | Swing high / swing low, pivot |
| Cản, kháng cự, hỗ trợ | Resistance, support |
| Cản động | Dynamic support/resistance (đường trung bình) |
| Cản tĩnh | Static support/resistance (ngang, trendline, Fibo) |
| Vùng giá trị (MA) | Value zone: vùng quanh EMA 34/89 nơi giá hay quay về rồi đi tiếp |
| Hành vi giá | Price action; trong tài liệu chủ yếu là "phá cản rồi quay lại thử lại ngưỡng vừa phá" |
| Phá cản, phá vỡ | Break (of structure, resistance or support) |
| Quy hồi, hồi, độ hồi | Retracement, pullback, retracement depth |
| Mở rộng | Extension (Fibonacci) |
| Điểm chốt lời, TP | Take profit |
| Điểm dừng lỗ, cắt lỗ, SL | Stop loss |
| Điểm vào, entry | Entry |
| Khối lượng, vol | Position size (khối lượng lệnh), không phải khối lượng giao dịch của thị trường |
| Tỷ lệ RR | Risk-to-reward, ví dụ 1:2 = lời gấp đôi lỗ |
| Xác suất chiến thắng > 1 | Trong tài liệu: số lệnh thắng / số lệnh thua > 1 (ví dụ 6 thắng 4 thua) |
| Phân kỳ | Bearish divergence: giá đỉnh mới, chỉ báo không đỉnh mới; tài liệu coi là cảnh báo đảo chiều (tr.33) |
| Hội tụ | Bullish convergence (sách tiếng Anh thường gọi là bullish divergence): giá đáy mới thấp hơn, chỉ báo đáy cao hơn; tài liệu coi là dấu hiệu đảo chiều tăng (tr.33) nhưng không chắc chắn (tr.36) |
| Gom hàng | Accumulation (diễn giải: lực mua âm thầm) |
| Xả hàng | Distribution (diễn giải: lực bán dần) |
| C1 tái diễn (phá Dow) | Sau C2, một nến đóng cửa vượt điểm cuối C1 (P1) theo hướng C1; chỉ từ lúc đó mới kéo Fibo extension (tr.10, 15, 21) |
| Đầu chu kỳ (v1.6) | Điểm bắt đầu của cả sóng lớn: đỉnh cao nhất của xu thế giảm, đáy thấp nhất của xu thế tăng; neo P0 của Fibo extension, vẽ một lần cho cả chu kỳ (tr.16, 21, 22). Cách tìm bằng máy là [ADD], xem `chart-fib-extension` |
| Neo gần | P0, P1, P2 của nhịp C1/C2 gần nhất ở thang chi tiết: dùng cho điểm vào, vùng test lại, dừng lỗ, không làm mục tiêu |
| Down hỏng | C2 hồi từ 80% quãng C1: Down đó không còn giá trị, chờ Down mới (quy ước của người dùng, 28/12/2026) |
| Cá, cá mập | "Whales", người chơi lớn; chỉ là cách diễn giải, không kiểm chứng được |
| Đu đỉnh | Mua ở đỉnh, kẹt hàng |
| Múc | Mua vào (tiếng lóng) |
| Bình quân giá, DCA | Averaging down (xuống) hoặc up (lên) |
| All-in | Dồn toàn bộ vốn vào một lệnh |
| Sideway, đi ngang | Range-bound market |
| Đứng ngoài | Stand aside, không giao dịch |
| Bán khống | Short selling |
| SML | Tiếng lóng: thua nặng, bị quét |
| Kèo | Ý tưởng giao dịch, setup |
| H4, H1, M15, D1 | Khung 4 giờ, 1 giờ, 15 phút, 1 ngày |
| Khung bối cảnh, khung chính, khung vào lệnh | Context frame, primary frame, entry frame. Crypto: 1d, 4h, 1h (hoặc ngay trên 4h). FX: 4h, 1h, 15m (hoặc ngay trên 1h). Xu hướng chính đọc từ khung bối cảnh + khung chính |
| Xu hướng chính (hai khung) | Main trend read from two frames: cùng hướng thì rõ, ngược hướng thì `STAND_ASIDE` (xung đột tầng 1), khung bối cảnh chưa rõ thì chưa đồng thuận, cũng đứng ngoài |
| Vào lệnh ngay trên khung chính | Entry on the primary frame (kiểu swing): truyền cùng tệp cho `--primary` và `--entry-frame`; dừng lỗ xa hơn, khối lượng nhỏ hơn |
| EMA 34, EMA 89 | Exponential moving average chu kỳ 34 và 89 (số Fibonacci) |
| Râu nến | Wick / shadow |
| Flash dump / pump | Cú giảm hoặc tăng đột ngột rồi hồi ngay, tạo râu nến rất dài |
| Nhật ký giao dịch | Trading journal |
| Lướt sóng | Scalping hoặc giao dịch ngắn hạn |
| Thang chi tiết / thang chính (v1.1) | Hai ngưỡng đảo chiều ZigZag: 3×ATR (lấy điểm neo) và 5×ATR (C1 lớn, bối cảnh) [ADD] |
| Điểm cuối tạm thời (v1.1) | Đáy/đỉnh còn đang chạy được dùng làm điểm cuối C1 khi giá đã bật ngược ≥ 2 ATR [ADD] |
| Quá xa EMA (v1.1) | Stretched: giá cách EMA89 quá 6 ATR hoặc EMA34 quá 4 ATR; không đuổi, chờ hồi hoặc test lại [ADD] |
| Nến đã đóng (v1.1) | Closed candle: chỉ dùng loại nến này để xét "đóng cửa vượt"; nến đang chạy chưa đáng tin |
| `STANDING` / `FAILED` (v1.1) | Phân kỳ/hội tụ còn hiệu lực / đã bị giá phủ nhận (giá lập đỉnh cao hơn hoặc đáy thấp hơn sau đó) |
| `KE_CHUA_DAT_CHUAN` (v1.1) | Không mục tiêu extension nào có RR ≥ 1 với điểm vào và dừng lỗ đã chọn |
| Hồ sơ tham số, `crypto` / `fx` (v1.3) | Asset-class profile: bộ tham số của `chart_calc.py analyze`; chỉ khác mốc "EMA 89 phẳng" và trần khối lượng, cộng với bộ khung nến riêng của FX (4h + 1h, vào lệnh 15m; crypto 1d + 4h, vào lệnh 1h) [ADD]; tự nhận theo tên mã hoặc `--asset-class` |
| FX, forex, ngoại hối (v1.3) | Foreign exchange: thị trường cặp tiền tệ, phi tập trung, bán khống được như mua, thường giao dịch ký quỹ |
| Cặp tiền, tiền cơ sở, tiền định giá (v1.3) | Currency pair, base currency, quote currency: EUR/USD có EUR là tiền cơ sở, USD là tiền định giá (giá 1.0680 là số USD cho 1 EUR) |
| Pip | Đơn vị nhỏ nhất theo quy ước: 0.0001 với đa số cặp, 0.01 với cặp có JPY (USDJPY 161.478 → 160.072 là 140.6 pip) |
| Lot | Đơn vị lệnh: 1 lot chuẩn = 100.000 đơn vị tiền cơ sở; 0.01 lot = 1.000 đơn vị |
| Giá trị danh nghĩa (v1.3) | Notional: giá trị của vị thế tính bằng tiền, bằng mức lỗ chia khoảng cách dừng lỗ (%); với FX ký quỹ có thể lớn hơn vốn nhiều lần |
| Ký quỹ, đòn bẩy | Margin, leverage: ký quỹ cần = giá trị danh nghĩa / đòn bẩy; ngoài phạm vi bộ skill, chỉ nhắc kiểm tra |
| Spread, swap | Chênh lệch giá mua-bán; phí hoặc lãi qua đêm. Spread (và phí sàn) được trừ trong RR và khối lượng từ v1.6.2 theo giả định hoặc số người dùng đưa; swap thì không |
| Phá hụt (v1.6.2) | Failed breakout: đã đóng cửa vượt mức nhưng sau đó đóng cửa lùi quá vùng test lại; kèo phá rồi test lại bị hủy |
| Mốc hủy của setup A (v1.6.2) | Đáy (mua) hoặc đỉnh (bán) swing gần nhất hình thành trước nhịp hồi; đóng cửa qua đó là cấu trúc của khung vào đã gãy |
| RR sau phí (v1.6.2) | (quãng lãi − phí khứ hồi) / (quãng lỗ + phí khứ hồi) |
| Ngày FX | FX day: mở lúc 17:00 giờ New York (22:00 UTC mùa đông, 21:00 UTC mùa hè); nến 1d và 4h của `fetch_fx.py` chia theo mốc này |
| Nến kích hoạt, thời điểm vào lệnh (v1.7) | Trigger candle: nến khung vào (hoặc khung chính) đã ĐÓNG CỬA khi setup A hoặc B ở `TRIGGER`; vào ở giá đóng cửa của nó, giá mở cửa nến kế, hoặc lệnh chờ trong vùng test. Chưa đóng cửa thì chưa phải tín hiệu; xem `entry-timing.md` |
| Hộp (trong ảnh ví dụ, v1.7) | Vùng cản hoặc hỗ trợ có độ dày, vẽ bằng hình chữ nhật; tương ứng với vùng test lại P1 ± 0.5 ATR của setup B hoặc vùng giữa EMA 34/89 của setup A. Bộ skill không có bộ dò hộp tự động |
| Thủng giả, bẫy gấu, bẫy bò (v1.7) | False break (bear trap, bull trap): giá đâm qua một mức, thường bằng râu hoặc nến chưa đóng, rồi quay lại. Trường hợp đã đóng cửa vượt rồi lùi quá vùng test thì skill gọi là phá hụt |
| Lỡ kèo (v1.7) | Missed entry: nến kích hoạt đã qua, giá đã đi xa vùng vào; không bù lệnh, chờ nhịp kế tiếp |
| Phang | Tiếng lóng: vào lệnh |
| Chốt tùy mồm | Tiếng lóng: chốt lời tùy ý, không đặt mục tiêu trước; trái với yêu cầu có mục tiêu và RR ≥ 1 trước khi vào (tr.36) nên bộ skill không dùng |
| First – Later (v1.7) | Cặp ảnh của cùng một biểu đồ: kịch bản chụp lúc quyết định và kết quả chụp lúc kết thúc; cách tự đối chiếu, xem nhật ký ở `validation-protocol.md` |
| `side_flips` (v1.7) | Số lần giá đổi phía so với hai EMA trong 13 nến đóng cửa cuối; từ 3 lần là cờ cảnh báo đi ngang quanh EMA, không đổi `BIAS` |
| Rà soát, quét (v1.8) | Scan: chạy cùng bộ quy tắc trên cả danh sách cặp và xếp mỗi cặp vào một nhóm (CÓ KẾ HOẠCH, SẮP KÍCH HOẠT, THEO DÕI, KÍCH HOẠT NHƯNG KHÔNG VÀO ĐƯỢC, ĐỨNG NGOÀI); xem `chart-fx-scan` |
| Trùng đồng tiền (v1.8) | Currency overlap: nhiều cặp cùng hướng một đồng tiền (ví dụ ba cặp đều USD yếu đi) gần như là một ý tưởng; không cộng dồn rủi ro vượt hạn mức |
| Cặp chéo (v1.8) | Cross pair: cặp không có USD, ví dụ EUR/GBP, GBP/JPY, AUD/NZD |
| Hình kế hoạch (v1.9) | Plan chart: hình vẽ điểm vào, dừng lỗ và mục tiêu của một kế hoạch đã tính bằng đường thẳng có mũi tên (số 1 điểm vào, 2 mục tiêu, 3 dừng lỗ); tên tệp có đuôi `_ke-hoach` |
| Mốc kích hoạt tham khảo (v1.9) | Reference trigger level: điểm vào tốt nhất có thể của cặp SẮP KÍCH HOẠT (A: EMA xa giá hơn trong hai EMA khung vào; B: P1); nến kích hoạt đóng cửa càng xa mốc thì RR càng kém |
| Kế hoạch chưa có mục tiêu (v1.9.1) | No-target plan: hình kế hoạch của cặp THEO DÕI chưa phá P1: có dừng lỗ và mũi tên chỉ hướng, không có mục tiêu hay RR vì Fibo extension chỉ có sau khi giá phá đỉnh hoặc đáy C1 |
| Bộ hình (v1.9.2) | Image set: mọi hình cùng mã và cùng mốc nến của một lần nhận định (ba hình khung, hình kế hoạch); thư mục `nhận định/<MÃ>/` mặc định chỉ giữ bộ mới nhất của mã, `--keep N` đổi số bộ giữ lại |
| TPS, Thùng Phá Sảnh (v1.10) | Straight flush (poker): tên người dùng đặt cho ca hiếm khi ba cách vào lệnh trùng nhau (phá Dow, phá trendline, vùng giá trị EMA): 4h giá trên (dưới) cả EMA34 và EMA89; 15m nhịp hồi có đường xu hướng chạm EMA34, một nến phá đường và vượt EMA34, quay lại test hộp rồi hình thành Dow; xem `chart-setup-tps` |
| VGT (v1.10) | Vùng giá trị: vùng giữa EMA34 và EMA89 (cách gọi của người dùng); trong TPS đáy hộp test là đáy VGT, tức đóng cửa dưới EMA89 và đường là phá hụt |
| Hộp (v1.10) | Box: vùng test lại ngay dưới điểm phá trong TPS, quanh mức đường tại nến phá và EMA34 (đáy tới EMA89); giá phải rời hộp rồi quay lại chạm hộp và giữ được |
| Đỉnh neo (v1.10) | Anchor: đỉnh cao nhất trước nhịp hồi (đáy thấp nhất khi bán), điểm đầu của trendline và là mục tiêu 1 của TPS (điểm cuối C1 của nhịp 15m) |
| Mức Dow (v1.10) | Dow level: đỉnh cao nhất lập sau cú phá (đáy thấp nhất khi bán); nến đóng cửa vượt (thủng) nó sau lần test lại là nến hình thành Dow, tức nến kích hoạt TPS |
| Trendline, đường xu hướng (v1.10) | Đường nối các đỉnh thấp dần của nhịp hồi trong xu hướng tăng (đáy cao dần khi bán): từ 2 điểm chạm, đủ dốc, không nến nào đóng cửa vượt trước khi phá, râu bất thường bị cắt; xem `chart-trendline` |
