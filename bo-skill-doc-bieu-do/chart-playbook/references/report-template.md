# Mẫu báo cáo đọc biểu đồ

Dùng cho skill `chart-playbook`. Giữ nguyên thứ tự mục để kết quả so sánh được giữa các lần và giữa các agent. Điền `N/A` kèm lý do nếu một mục không áp dụng, đừng bỏ mục.

## Bản văn

```
# {MÃ} · nến ĐÃ ĐÓNG đến {thời điểm nến cuối, múi giờ} · khung {bối cảnh} + {chính} + {vào lệnh} (crypto và vàng: 1d + 4h + 1h hoặc 4h · FX: 4h + 1h + 15m hoặc 1h) · nguồn dữ liệu · {spot | bán khống} · hồ sơ {crypto | fx | gold}

KẾT LUẬN: {BIAS} · {A | B | C | KHÔNG CÓ SETUP} · {CHỜ | CÓ KẾ HOẠCH | ĐỨNG NGOÀI}
Một câu giải thích vì sao.

1. Xu hướng chính, đọc từ hai khung
   - khung bối cảnh ({1d | 4h}): UP | DOWN | UNCLEAR; EMA 89 dốc hay phẳng (x ATR / 20 nến); cấu trúc Dow thang chính
   - kết luận hai khung: ĐỒNG THUẬN | NGƯỢC NHAU (đứng ngoài) | MỚI MỘT KHUNG XÁC NHẬN (bối cảnh UNCLEAR) | THIẾU KHUNG BỐI CẢNH
   - khung chính ({4h | 1h}):
   - giá so với EMA 34/89: ... ; khoảng cách EMA34 x ATR, EMA89 y ATR → bình thường | QUÁ XA (không đuổi)
   - EMA 89: dốc lên | dốc xuống | phẳng (x% = y ATR / 20 nến; mốc phẳng của hồ sơ: 1% giá với crypto, 0.65 ATR với fx và gold)
   - cấu trúc Dow, thang chính (5×ATR): UPTREND | DOWNTREND | RANGE | TRANSITION; C1 = ... ; C2 = ... (C1 cùng hướng EMA)
   - cấu trúc Dow, thang chi tiết (3×ATR): ... ; C1 = ... ; C2 = ... ; "tạm thời" nếu phụ thuộc điểm cực trị đang chạy
   - EMA và chuỗi đỉnh-đáy: AGREE | PARTIAL | CONFLICT (CONFLICT = đứng ngoài)
2. Khung vào ({crypto và vàng 1h hoặc 4h | FX 15m hoặc 1h}; ghi "ngay trên khung chính" nếu vào lệnh trên khung chính)
   - đồng thuận | xung đột | không có dữ liệu; khoảng cách tới EMA (ATR), cờ quá xa
3. Độ hồi C2
   - thang chính: x% → SHALLOW | DEEP | REVERSAL_RISK · thang chi tiết: y% → ... · nhãn dùng (khác nhau thì lấy nhãn sâu hơn và nói rõ)
   - cách vẽ: xuôi | ngược chiều xu thế (nhãn Fibo đổi theo cách vẽ; luôn báo %)
4. Kịch bản
   - loại: A | B | C
   - trạng thái: CHƯA ĐỦ | ĐÃ KÍCH HOẠT | VÔ HIỆU
   - điều kiện kích hoạt kế tiếp: ...
   - thời điểm vào: nến {khung} đã kích hoạt (đóng cửa lúc ...) | đang chờ nến {khung} đóng cửa {trên | dưới} ... (mức giá ...); vào ở giá đóng cửa của nến đó, giá mở cửa nến kế hoặc lệnh chờ trong vùng test
5. Kế hoạch (chỉ khi trạng thái là ĐÃ KÍCH HOẠT hoặc có điều kiện rõ ràng)
   - vào: ... (nêu rõ: giá đóng cửa của nến kích hoạt, giá mở cửa nến kế, hay lệnh chờ trong vùng test)
   - dừng lỗ: giá ... (cách vào x% = n ATR; nhỏ hơn 1 ATR thì ghi "dễ bị quét")
   - phí đã dùng: phí sàn x%/chiều hoặc spread y pip (giả định, hay số người dùng đưa); mọi RR dưới đây tính sau phí
   - TP1: ... (RR ...) · TP2: ... (RR ...) · mục tiêu đã bỏ vì RR < 1: ... (hết mục tiêu đạt chuẩn thì ghi "kèo chưa đạt chuẩn")
   - neo extension của chu kỳ ({crypto và vàng 1d | FX 4h}): P0 ... · P1 ... · P2 ... (đã phá ngày ... | chờ đóng cửa vượt P1 | C1 đầu chu kỳ chưa hoàn tất); mức giá đã chạm ghi "đã đạt"
   - mục tiêu theo Fibo extension chỉ khi đỉnh/đáy gần đã phá và chu kỳ đã tái diễn C1; chưa thì ghi "chưa kéo extension" kèm điều đang chờ và lấy mục tiêu theo cản hoặc điểm cuối C1
   - chia phần: chốt 50% ở TP1, dời dừng lỗ về điểm vào
   - khối lượng: ... (mức lỗ ... ; dừng lỗ xa thì giảm). FX: giá trị danh nghĩa, không có trần 10% vốn; đổi ra lot và kiểm ký quỹ theo `fx-profile.md` mục 6. Vàng: số lot (1 lot = 100 oz, tối thiểu 0.01), hoặc nói rõ mức lỗ không đủ cho lot tối thiểu
6. Cảnh báo
   - phân kỳ/hội tụ MACD (khung chính và khung bối cảnh; tài liệu: tốt nhất ở H4): ... (STANDING còn hiệu lực | FAILED giá đã phủ nhận); còn STANDING thì ghi "khả năng đảo chiều (tr.33), chưa xác nhận (tr.36)" và mức giá cần phá
   - cấu trúc gom/xả: ...
   - cản lớn (điểm xoay thang chính) nằm giữa điểm vào và mục tiêu: ...
   - sideway / số lần dính dừng lỗ liên tiếp: ...
7. Điều kiện vô hiệu: giá/sự kiện cụ thể
8. Giả định và giới hạn
   - tham số [ADD] đã dùng: ... (hồ sơ fx thì nêu rõ: mốc EMA phẳng theo ATR, không trần vốn, dữ liệu Yahoo dựng lại, không có khối lượng, chưa kiểm ngoài mẫu; hồ sơ gold: thêm nguồn giá (chỉ số Binance không phải giá sàn, hoặc Capital.com), đo trên một năm, chưa backtest)
   - dữ liệu thiếu hoặc ước lượng từ ảnh: ...
   - phí/spread đã trừ (hoặc "chưa trừ phí"); swap, phí funding, trượt giá không tính
   - FX: các thứ nằm ngoài bộ skill (tin tức, chính sách ngân hàng trung ương, can thiệp tỷ giá, swap) ghi [NGOÀI PHẠM VI]
   - mã không phải crypto, cặp tiền hay XAUUSD: ghi "ngưỡng chưa hiệu chỉnh, chỉ để tham khảo"
   - Đây là kế hoạch minh họa, không phải lời khuyên đầu tư.
HÌNH: {PNG khung chính} · {PNG khung vào lệnh} · {PNG khung bối cảnh}
      (hoặc "chưa vẽ được hình: lý do" kèm mô tả mũi tên bằng chữ: giá đi từ ... tới ... nếu ...)
```

