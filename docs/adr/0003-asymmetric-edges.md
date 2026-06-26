# ADR 0003 — 上緣/右緣不可切：四角採非對稱外緣

Status: Accepted · Date: 2026-06-27 · Refines ADR 0001 的四角策略

## Context

驗收標準收緊：**上緣、右緣不可切到**；下緣、左緣切到一點可接受（見 README 驗收標準）。

ADR 0001 的 `_box_corners` 把 minAreaRect 四角**貼到最近的輪廓點**，會把圓角往內拉，
導致上緣、右緣各被切掉一條（如 `4-8` 上緣切 ~140px、`8-12` 右緣切 ~7%）。
另外緊疊箱子的 rim-seam 修剪把上緣 clamp 在接縫中點，切掉了目標箱自己的頂 rim（如 `120-124`）。

## Decision

非對稱處理，讓硬性 MUST（上、右）絕不切，軟性邊（下、左）才貼邊：

- **四角 `_box_corners`**：上緣與右緣的角（tl, tr, br）用 **minAreaRect 外緣**（落在 rim 外側，
  保住完整 rim 與圓角，代價是圓角處帶一點背景）；左下角 `bl` 貼最近輪廓點（可略切，少帶地板）。
- **中央帶上緣**：緊疊時 clamp 到接縫後，**沿頂 rim 藍色往上吃到底**，保住目標箱完整頂 rim
  （最多帶到鄰箱的底 rim 一條，不會帶到鄰箱岩心）。
- **Grader `grade.py`**：MUST 改為 `top_intact`（上緣 rim 在）＋ `right_intact`（右緣 rim 在）
  ＋ `single_box`（aspect 在單箱範圍）。

## Consequences

- `data/BH-TA-2B` 47/47 通過 MUST（全解析度 `crop_box`；`crop_must` 快路徑+退回也 47/47）。
- 上緣、右緣的圓角處會帶一小塊背景三角（可接受——MUST 優先於少帶地板的 SHOULD）。
- 部分覆寫 ADR 0001「四角貼輪廓避免背景」的取捨：現在上/右刻意採外緣、接受背景。
