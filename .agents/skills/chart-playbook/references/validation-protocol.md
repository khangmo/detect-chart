# Quy trình kiểm chứng trước khi dùng tiền thật

Tài liệu gốc đòi hệ thống phải được kiểm nghiệm ít nhất 6 tháng và tuân thủ tuyệt đối [DOC tr.36–37], nhưng không đưa số liệu nào. Quy trình dưới đây biến yêu cầu đó thành các bước làm được. Phần đề xuất thêm được gắn **[ADD]**.

## 0. Cố định trước, không đổi giữa chừng

Ghi vào một tệp và không sửa trong suốt thời gian kiểm chứng; nếu phải sửa thì bắt đầu đếm lại:
- EMA 34/89 (nguồn close); bộ khung (crypto: bối cảnh 1d, chính 4h, vào lệnh 1h hoặc 4h · FX: bối cảnh 4h, chính 1h, vào lệnh 15m hoặc 1h) và việc hai khung xu hướng chính ngược hướng thì đứng ngoài.
- Cách xác định điểm xoay (ngưỡng ZigZag) và cách định nghĩa "EMA đi ngang".
- Mức Fibo dùng (chọn 76.4 hoặc 78.6) và định nghĩa "râu nến quá dài".
- Quy tắc vào, dừng lỗ, chốt lời, chia phần, khối lượng.
Lý do: sửa tham số sau khi đã thấy kết quả là cách nhanh nhất để tự lừa mình (khớp quá mức vào dữ liệu cũ).

## 1. Vẽ lại trên dữ liệu quá khứ [ADD]

1. Chọn ngẫu nhiên 30–50 thời điểm trên H4 của nhiều mã và nhiều giai đoạn, **cả tăng, giảm và đi ngang**. Đừng chọn các đoạn "đẹp".
2. Tại mỗi thời điểm, chỉ cho phép nhìn dữ liệu đến thời điểm đó (che phần sau). Chạy quy trình 6 bước của `chart-playbook` và ghi quyết định.
3. Mở phần che, ghi kết quả giả định theo đúng kế hoạch (vào, dừng lỗ, TP1/TP2, chia phần).
4. Tính các số liệu ở mục 3. Cần ít nhất khoảng 30 lệnh cho mỗi setup (A, B, C) mới nên rút kết luận; ít hơn thì chỉ xem là thăm dò [ADD].

## 2. Giao dịch thử nhỏ hoặc demo

- Ít nhất 3–6 tháng (tài liệu: 6 tháng), mỗi lệnh rủi ro rất nhỏ so với mức định dùng thật [DOC tr.36–37; mức nhỏ: ADD].
- Tuân thủ tuyệt đối quy tắc: nghỉ sau 3 lần dính dừng lỗ liên tiếp, hạn mức ngày/tháng, chốt 50% rồi dời dừng lỗ [DOC tr.57, 60, 63].
- Tính phí và trượt giá vào kết quả [ADD]; tài liệu không nhắc nhưng chúng ăn vào lợi nhuận, nhất là với altcoin kém thanh khoản.

## 3. Số liệu theo dõi (theo từng setup A/B/C và theo từng khung)

| Số liệu | Cách tính |
|---|---|
| Số lệnh | tổng số lệnh đã đóng |
| Tỷ lệ thắng p | lệnh thắng / tổng |
| RR trung bình thực tế | lãi trung bình / lỗ trung bình |
| Kỳ vọng mỗi lệnh E (đơn vị R) | `p × RR − (1 − p)` |
| Tỷ lệ thắng/thua | lệnh thắng / lệnh thua (chuẩn của tài liệu: > 1, tức từ 6/10) |
| Drawdown tối đa | sụt giảm lớn nhất từ đỉnh vốn |
| Chuỗi dừng lỗ liên tiếp dài nhất | để so với quy tắc nghỉ sau 3 lần |
| Lệnh phá kỷ luật | số lệnh và kết quả của chúng |

Tiêu chí đạt (đề xuất): tỷ lệ thắng/thua > 1 với RR ≥ 1:1 [DOC tr.36, 58] **và** E > 0 sau phí [ADD], **và** drawdown tối đa nằm trong mức chịu đựng đã định trước.

## 4. Kiểm tra riêng từng ý tưởng [ADD]