## Bản JSON (cho agent hoặc hệ thống khác)

```json
{
  "asset": "BTCUSDT",
  "data_until": "2026-01-01T08:00:00Z",
  "data": {"source": "csv | public API", "closed_candles_only": true, "market": "spot", "asset_class": "crypto | fx"},
  "costs": {"fee_pct_side": 0.1, "spread_pips": 0, "assumed": true},
  "frames": {"context": "D1", "primary": "H4", "entry": "H1", "entry_on_primary": false},
  "main_trend": {"context_state": "UP", "primary_state": "UP", "agreement": "AGREE"},
  "conclusion": {"bias": "LONG_ONLY", "setup": "A", "action": "CHO_KICH_HOAT"},
  "primary_frame": {
    "ema_state": "UP",
    "ema89_slope_pct_20": 2.1,
    "ema89_slope_atr_20": 1.9,
    "distance_atr": {"ema34": 0.9, "ema89": 2.4, "extended": false},
    "alignment": "AGREE",
    "structure": {
      "primary": {"mult": 5, "label": "UPTREND", "c1": {"start": 7766.0, "end": 9172.0},
                  "c2": {"extreme": 8635.0, "depth": 0.38, "class": "SHALLOW"}},
      "detail": {"mult": 3, "label": "UPTREND", "c1": {"start": 8400.0, "end": 9172.0},
                 "c2": {"extreme": 8635.0, "depth": 0.70, "class": "DEEP"}}
    },
    "depth_class_used": "DEEP"
  },
  "context_frame": {"ema_state": "UP", "ema89_slope_atr_20": 1.2, "distance_atr": {"ema34": 1.0, "ema89": 3.1, "extended": false}},
  "entry_frame": {"agreement": "AGREE", "distance_atr": {"ema34": 0.4, "ema89": 1.1, "extended": false}},
  "cycle": {"frame": "D1", "direction": "UP", "state": "CONFIRMED", "p0": 7200.0, "p1": 8900.0, "p2": 8100.0,
            "levels": {"1.0": 9800.0, "1.618": 10850.6, "2.618": 12550.6}, "reached": []},
  "scenario": {"type": "A", "status": "WAITING", "next_trigger": "H1 close above EMA34 and EMA89"},
  "entry_timing": {"state": "WAITING", "trigger_frame": "H1", "trigger_candle_close": null, "waiting_for": "H1 candle closes above EMA34 and EMA89",
                   "enter_at": "close of trigger candle | next open | pending order in retest zone"},
  "plan": {
    "entry": null,
    "stop": null,
    "stop_atr": null,
    "target_basis": null,
    "targets": [],
    "dropped_targets": [],
    "rr_first_target": null,
    "position_notional": null
  },
  "warnings": {"divergence": "none", "distribution": false, "sideways": false, "consecutive_stops": 0,
               "levels_in_path": []},
  "invalidation": "H4 close below EMA 89, or H1 close below the last swing low before the pullback",
  "assumptions": ["swing thresholds = 3 and 5 x ATR(14) [ADD]", "flat EMA threshold = 1% over 20 bars [ADD] (fx profile: 0.65 ATR over 20 bars)",
                  "extended from EMA = 6 ATR (EMA 89) or 4 ATR (EMA 34) [ADD]"],
  "limits": ["not financial advice", "no statistics available for these rules"],
  "images": ["XYZUSDT_20260101-0800_4h.png", "XYZUSDT_20260101-0800_1h.png", "XYZUSDT_20260101-0800_1d.png"]
}
```

