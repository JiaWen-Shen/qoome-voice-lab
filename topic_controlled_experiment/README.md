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

所有 chunk **長度對齊**到 350 CJK 字（AI 稿去標點後約 375 字是最短組）。AI 稿 10 篇全留
（12 字逐字串洩漏 0；短 n-gram 重疊是共用領域詞，話題控制的預期產物）。

## ⚠️ 先修一個方法 bug：top-k「distortion」其實漏了話題

原本用「語料池 top-100 高頻字元」當 distortion。但在**單話題**池裡，top-100 **有 72 個是內容字**
（應/產/供/業/需/劃/鏈/管/預/銷/貨…），根本沒濾掉話題。所以**用 top-k 算出的 AUROC 量的是話題、不是風格**，
全部不可判讀。改用**固定繁中功能字集（~60 字，語法詞、話題中性）**當 distortion 重測。

## 結果（Delta AUROC）

| case | 功能字（話題中性，主要） | top-k（洩漏話題，診斷對照）|
|---|---:|---:|
| 正對照：范冰 vs SCM | 0.691 | — |
| Iven vs 范冰（異作者異話題）| 0.798 | 0.788 |
| ★ Iven vs **同話題 AI 模仿稿**（按章）| **0.595** | 0.205（反轉偽影）|
| ★ 同上 **混章 split** | **0.545** | — |

- **top-k 的 0.205「反轉」是偽影**：那是「話題字飽和」——我的 AI 稿每句都在講供應鏈，比 SCM 真章節
  （夾雜案例/表格）更密集，於是在內容字特徵上「比 SCM 還像 SCM」。換功能字後反轉消失。
- 功能字下：異作者（Iven vs 范冰）~0.80 有訊號、但**同話題 AI 只有 ~0.55–0.60（接近隨機）**；
  連兩個真實作者的正對照也只 0.69 → **字元功能字層的作者訊號本來就弱**。

## 判定：**未決（gate inconclusive）**，不是「判死」也不是「可行」

- 不能說統計路線死：功能字下沒有反轉、仍有微弱正向訊號。
- 也不能說可行：~0.55 太弱，且負例集**太弱不足以下結論**——10 篇、單一模型、我自己寫、**非刻意模仿** Iven。
- 真正要能判，需要**計劃 Stage 2 動作1 指定的「刻意模仿稿」**：≥20 篇、獨立呼叫、非零溫度、明示「以此作者風格」，
  且**用個人 API 帳號**生成（Karen 已核准走個人帳號，但本機無 `.env` key，待指認 key 位置）。

## ⚠️ 給 Stage 3 的警告（從本輪 bug 學到）

Stage 3 計畫的 `style_vec_distance（生成稿 vs Iven 錨語料）`是**同一種「到錨 centroid 距離」的單類設計**，
本輪已見它會因話題飽和而反轉。Stage 3 必須：① 特徵/表徵要話題不變；② 加**兩類**（vs AI-known）對照，別只靠單類距離。

## 誠實邊界

1. 范冰為 s2twp 簡→繁，功能字分佈可能含轉換痕跡 → Iven vs 范冰 的 0.80 未必純風格。
2. AI 負例弱（見上）；只測字元層，jieba token 未跑。
3. SCM=2002 錨 → 全程**非 present-self gate**、不可對現役草稿打分、不進 `style_pack.json`。

## 下一步（見主回報）

1. 取得個人 API key → 生成 ≥20 篇刻意模仿稿 → 重測，才有資格判 gate。
2. 或直接評估 Stage 3 style embedding（唯一未被否定的辨識路線，但須採上述兩類設計）。
3. present-self gate 另需**現代** Tier A 錨（綠世界 2023-24，Karen 已確認純手寫）。

## 重跑

```bash
.venv/bin/python3 topic_controlled_experiment/verify.py   # → result_method_validation.json
```
