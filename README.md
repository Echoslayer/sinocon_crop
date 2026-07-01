# sinocon_crop

把鑽探岩心箱（藍色塑膠箱）的照片，截出**中央那個箱子**並校正成正立矩形 —
對應人工裁切的 ground truth。

一張照片常疊好幾個箱子（上面那個還可能踩著腳），只要中間那個；箱子可能歪斜、邊緣破裂。

## 驗收標準 / Acceptance

優先序——**MUST 不可為了 SHOULD 讓步**：

- **必須**：①箱子**上緣不可切**、②**右緣不可切**（下緣、左緣切到一點還可以）；③裁切內沒有上下無關的箱子。
- **盡量**：①少帶左右無關地板；②拉成正立矩形（箱子本身變形拉不直時，盡力即可）。
- **可選**：速度快、可後用、解耦。

直接判 MUST 過/不過用 `grade.grade(crop)`（免 ground truth）；ORB `edge_gap` 只是 SHOULD 等級的對齊分數。

## 狀態 / Status

傳統 `crop.py` 為主線：`data/BH-TA-2B`（47 張）全數通過 MUST（上緣、右緣不切、單一箱）——
全解析度 `crop_box` 47/47、`crop_must`（快路徑 + 退回全解析度）也 47/47。上/右緣不切是靠四角的
**上緣與右緣用外緣（minAreaRect）**、左下角貼邊；緊疊上緣用 rim band 收進完整頂 rim。

**YOLO 路線**（概念驗證，ADR 0004/0005）：純 YOLO(obb) 最佳 ~42/47 MUST（貼緊標註），
仍輸傳統 47/47。標註**外推 +4% 反而更差（5/47）**——嚴格邊 MUST 是雙側限制，overshoot 會吃到地面、
undershoot 會切 cores，YOLO 回歸打不中精準 rim 邊（ADR 0005）。故不外推、傳統法為主。

## 安裝 / Setup

```bash
uv sync
uv run jupyter lab crop_box.ipynb
```

## 用法 / Usage

```python
import cv2, crop
out = crop.crop_box(cv2.imread("data/sample/0-4.jpg"))   # 回傳校正後的中央箱
cv2.imwrite("out.jpg", out)
```

**Google Colab 一鍵版**：`colab_crop.ipynb`——完全獨立（無外部 import、缺套件才 `pip install`），
上傳單張圖或指定資料夾即可裁切 + 判 MUST。

大圖想快一點：在縮圖上偵測、原圖裁切（偵測 ~40× 快、結果幾乎不變）—
見 `crop_box.ipynb` 的 `crop_fast` cell。

判一張裁切有沒有過 MUST（免 ground truth）：

```python
import grade
grade.grade(out)   # {'pass': True, 'top_intact': True, 'right_intact': True, 'single_box': True, ...}
```

## 做法 / How it works (`crop.py`)

1. **藍色遮罩** — HSV 門檻（`BLUE_LO/HI`），輕量 morphology（重的會把相鄰箱子黏成一塊）。
2. **中央帶 `_central_band`** — 靠左右藍色側軌的有無，從一疊箱子中切出中間那個；
   緊疊（無地面縫）時用 rim-pair 接縫收邊，**上緣收進完整頂 rim**（下緣可略切）。
3. **四角 `_box_corners`** — **上緣、右緣用外緣（minAreaRect）不可切**；左下角貼實際箱邊（可略切）。
4. **`warpPerspective`** 校正成正立矩形。

唯一需要校的旋鈕是 `BLUE_LO/HI`（光線）；幾何沒有逐圖門檻。

## 評估 / Evaluation

`crop_box.ipynb` 用 `edge_gap`（ORB 把裁切配準到 ground truth，量四角位移 % 對角線）
對 `data/BH-TA-2B/`（47 張）打分：**median 0.6%、44/47 < 5%**。

## 緊疊箱子 / Tight stacks

箱子疊太緊、中間沒有地面縫時，側軌 band 會多帶到鄰箱。
解法：偵測「兩條 rim 貼在一起」的接縫（`_rim_seams`），把 band 邊緣**修剪**到接縫，
而不是整碗換成 rim-line 分割（那會誤切 `52-56` 等）。
演算法比較（current / rim / hybrid / trim）在 `tight_stack_experiment.ipynb`。

## 文件 / Docs

- `docs/adr/` — 架構決策紀錄（見 [索引](docs/adr/README.md)）：0001 裁切方法、0002 緊疊修剪。
- `tight_stack_experiment.ipynb` — 緊疊分割的演算法比較實驗。
- `data/` 不進版控（見 `.gitignore`）。