## Giá trị quy ước

| Trường | Giá trị |
|---|---|
| `asset_class` (hồ sơ tham số) | `crypto` (mặc định), `fx`, `gold` (XAUUSD) (`analyze` tự nhận theo tên mã, hoặc `--asset-class`) |
| `bias` | `LONG_ONLY`, `SHORT_ONLY`, `STAND_ASIDE` |
| `main_trend.agreement` (xu hướng chính từ hai khung; trong JSON của `analyze` là `bias.trend_frames.agreement`) | `AGREE` (cùng hướng), `CONFLICT` (ngược hướng: đứng ngoài), `UNCLEAR` (khung bối cảnh chưa rõ: mới một khung xác nhận), `NO_CONTEXT` (thiếu khung bối cảnh), `PRIMARY_UNCLEAR` (khung chính chưa rõ nên chưa xét) |
| `frames` | crypto và vàng `D1` + `H4`, vào lệnh `H1` hoặc ngay trên `H4`; FX `H4` + `H1`, vào lệnh `M15` hoặc ngay trên `H1` (`entry_on_primary: true`) |
| `setup` | `A` (vùng giá trị EMA), `B` (phá cản và test lại), `C` (gom hàng xác nhận), `NONE` |
| `action` | `DUNG_NGOAI`, `CHO_KICH_HOAT`, `CO_KE_HOACH` |
| `structure.*.label` | `UPTREND`, `DOWNTREND`, `RANGE`, `TRANSITION` |
| `alignment` (EMA so với chuỗi đỉnh-đáy) | `AGREE`, `PARTIAL`, `CONFLICT` |
| `class` (độ hồi) | `SHALLOW`, `DEEP`, `REVERSAL_RISK` |
| `status` | `WAITING`, `TRIGGERED`, `INVALID` |
| `entry_timing.state` | `WAITING` (chờ nến kích hoạt), `TRIGGERED` (nến kích hoạt đã đóng cửa), `NONE` (đứng ngoài hoặc không có setup) |
| trạng thái setup B của script | `WAIT_BREAK`, `BROKEN`, `RETEST_IN_ZONE`, `TRIGGER`, `INVALID` |
| `cycle.state` (neo Fibo extension của chu kỳ) | `NO_C1`, `WAIT_BREAK`, `CONFIRMED` |
| `target_basis` | `cycle` (extension của chu kỳ), `resistance` (cản hoặc điểm cuối C1), `null` |
| trạng thái setup A của script | `WAIT_PULLBACK`, `PULLED_BACK`, `TRIGGER`, `INVALID` (nhịp hồi đóng cửa qua swing gần nhất trước nó) |
| trạng thái phân kỳ | `STANDING`, `FAILED` |
| kèo thiếu chuẩn RR | `KE_CHUA_DAT_CHUAN` (không mục tiêu nào có RR ≥ 1) |
| hình minh họa (`images`) | tệp PNG do `scripts/render_chart.py` vẽ, mỗi khung một tệp; không vẽ được thì để mảng rỗng và ghi lý do ở `limits` |

