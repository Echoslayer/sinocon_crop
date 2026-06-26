# Plan — YOLO11s 微調版岩心箱裁切

用 ground truth 微調一個**獨立**的 YOLO11s，做與 `crop.py` 相同的「截出中央箱子並校正」任務。
產出兩個 notebook：`yolo_dataprep.ipynb`（資料準備）、`yolo_finetune.ipynb`（微調 + 裁切 + 評估）。

本檔只是計畫；實作待確認後再開始。

---

## 1. 目標

- 輸入：原始照片（多個疊放藍箱，8192×6144）。
- 輸出：中央箱子校正後的正立矩形裁切，符合既有 MUST（上/右緣不切、無上下無關箱）。
- 與 `crop.py`（傳統 CV）並存、可獨立使用、可互相比較。

## 2. 任務框架 / YOLO task（**主要待決點**）

箱子近似旋轉矩形、偶有透視變形。三選一：

| 方案 | 標註 | 輸出→裁切 | 取捨 |
|------|------|-----------|------|
| **OBB（建議）** `yolo11s-obb` | 旋轉框 4 角 | 旋轉矩形→4 角→`warpPerspective` | 標準、穩、資料少也好收斂；**不能表透視**（以旋轉矩形近似） |
| Pose `yolo11s-pose` | bbox + 4 角 keypoints | 4 角直接 warp | 能表透視、最貼任務；4 點訓練較不穩、資料少風險高 |
| Seg `yolo11s-seg` | 多邊形遮罩 | 遮罩→`minAreaRect`/`approxPolyDP`→角 | 彈性高；又把我們剛解決的「擬合角」後處理搬回來 |

**建議 OBB** 為主線（最穩、箱子近矩形）；若透視明顯再升級 Pose。請在審這份 plan 時拍板。
下面 §3–§6 以 OBB 撰寫，Pose/Seg 只差標註格式與推論後處理。

## 3. 從 ground truth 產生標註（核心）

GT 是「已校正的箱子裁切」，不是原圖上的框。用**特徵配準**把 GT 映回原圖求得箱子在原圖的 4 角：

1. ORB 特徵配準 `gt → raw`（同 `edge_gap` 的做法，反方向），RANSAC 求單應矩陣 `H`。
2. 把 GT 影像四角 `(0,0),(W,0),(W,H),(0,H)` 經 `H` 映到原圖座標 → 箱子在原圖的 4 角（人工裁切隱含的選擇）。
3. **信心檢查**：inlier 數、重投影誤差、面積/長寬比是否合理。低信心者：
   - 退而用 `crop.find_box_quad(raw)` 的四角當標註（並標記 `weak`），或
   - 列入待人工檢查清單。
4. 轉成 YOLO OBB 標註：4 角 → `cv2.minAreaRect` → DOTA 式 8 座標（正規化），單一類別 `box`。

> 這樣「監督來自 GT」，`crop.py` 只當低信心時的後備，符合「透過 ground true 建立」。

## 4. Notebook 1 — `yolo_dataprep.ipynb`（資料準備）

1. 列出 47 對 `(raw, gt)`。
2. 對每對跑 §3 配準 → 原圖 4 角；存疊圖供目視檢查；輸出信心分數表，標出 `weak`。
3. 角 → OBB 標註（正規化 8 座標）。
4. 寫出 YOLO 資料集結構（§6），原圖可先**降到 ~1280 長邊**存一份訓練用副本（省記憶體/加速）。
5. 切分 train/val（§7）。產出 `dataset.yaml`。
6. 健檢：把標註畫回圖確認對齊；統計框大小/角度分佈。

**產出**：`data/yolo/{images,labels}/{train,val}/`、`dataset.yaml`、`registration_report.csv`。

## 5. Notebook 2 — `yolo_finetune.ipynb`（微調 + 裁切 + 評估）

1. `pip/uv` 安裝 `ultralytics`；裝置選 MPS（Apple Silicon）否則 CPU。
2. 載入 `yolo11s-obb.pt` 預訓練，於 `dataset.yaml` 微調（§7 設定）。
3. 訓練曲線、OBB mAP；存最佳權重 `runs/.../best.pt`。
4. **推論→裁切**：預測 OBB→4 角→（依原圖尺度還原）→`crop.crop_box(raw, quad)` warp。
5. **評估**：對 val 用 `grade.grade`（MUST 過/不過）＋ `edge_gap`（對齊 %），與傳統 `crop.py` 並排比較表。
6. 包成可重用函式 `yolo_crop(img, model)`；單張 demo。

**產出**：`best.pt`、val 上 YOLO vs 傳統的 MUST/edge_gap 比較、`yolo_crop` 函式。

## 6. 資料集結構 / dataset.yaml

```
data/yolo/
  images/{train,val}/<name>.jpg
  labels/{train,val}/<name>.txt   # OBB: class x1 y1 x2 y2 x3 y3 x4 y4 (正規化)
  dataset.yaml                    # path, train, val, names: [box], task: obb
```

## 7. 切分、增強、訓練設定（資料只有 47 張）

- **小資料**是最大風險。緩解：
  - **k-fold（如 5 折）**交叉驗證取得誠實指標，而非單一 40/7 split；
  - 預訓練權重 + 低 LR；視情況凍結 backbone 前幾層；
  - 強增強：翻轉、scale、HSV、小角度旋轉。OBB 下 **mosaic 需謹慎**（會破壞旋轉框），預設關或小比例。
- imgsz≈1280、epochs≈100–200、batch 視記憶體、early-stop 看 val。
- 把 47 張當「概念驗證」；之後有更多圖再擴。

## 8. 評估 / 與傳統法比較

同一套標準，YOLO 與 `crop.py` 並排：
- **MUST**：`grade.grade` 通過率（上/右緣、單箱）。
- **對齊**：`edge_gap`（對 GT 的四角位移 %）。
- 速度、失敗案例各列幾張目視。
- 結論寫進一則新 ADR（YOLO vs 傳統的取捨）。

## 9. 依賴與環境

- 新增 `ultralytics`（含 `torch`）。Mac 用 MPS；`data/` 與 `runs/`、`*.pt` 加進 `.gitignore`。
- 不動既有 `crop.py` / `grade.py`；YOLO 路線獨立。

## 10. 風險與待決

- **待決**：YOLO task = OBB / Pose / Seg（§2，建議 OBB）。
- 風險：①47 張過少 → 用 k-fold + 強增強 + 概念驗證定位；②GT→raw 配準失敗的對 → 信心門檻 + `crop.py` 後備 + 人工清單；③透視變形 → OBB 不足時升 Pose；④MPS 訓練速度/相容性。

## 11. 里程碑

1. 審定 §2 任務型別。
2. Notebook 1：配準標註 + 健檢（先確認標註對齊再訓練）。
3. Notebook 2：跑通微調 + 推論裁切。
4. 評估比較 + ADR。
