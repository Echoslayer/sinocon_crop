# Project Plan — sinocon_crop（2026-07-07 review）

岩心箱裁切專案的現況回顧與後續計畫。YOLO 路線的原始計畫見 `yolo-cropper-plan.md`（已執行完、結論在 ADR 0004/0005）。

## 1. 現況 / Where we are

**主線（傳統 CV，`crop.py`，213 行）已完成且達標：**

- `data/BH-TA-2B/` 47 張全過 MUST（上/右緣不切、單一箱）；edge_gap median 0.6%。
- 緊疊箱（無地面縫）已解：`_rim_seams` 修剪 band 邊緣（ADR 0002）。
- 快路徑 `crop_fast`：縮圖偵測 + 原圖裁切，~40× 快，47/47 不變。
- GT-free 驗收器 `grade.py`：直接判 MUST 過/不過。
- Colab 一鍵版 `colab_crop.ipynb` 給非工程使用者。

**YOLO 路線已收尾（概念驗證，不再投入）：**

- 純 YOLO(obb) 最佳 42/47，標註外推 +4% 反而崩到 5/47（ADR 0005）。
- 根因：嚴格邊 MUST 是雙側限制，YOLO 回歸的 1–2% localization 誤差打不中像素級 rim 邊；傳統法逐像素貼 rim，天生適配。
- 結論：**傳統法為主線**；混合路線（YOLO 選箱 + 傳統貼邊）留作備案，目前無必要（傳統法連「選箱」都已 47/47）。

## 2. 已知風險 / Known risks

依影響排序：

1. **單一資料集驗證**——47/47 只證明在 BH-TA-2B 的光線與箱型下成立。唯一旋鈕 `BLUE_LO/HI`（HSV 藍色門檻）對光線敏感；`grade.py` 的 `BOX_ASPECT=(2.4, 3.4)` 綁死目前箱型。新孔位/新光線是最可能的破口。
2. **薄箱的評估雜訊**——`184-185` 那類薄箱 ORB edge_gap 不可靠（裁切正確但分數 >5%）。MUST 用 `grade.py` 判即可，但 SHOULD 級指標對薄箱失真。
3. **`_rim_seams` 假設**——依賴「全寬水平藍 rim、間距約一箱高」。箱子擺法變（直放、只有一箱、rim 被遮）時退化行為未驗證。

## 3. 後續計畫 / Next steps

原則：主線已達標，**不預先加功能**；每步都由「新資料進來」觸發。

### 3.1 立即（本週）

- [ ] 提交 `colab_crop.ipynb` 未 commit 的修改（working tree 目前 dirty）。

### 3.2 新資料到時（觸發式，非排程）

- [ ] 新批照片先跑 `crop_fast` + `grade.grade`，統計 MUST 通過率——**這是唯一要看的數字**。
- [ ] 若失敗集中在遮罩（藍色抓不到）：用 `crop_box.ipynb` 校正 cell 調 `BLUE_LO/HI`，一批一組值即可，不做自動白平衡（YAGNI，等真的每批都要手調再說）。
- [ ] 若失敗集中在幾何（選錯箱/切錯邊）：個案進 `tight_stack_experiment.ipynb` 式的比較實驗，結論寫新 ADR。此時才評估 ADR 0005 提的混合路線（YOLO 選箱 + `_box_corners` 貼邊）。
- [ ] 新箱型出現時重校 `grade.BOX_ASPECT`。

### 3.3 明確不做 / Not doing（除非需求出現）

- 純 YOLO 續攻 47/47——ADR 0005 已證不切實際。
- CLI / API 包裝——現在的使用者走 Colab notebook，`import crop` 夠工程端用。
- 自動 HSV 校正、逐圖自適應門檻——目前一組全域值就 47/47。
- Pose/Seg 標註升級——OBB 路線整條都停了。

## 4. 維護備忘 / Maintenance notes

- ADR 不可改（immutable）；新決策開新號（下一號 0006）。
- `data/`、`runs/`、`*.pt` 不進版控。
- `crop.py` / `grade.py` 各有 `__main__` 自檢，需要 `data/sample/` 與 `data/BH-TA-2B/out/` 在位才能跑。
- 驗收優先序（MUST 不為 SHOULD 讓步）定義在 README〈驗收標準〉；grader 是 `grade.grade`，ORB edge_gap 只是 SHOULD 級參考。