## Mức độ chắc chắn

Không đưa xác suất giả chính xác. Nếu cần nêu mức độ tin cậy, dùng ba nhãn **thấp / vừa / cao** kèm lý do ngắn (ví dụ "vừa: H4 và khung vào đồng thuận nhưng EMA 89 mới dốc lên, chưa có thống kê cho setup"). Với bộ skill này, "cao" hiếm khi phù hợp vì tài liệu gốc không có thống kê.

## Ví dụ điền (dữ liệu giả lập, để minh họa định dạng)

```
# XYZUSDT · dữ liệu đến 2026-01-01 08:00 UTC · khung D1 bối cảnh + H4 chính + H1 vào lệnh · hồ sơ crypto

KẾT LUẬN: LONG_ONLY · A · CHỜ
D1 và H4 cùng tăng, nhịp hồi H4 nông, nhưng H1 chưa đóng cửa lại trên EMA nên chưa có điểm vào.

1. Xu hướng chính: D1 UP (EMA89 dốc lên +1.2 ATR/20 nến) + H4 UP → ĐỒNG THUẬN. H4: giá 8420 trên EMA34 8310 và EMA89 8105; EMA89 dốc lên (+2.1%/20 nến); UPTREND, C1 7766 → 9172.
2. Khung vào (H1): giá dưới cả hai EMA sau nhịp hồi → chờ.
3. Độ hồi C2: 38% → SHALLOW (vẽ xuôi chiều: nhãn 0.618).
4. Kịch bản A: CHƯA ĐỦ; kích hoạt khi một nến H1 đóng cửa trên cả EMA34 và EMA89. Thời điểm vào: chưa có; chờ nến H1 đó, rồi vào ở giá đóng cửa của nó hoặc giá mở cửa nến kế.
5. Kế hoạch (dự kiến): vào ~8095, dừng lỗ dưới đáy nhịp hồi 8020 (0.93%), TP1 8350 (RR 2.6 sau phí 0.1%/chiều, giả định), TP2 8800 (theo cản cũ; chưa phá đỉnh C1 nên chưa kéo extension); khối lượng theo mức lỗ cố định, đã gồm phí.
6. Cảnh báo: không có phân kỳ H4; chưa dính dừng lỗ nào.
7. Vô hiệu: H1 đóng cửa dưới 7960 (đáy swing trước nhịp hồi) trước khi vào, hoặc H4 mất EMA 89.
8. Giả định: ngưỡng xoay 3×ATR(14) [ADD]; EMA phẳng khi <1%/20 nến [ADD]. Không phải lời khuyên đầu tư.
HÌNH: XYZUSDT_20260101-0800_4h.png · XYZUSDT_20260101-0800_1h.png · XYZUSDT_20260101-0800_1d.png
```
