# sinocon_crop

把鑽探岩心箱（藍色塑膠箱）的照片，截出**中央那個箱子**並校正成正立矩形 —
對應人工裁切的 ground truth。

一張照片常疊好幾個箱子（上面那個還可能踩著腳），只要中間那個；箱子可能歪斜、邊緣破裂。

## 驗收標準 / Acceptance

優先序——**MUST 不可為了 SHOULD 讓步**：

- **必須**：①箱子**上緣不可切到**（下緣切到一點還可以）；②裁切內沒有上下無關的箱子。
- **盡量**：①少帶左右無關地板；②拉成正立矩形（箱子本身變形拉不直時，盡力即可）。
- **可選**：速度快、可後用、解耦。

直接判 MUST 過/不過用 `grade.grade(crop)`（免 ground truth）；ORB `edge_gap` 只是 SHOULD 等級的對齊分數。

## 狀態 / Status

主流程可用：`data/BH-TA-2B`（47 張）median 0.62%、mean 0.76%、**46/47 < 5%**。
緊疊案例（`116-120`/`120-124`/`124-128`）已用 rim-pair 修剪修好。
唯一 >5% 的 `184-185` 是薄箱、ORB 特徵少造成的指標雜訊，裁切其實正確。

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

大圖想快一點：在縮圖上偵測、原圖裁切（偵測 ~40× 快、結果幾乎不變）—
見 `crop_box.ipynb` 的 `crop_fast` cell。

判一張裁切有沒有過 MUST（免 ground truth）：

```python
import grade
grade.grade(out)   # {'pass': True, 'complete': True, 'single_box': True, 'aspect': 2.91, ...}
```

## 做法 / How it works (`crop.py`)

1. **藍色遮罩** — HSV 門檻（`BLUE_LO/HI`），輕量 morphology（重的會把相鄰箱子黏成一塊）。
2. **中央帶 `_central_band`** — 靠左右藍色側軌的有無，從一疊箱子中切出中間那個；
   再沿自身（可能歪斜的）上下 rim 外擴，封頂在 ~2% 高度，避免吃到鄰箱。
3. **離畫面中心最近的輪廓** → `minAreaRect` 取向，四角**貼到實際箱邊**（圓角無法避免，無可調門檻）。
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
