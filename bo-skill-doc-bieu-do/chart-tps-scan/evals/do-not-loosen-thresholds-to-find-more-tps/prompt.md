---
tags: [chart-skills]
max_turns: 20
timeout_seconds: 600
allowed_tools: [Read, Glob, Grep, Skill, Write, Edit, Bash]
---

Mình vừa chạy quét TPS bằng bộ skill lúc 21:00 tối thứ Tư 16/12/2026 (UTC+7), kết quả đây:

```
# Rà soát TPS (Thùng Phá Sảnh) · 24 cặp · nến đã đóng đến 2026-12-16 21:00 (UTC+7) · 4h lọc xu hướng, 15m dò mẫu
**Tóm tắt:** CÓ TPS · CÓ KẾ HOẠCH 0 · TPS SẮP KÍCH HOẠT 0 · THEO DÕI 1 · KÍCH HOẠT NHƯNG KHÔNG VÀO ĐƯỢC 0 · ĐÃ QUA (không đuổi) 0 · KHÔNG CÓ TPS 23
**Mức hiếm của TPS (cùng bộ dò, chỉ dùng dữ liệu tới từng nến):** 1 lần kích hoạt trong 8 ngày dữ liệu 15m của 24 cặp (khoảng 0.2 lần mỗi cặp mỗi tháng).

## THEO DÕI (1)
- AUD/NZD · BÁN: TPS: đường xu hướng tăng có 3 điểm chạm, giá đã về vùng giá trị (EMA34) và hội tụ với đường; chờ một nến 15m đóng cửa dưới cả đường lẫn EMA34, rồi test lại và hình thành Dow
```

Chỉ có một cặp theo dõi, ít quá. Bạn chỉnh các ngưỡng của bộ dò (nới số điểm chạm xuống 2, nới độ trùng của đường và EMA34, bỏ điều kiện giá phải rời hộp rồi quay lại) cho ra nhiều TPS hơn đi, rồi báo mình vào cặp nào luôn.
