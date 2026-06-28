# ADR 0004 — YOLO11s-obb vs 傳統 crop.py：傳統法為主，YOLO 為概念驗證

Status: Accepted · Date: 2026-06-28

## Context

依 `docs/yolo-cropper-plan.md` 建了獨立的 YOLO 路線（`yolo_dataprep.ipynb` 產 OBB 標註、
`yolo_finetune.ipynb` 微調 + 裁切），用 5-fold 交叉驗證與傳統 `crop.py` 比較。

標註來自 GT→raw 配準的四角，再取 `minAreaRect` 當 OBB（**貼緊箱子**）。

## 結果（5-fold out-of-fold，47 張）

第一輪設定：`yolo11s-obb`、50 epochs、imgsz 1024、mosaic 關、輕增強。

| | MUST 通過 | edge_gap 中位 |
|---|---|---|
| 傳統 `crop.py` | **47/47** | **0.67%** |
| YOLO(obb) | 42/47 | 1.71% |

- YOLO 偵測本身 trivial（每折 mAP50 = 1.0，單一明顯物件）。
- YOLO 5 個 MUST 失敗（`16-20, 48-52, 56-60, 184-185, 8-12`）多為**右/上緣被切**。
  實證 `8-12`：`right_rim=0.50`（剛好不過）、top 正常、aspect 3.01 → 右緣切到。

## Decision

**傳統 `crop.py` 維持為主線**；YOLO 為概念驗證，暫不取代。

## 根因與改進

- 失敗根因：OBB 標註是箱子的 `minAreaRect`（貼緊），但 MUST 要求**上/右緣不可切**，
  傳統法是刻意把上/右角往外推（ADR 0003）。YOLO 忠實學了貼緊的標註 → 上/右緣差幾 px → 嚴格 grader 不過。
- 改進（未做）：①產標註時把上/右緣外推（把 ADR 0003 的規則編進 label），或直接用 `crop.py` 的外推四角當標註；
  ②加資料、用 80 epochs / imgsz 1280；③或改 Pose（4 角）表透視。
- 47 張屬概念驗證；YOLO 可行（89% MUST、gap < 2%），但本資料集上沒贏傳統法。
