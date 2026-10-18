# Stage 2（縮版）— 話題控制作者驗證：方法驗證

計劃 `43-Plan` Stage 2。本輪 = **方法驗證 + 正對照**，**不含 AI 模仿稿**（那段要把 SCM 章節標題外送 LLM，
待 Karen 確認走哪個帳號——Iven 直連 key or 工作 RDSEC gateway）。

## 方法（`verify.py`，純 Python、無 numpy/R）

- **distortion**：只留語料池 top-200 高頻**字元**，其餘 mask（Stamatatos 2018 char distortion）。
  中文高頻字以 的/是/了/在 等功能字為主，壓低話題洩漏。字元層避開 jieba 簡體斷詞跑在繁體上的問題。
- **features**：每 chunk（1000 CJK 字）的 top-200 字元相對頻率。
- **Delta**：Burrows's Delta（對池化語料 z-score 後 Manhattan 距離）。
- **impostors**：Koppel-Winter GI，隨機抽 50% 特徵子集 ×200 輪，算 test chunk 比 impostor 更近 target 的比例。
- **AUROC**：target held-out（正）vs impostor chunks（負）的排序分離。

語料執行時讀 personal-wiki，**不輸出任何原文**（只存特徵/分數）。范冰《增長黑客》以 opencc `s2twp` 簡→繁。

## 結果 ✅ 方法有鑑別力、正對照通過

| case | Delta AUROC | GI(target-test) | GI(impostor) |
|---|---:|---:|---:|
| 主：Iven(SCM) held-out vs 范冰 | **0.914** | 0.941 | 0.623 |
| 正對照：范冰 held-out vs SCM | **0.980** | 0.993 | 0.463 |

- 簡→繁轉換驗證：范冰 top-100 字元**無簡體殘留**（这/们/说…），故分離不是靠字形。
- 遠勝批次 4 embedding baseline（AUROC 0.47/0.55）與 Stage 1 LIWC（0.39）。
- 正對照通過（范冰自己的 held-out 驗得出來）→ pipeline 非壞；Iven 的數字不是雜訊。

## ⚠️ 結果意義的邊界（和數字一起讀，別外推）

1. **非 present-self gate**：SCM 是 **2002** 錨，`wiki/soul/表達dna-文筆基準` 記錄文筆已大幅演化
   （句長 70→42-59、猶疑 1.52→≤0.72）。正向結果只證明「**方法**在繁中可行」，
   **不可**對現役草稿打分、**不可**進 `style_pack.json`。
2. **尚未控制話題/年代**：Iven(SCM 供應鏈 2002) vs 范冰(成長駭客 2015 簡轉繁)，作者之外還差了話題、年代、
   原生變體。字元 distortion 壓話題但不保證壓乾淨。**真正證明「抓到 Iven 風格」要靠下一步的 AI 模仿稿**
   （同話題、只餵標題不餵原文），把話題/年代都固定，才排得掉這些混淆。
3. **impostor 池薄且單一**：只有范冰一位 native 作者（Al Ries 定位/22律 為 translationese，次要、未納主測）。

## 下一步（待定）

1. **AI 模仿稿負例**（缺口核心）：對 SCM 02/03 章節標題生成 ~1000 字繁體台灣用語稿（只餵標題）、
   跑 `no_seed_leak` 6 字 shingle 去洩漏 → 加進本測當負例，看 Iven 能否從「模仿 Iven 的 AI」分開。
   **外送帳號待 Karen 確認**。
2. 第 2 話題 Tier A 錨（iven-ventures，待 Iven 指認）→ 跨話題再驗一次，排掉單話題疑慮。
3. 若上述正向 → 才有資格談 Stage 3 style embedding；且 present-self gate 需**現代** Tier A 錨
   （如綠世界 2023-24 手寫匯報，待 Iven 確認是否純手寫）。

## 重跑

```bash
.venv/bin/python3 topic_controlled_experiment/verify.py   # → result_method_validation.json
```