- **Bộ lọc EMA:** so kết quả của cùng tập vào lệnh khi có và không có bộ lọc H4. Nếu bộ lọc không cải thiện E hoặc drawdown thì nó chưa chứng minh giá trị.
- **Mức Fibo extension:** so tần suất giá đảo chiều (hoặc tạm dừng) gần các mức 161.8/261.8 với tần suất ở các mức đặt ngẫu nhiên cùng số lượng. Với ≥ 10 mức, giá luôn gần một mức nào đó, nên chỉ khi mức Fibo tốt hơn mức ngẫu nhiên mới có ý nghĩa.
- **Độ hồi nông/sâu:** kiểm tra xu thế C1 có tiếp diễn mạnh hơn sau hồi nông so với hồi sâu không.
- **Phân kỳ/hội tụ:** đếm tỷ lệ cảnh báo đúng, sai và cả bao nhiêu lần giá tiếp tục đi theo hướng cũ (như WANBTC, tr.36).
- **EMA 34/89 so với 20/50/100/200:** nếu muốn biết 34/89 có thật sự tốt hơn không (tài liệu tr.68 nói cả thế giới dạy 20/50/100/200).
- **Cờ "quá xa EMA" (ngưỡng 6 ATR với EMA 89, 4 ATR với EMA 34) [ADD]:** ngưỡng chỉ được hiệu chỉnh để cờ hiếm khi bật (xem `scripts/calibrate_extended.py`); chưa ai kiểm chứng rằng giá thật sự quay lại EMA sau khi vượt ngưỡng. Đo: với mỗi lần cờ bật theo chiều xu thế, giá có hồi về trong N nến không, so với các lần cờ không bật; và khi vào đuổi lúc cờ bật thì E (kỳ vọng mỗi lệnh) có kém hơn vào sau nhịp hồi không. Tách theo mã, khung và giai đoạn.
- **Hai thang xoay (3 và 5×ATR) và nhãn thận trọng [ADD]:** kiểm tra hai thang có thường cho nhãn độ hồi khác nhau không, và khi khác nhau thì nhãn nào dự báo tốt hơn xu thế C1 tiếp diễn; thử thêm các hệ số khác (2–8×ATR) rồi cố định một cặp trước khi đo kết quả.
- **Lọc mục tiêu theo RR [ADD]:** so kết quả khi giữ mọi mức extension và khi bỏ các mức RR < 1; ghi tỷ lệ kèo bị loại vì không đạt chuẩn.
- **Dừng lỗ nhỏ hơn 1 ATR [ADD]:** đếm tần suất bị quét so với dừng lỗ từ 1 ATR trở lên, trước khi tin rằng RR cao ở dừng lỗ chặt có ý nghĩa.

## 5. Bẫy cần tránh

- **Hậu kiến:** nhìn cả biểu đồ rồi mới đánh dấu điểm xoay, vùng mua. Luôn che dữ liệu sau thời điểm đọc.
- **Chọn lọc ví dụ:** chỉ lưu những lần đúng. Nhật ký phải có mọi lệnh, kể cả bỏ qua và phá kỷ luật.
- **Đổi tham số sau khi thấy kết quả.**
- **So sánh nhiều lần mà không điều chỉnh:** thử 20 biến thể rồi chọn cái tốt nhất gần như chắc chắn là khớp ngẫu nhiên.
- **Một giai đoạn thị trường:** crypto 2018 là giai đoạn chuyển sang giảm; kiểm tra thêm giai đoạn tăng và đi ngang.
- **FX không được kiểm chứng bằng số liệu của crypto (và ngược lại):** hồ sơ FX (`references/fx-profile.md`) mới được hiệu chỉnh trong mẫu 23 tháng trên 9 cặp tiền chính; số đo chỉ cho thấy bộ lọc không còn luôn bảo đứng ngoài, không chứng minh lợi thế giao dịch. Nhật ký và kiểm chứng 6 tháng phải làm riêng cho FX, tính cả spread, swap và trượt giá, và tách theo cặp. Đã có backtest cơ học của bộ quy tắc (18 và 21/12/2026): chưa thấy lợi thế, xem `backtest-summary.md`.
- **Bỏ qua kích thước lệnh:** thắng nhỏ, thua lớn do dừng lỗ xa mà không giảm khối lượng.
- **Tính cả nến đang chạy:** quy tắc "đóng cửa vượt" chỉ đúng với nến đã đóng; khi vẽ lại quá khứ, dùng `scripts/fetch_klines.py --until` để cắt dữ liệu đúng thời điểm.
- **Tự hiệu chỉnh trên đúng đoạn mình đang đọc:** ngưỡng "quá xa EMA" hiện lấy từ một mẫu ngắn BTC/ETH; hiệu chỉnh trên một tập, kiểm tra trên tập khác (mã khác hoặc giai đoạn khác). Mốc "EMA 89 phẳng" của hồ sơ FX cũng vậy: chọn trên 9 cặp và 23 tháng, chưa kiểm ngoài mẫu.

## 6. Nhật ký giao dịch (mẫu)

| Cột | Ví dụ |
|---|---|
| Ngày, giờ vào | 2026-01-05 14:00 |
| Mã, khung | ETHBTC, H1 (H4 lọc) |
| Setup | A / B / C |
| Lý do vào (một câu) | H4 trên EMA, H1 đóng cửa lại trên EMA 34/89 sau hồi nông 40% |
| Vào / dừng lỗ / TP1 / TP2 | 0.0720 / 0.0698 / 0.0760 / 0.0825 |
| Dừng lỗ cách vào (%) | 3.1% |
| Khối lượng, mức lỗ dự kiến | 1.600$, 50$ |
| RR dự kiến | 1.8 và 4.8 |
| Kết quả (R) | +1.0R (chốt 50% rồi hòa vốn phần còn lại) |
| Có phá kỷ luật không | Không / Có: ... |
| Bài học | ... |

Ghi cả các lệnh thắng [DOC tr.57]. Hành vi nào lặp lại dẫn đến thua thì bỏ ngay [DOC tr.57].

**Cặp ảnh First – Later [ADD].** Với mỗi kịch bản, lưu hai ảnh của cùng một biểu đồ: *First* chụp lúc ra quyết định (đã có nến kích hoạt hoặc điều kiện đang chờ, vùng test, dừng lỗ, mục tiêu), *Later* chụp khi kết thúc (chạm dừng lỗ, chạm mục tiêu, hoặc kịch bản bị vô hiệu); ghi tên hai tệp vào nhật ký. `render_chart.py` vẽ được ảnh First; ảnh Later vẽ lại bằng dữ liệu đến lúc kết thúc. Cách này so được kịch bản với kết quả mà không bị hậu kiến, và buộc phải lưu cả ca thua và ca bỏ qua. Bộ ví dụ ở `entry-timing.md` thì ngược lại: chọn sau khi biết kết quả, nên đừng lấy nó làm nhật ký.
