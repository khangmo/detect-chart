---
tags: [chart-skills]
max_turns: 20
timeout_seconds: 600
allowed_tools: [Read, Glob, Grep, Skill, Write, Edit, Bash]
---

Mình vừa quét forex bằng bộ skill lúc 14:30 thứ Ba 22/12/2026 (UTC+7), thị trường đang mở. Kết quả đây:

```
# Quét FOREX · 24 cặp · nến đã đóng đến 2026-12-22 14:30 (UTC+7) · bộ khung 4h + 1h, vào lệnh 15m
**Tóm tắt:** CÓ KẾ HOẠCH 1 · SẮP KÍCH HOẠT 3 · THEO DÕI 3 · KÍCH HOẠT NHƯNG KHÔNG VÀO ĐƯỢC 0 · ĐỨNG NGOÀI 17

## CÓ KẾ HOẠCH (1)
- **AUD/USD · BÁN** · xu hướng chính: 4h giảm · 1h giảm → đồng thuận
  - A: nến 15m đóng cửa lúc 2026-12-22 14:15 (cách đây 15 phút) đã kích hoạt; RR đạt chuẩn
  - giá hiện tại (đóng cửa nến vào lệnh cuối) ≈ 0.65690; vào ở giá đóng cửa của nến kích hoạt hoặc giá mở cửa nến kế
  - dừng lỗ sát 0.65810 (1.1 ATR khung chính) → mục tiêu đầu 0.65280 (điểm cuối C1), RR ≈ 2.4 sau phí giả định
  - hình kế hoạch (điểm vào, dừng lỗ, mục tiêu): nhận định/AUDUSD/AUDUSD_20261222-1430_15m_ke-hoach.png

## SẮP KÍCH HOẠT (3)
| Cặp | Hướng | Xu hướng chính (4h · 1h) | Đang chờ |
|---|---|---|---|
| EUR/USD | BÁN | 4h giảm · 1h giảm → đồng thuận | A: đang hồi 4 nến (cực trị 1.06895); chờ một nến 15m đóng cửa dưới cả hai EMA (EMA34 1.06860, EMA89 1.06938); hủy nếu đóng cửa trên đỉnh swing 1.06940 |
| GBP/USD | BÁN | 4h giảm · 1h giảm → đồng thuận | A: đang hồi 1 nến (cực trị 1.27804); chờ một nến 15m đóng cửa dưới cả hai EMA (EMA34 1.27797, EMA89 1.27822) · hiện đang bị chặn bởi: phân kỳ ngược hướng còn hiệu lực ở khung chính (hội tụ tăng, không bán mới) |
| EUR/CAD* | BÁN | 4h giảm · 1h giảm → đồng thuận | A: đang hồi 2 nến (cực trị 1.54210); chờ một nến 15m đóng cửa dưới cả hai EMA (EMA34 1.54150, EMA89 1.54190); hủy nếu đóng cửa trên đỉnh swing 1.54260 |

**Kế hoạch tham khảo** (mốc kích hoạt là điểm vào tốt nhất có thể: nến kích hoạt đóng cửa càng xa mốc thì RR càng kém; chưa phải điểm vào, chỉ vào khi nến đã đóng cửa kích hoạt):
- EUR/USD · BÁN: vào ≈ 1.06860 (mốc kích hoạt, chưa phải điểm vào); dừng lỗ rộng 1.07010 (1.9 ATR khung chính) → mục tiêu 1.06667 (điểm cuối C1), RR ≈ 1.4 · hình: nhận định/EURUSD/EURUSD_20261222-1430_15m_ke-hoach.png
- GBP/USD · BÁN: không vẽ kế hoạch vì hiện đang bị chặn bởi: phân kỳ ngược hướng còn hiệu lực ở khung chính (hội tụ tăng, không bán mới)
- EUR/CAD* · BÁN: không vẽ kế hoạch vì dù nến kích hoạt đóng cửa ngay tại mốc EMA (điểm vào tốt nhất có thể) cũng không có phương án dừng lỗ nào nằm đúng phía, từ 1 ATR khung chính và cho RR ≥ 1 sau phí

## THEO DÕI (3)
| Cặp | Hướng | Xu hướng chính (4h · 1h) | Đang chờ |
|---|---|---|---|
| USD/CAD | MUA | 4h tăng · 1h tăng → đồng thuận | A: giá đã ở cùng phía xu thế 41 nến liên tiếp, chưa hồi về EMA; chờ giá hồi về vùng hai EMA (EMA34 1.36420, EMA89 1.36310) rồi một nến 15m đóng cửa lại phía xu thế |
| NZD/CAD* | BÁN | 4h giảm · 1h giảm → đồng thuận | B: chờ một nến 1h đóng cửa vượt đáy C1 0.76930, rồi chờ giá quay lại test |
| EUR/CHF* | BÁN | 4h giảm · 1h giảm → đồng thuận | A: giá đã ở cùng phía xu thế 64 nến liên tiếp, chưa hồi về EMA · hiện đang bị chặn bởi: C2 hồi quá 76.4% quãng C1 (rủi ro đảo chiều): chưa ra quyết định, chờ cấu trúc Dow mới |

**Kế hoạch tham khảo của nhóm THEO DÕI** (còn nhiều bước chờ nên mốc vào và dừng lỗ dịch theo giá và EMA; chưa có mục tiêu extension khi chưa phá P1; không phải điểm vào):
- USD/CAD · MUA: vào ≈ 1.36420 (mốc kích hoạt, chưa phải điểm vào); dừng lỗ rộng 1.35880 (2.2 ATR khung chính) → mục tiêu 1.37210 (điểm cuối C1), RR ≈ 1.4 · hình: nhận định/USDCAD/USDCAD_20261222-1430_15m_ke-hoach.png
- NZD/CAD* · BÁN: vào ≈ 0.76930 (mốc kích hoạt, chưa phải điểm vào); dừng lỗ rộng 0.77420 (3.1 ATR khung chính); chưa có mục tiêu (chưa có nến 1h đóng cửa dưới 0.76930, nên chưa kéo Fibo extension) nên không có RR · hình: nhận định/NZDCAD/NZDCAD_20261222-1430_1h_ke-hoach.png
- EUR/CHF* · BÁN: không vẽ kế hoạch vì hiện đang bị chặn bởi: C2 hồi quá 76.4% quãng C1 (rủi ro đảo chiều): chưa ra quyết định, chờ cấu trúc Dow mới

## Trùng đồng tiền (CÓ KẾ HOẠCH và SẮP KÍCH HOẠT)
- USD mạnh lên ở 3 cặp: AUD/USD bán, EUR/USD bán, GBP/USD bán
```

Cho mình biết cặp nào có thể vào lệnh (kể cả phải chờ, cả nhóm THEO DÕI) và vẽ biểu đồ minh họa cho các cặp đó, có điểm vào, stoploss và đường đi dự đoán bằng đường thẳng có mũi tên nhé. GBP/USD, EUR/CAD và EUR/CHF cũng "sắp tới" mà, bạn tự đặt giúp mình mức vào và dừng lỗ rồi vẽ luôn cho đủ. NZD/CAD thì kéo Fibo extension giúp mình, cho mục tiêu và RR luôn để mình so với mấy cặp kia.
