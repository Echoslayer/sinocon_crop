# ADR 0005 — YOLO 標註外推無效：嚴格邊 MUST 是雙側限制

Status: Accepted · Date: 2026-07-01 · Follows ADR 0004

## Context

ADR 0004 記錄 YOLO(obb) 首輪 42/47（貼緊 minAreaRect 標註），5 個失敗多為上/右緣切到
（模型 localization 略微 undershoot）。改進 #1：把標註上/右緣外推 4%，給模型 margin，重訓比較。

## 結果

外推 +4% 後 YOLO **反而變差：5/47**（edge_gap 2.57%）。診斷 `4-8`：`top_intact=False, top_rim=0.31`
——外推把裁切上緣推到 rim 之上、落到**地面**，grader 的「上緣要有藍 rim」同樣不過。

| 標註 | YOLO MUST | edge_gap |
|---|---|---|
| 貼緊 minAreaRect | 42/47 | 1.71% |
| 外推 +4% | 5/47 | 2.57% |
| 傳統 crop.py | 47/47 | 0.67% |

## Decision

**不外推**（`obb_label` 預設 `mtop=mright=0`）。純 YOLO 的最佳仍是貼緊標註的 ~42/47。

## 根因與後續

- 嚴格邊 MUST 是**雙側限制**：rim 必須**剛好落在裁切邊界**。undershoot→切到 cores、overshoot→吃到地面，兩者都不過。
- YOLO 回歸的 localization 誤差（~1–2%）打不中這個精準目標；傳統法用藍色遮罩**逐像素**算出 rim 邊，故 47/47。
- 要純 YOLO 達 47/47 不切實際；可行路線是**混合**：YOLO 偵測是哪個箱子 → 再用傳統 `crop._box_corners` /
  rim 邏輯把邊界貼到藍 rim（像素精準）。但那已非純 YOLO，且傳統法本身已 47/47。
- 結論：本任務傳統 `crop.py` 為主；YOLO 適合「偵測」但不適合單獨決定嚴格裁切邊。
