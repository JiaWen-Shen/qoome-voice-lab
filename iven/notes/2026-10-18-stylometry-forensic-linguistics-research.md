---
title: 語氣指紋 — 文體計量/鑑識語言學研究與對接建議
type: reference
timestamp: 2026-10-18T00:00:00+08:00
source: Iven 看《大學炸彈客》後提問「語氣指紋有沒有心理學研究、能否優化萃取器/風格架構」
status: research-done · 待 Karen/Iven 決定是否落地
scope: 不改 style_pack.json / 不改 v4 extractor draft；只提供對接建議 + 一個可跑實驗
---

# 語氣指紋研究 — 給 voice-spike / persona 萃取器

## 0. 一句話回答 Iven

**有，而且分兩套，別混。** 炸彈客被抓那套是**鑑識語言學的「獨特標記」**（靠人認出招牌用詞，不是演算法）；你問的「可量化語氣指紋」是**統計文體計量 + 作者驗證**，心理學根源是 Pennebaker 的虛詞研究（LIWC，有繁中版 C-LIWC）。後者才是能優化我們架構的那條。

---

## 1. 炸彈客怎麼被抓的 ≠ 我們要的指紋

Kaczynski 是靠**質性獨特標記 + 家人辨識**定位，不是 function-word 統計：
- 異常拼寫（"wilfully"、"clew"）、北方方言（"rearing children"）、高學歷詞（"anomic"）——社會語言學家 Roger Shuy / FBI 的 James Fitzgerald 做的是**比對分析**。
- 臨門一腳是**弟弟 David** 認出 "cool-headed logicians" 是哥哥慣用語才報案。
- 劇裡/傳說的反轉成語 "eat your cake and have it" **未能查證**（The Conversation 原文沒這句），當都市傳說處理。
- 註：那套「電腦化詞頻分析」其實是 J.K. Rowling *Cuckoo's Calling* 案，不是炸彈客案。

**對我們的意義**：炸彈客路線 = 低頻、高辨識度的個人標記 + 人工辨認。**對應我們 style_pack 的 `typos`（獨特拼寫/錯字，等同 "wilfully"/"clew"）、`coined_terms`，以及 v4 §F catchphrases / §G metaphor_bank**（`no_seed_leak` 是複製偵測、`redefinition` 是盲測已否定的句式，都不屬這類）。但這條**不可自動化規模化**，只能當人工 QA 靈感，不能當訓練目標。真正能規模化的是下面第 3 節。

---

## 2. 我們已撞的天花板，學理上的解釋

| 我們試過 | 失敗原因（文獻佐證） |
|---|---|
| char n-gram 風格距離（B3.5/B3.6） | 低頻字詞被**話題污染**；Stamatatos 2018 指出要 mask 掉低頻內容詞才留得住風格（distortion 法）。我們 B3.6「控制話題後現形」完全對齊。 |
| pretrained 語意 embedding MiniLM/bge（批次4 AUROC 0.47/0.55） | 語意 embedding **被訓練成忽略風格**，拿它測風格近乎隨機是預期內，**不代表 style embedding 無效**。 |
| prompt-only LLM judge（絕/對比） | 可被表面規則湊分，撞天花板。 |

**關鍵漏洞**：FINDINGS §B3.6 那次 held-out「正例」是 `--real` **生成稿、不是 Iven 本人文字**，後來盲測也證明 Iven 不認那些稿像自己——所以 n-gram 把它們判成接近 slop 其實是**方法正常運作**，不是方法失效。
➡️ **「真 Iven 本人文稿 vs AI 模仿、同一話題、用風格專用特徵」的控制實驗，我們從沒跑過。** 這是最大的洞。

---

## 3. 補洞的正解：style-specific embedding（不是語意 embedding）

最有價值的方向。語意 embedding 失敗 ≠ 風格表徵失敗，恰好相反：
- **Rivera-Soto et al., ICLR 2024（arXiv 2401.06712）[來自摘要]**：用 LUAR 式**風格表徵**做少樣本偵測，風格向量「分得開真人作者，也分得開真人 vs 機器（GPT-4/Llama-2）」，UMAP 上優於語意 embedding (SBERT)、對改寫更穩健。⚠️ **範圍限定**：它證明的是「真人 vs 機器」的一般性分離，**沒有**證明「分得開 Iven 本人 vs 模仿 Iven 的 AI」——後者正是 §6 要我們自己測的。所以它支持的是**反-AI味 pre-filter**，不是「這是不是 Iven」的判準。
- **StyleDistance（NAACL 2025, arXiv 2410.12757）[來自摘要]**：用 LLM 生成「近乎等義、只改風格」的平行對，把風格從內容剝離，跨 40 種風格特徵。路線適合我們——可用 Iven 文稿為錨自動生成同題材風格變體當負樣本，不需人工標註。
- **Wegmann 2022 (CISR)[來自摘要]**：用「同對話」抽負樣本控制內容，比「同領域」或無控制更能分離風格 vs 內容。
- 中文 [推測]：英文模型別零樣本直套（可能重演 AUROC≈0.5），走多語版 **mStyleDistance** 或繁中微調。

---

## 4. Pennebaker / C-LIWC：能把 Iven 主訊號量化（Iven 問的心理學）

- Pennebaker《The Secret Life of Pronouns》[來自摘要]：**虛詞**（代名詞、連接詞、助動詞…）比內容詞更揭露人格/心理狀態。
- **繁中 C-LIWC 確實存在 [已驗證]**：黃金蘭等，《中華心理學刊》2012, 54(2):185-201，建於 LIWC2007，30 語文類別 + 42 心理類別、約 6,800 詞。LIWC2007 本身含認知歷程家族：insight(洞察)、cause(因果)、tentative(嘗試)、certainty(確定)[已驗證]；繁中版是否逐條保留這些類別 **[推測，待查詞表]**。
- **可量化我們一直抓不準的 Iven 主訊號**：
  - 「層層推導 vs 快速斷言」→ `(cause + insight) 詞頻` 高 = 推導型。
  - 「不快速下結論」→ `tentative ÷ certainty` 比值，當一個連續風格維度。
- 這對接到 v4 extractor 的 `voice_architecture.certainty_expression`，可做成**可解釋的數字欄位**。
- ⚠️ 待查證：繁中版是否逐條含上述類別詞表（只確認它建於 LIWC2007 結構）。

---

## 5. 對接現有架構

### 5a. style_pack.json 22 維的缺口
現有偵測方法只有 `heuristic` / `llm` / `contrastive` —— **沒有任何統計/embedding 維度**。建議新增一類 `kind: style_embedding` 與 `kind: liwc` 的**偵測端**維度（不是生成端）：
- `style_vec_distance`（LUAR/mStyleDistance 風格向量 vs Iven 錨語料）→ 反-AI味 pre-filter。
- `liwc_reasoning`（cause+insight 率）、`liwc_tentativeness`（tentative/certainty 比）→ 可解釋輔助。

⚠️ 跟現有維度的衝突要先解：`short_assertive`(w2)、`redefinition`(w2) 這兩個加分項，盲測已證實**跟 Iven「反對快速斷言、偏好層層推導」相反**（FINDINGS §B5）。導入 LIWC 推導/斷言度量時，這兩維該一起重新校準或降權，別混搭。

### 5b. v4 extractor（persona.json）
- §E `voice_architecture.certainty_expression` ← 用 C-LIWC tentative/certainty 給客觀錨點。
- §F `catchphrases` / §G `metaphor_bank` ← 對應炸彈客式「獨特標記」，維持人工 + `evidence_grade`，**不要**想用統計自動抽。
- §8 客觀評估 ← 加一條 `style_vec_distance`（生成稿 vs 本人語料）當 present-self 量尺。

### 5c. 鐵律（避免重蹈覆轍）
- **LIWC / 虛詞頻率只能留在偵測端，絕不可回灌生成 prompt**——低維可被 LLM 輕易湊數，一進 prompt gate 就失效。
- **統計指紋是 present-self（score1）**，不是 aspirational-self（score2）。只能當反-AI味 pre-filter + 「像不像現在的本人」，**不能**當 v3 之後的生成目標、也不取代 training-level。

---

## 6. 建議的控制實驗（補那個洞）—— 需先備新語料

**設計：Topic-controlled 真人 vs AI 模仿，用風格專用特徵**
1. 取 Iven 真實文稿涵蓋 ≥2 話題，各切成樣本。樣本長度 [推測]：Eder 歐語基準 ~5000 **詞**（非字），中文單位不同需重測，保守起點每樣本 ≥3000–5000 **字**、每話題數個樣本、隨機詞袋比連續段落穩。
2. **AI 模仿稿必須對「每篇真 Iven 樣本自己的話題」生成**（只餵題目/大綱、不餵原文，`no_seed_leak` 才有意義）。⚠️ **不可**直接用既有 `--real` / naive 稿——那些是 seed 題材（AI 產品失敗 / 過剩市場 / HITL），跟忘機/QB 真稿**不同話題**，直接拿來就是重蹈 B3.5 的話題混淆。
3. 另備一批**繁中、話題相配的他人文稿**當 impostor 背景語料。
4. 全部先做 **distortion**（mask 低頻內容字、只留高頻結構），再比：(a) **Koppel & Winter Impostors Method**（R 套件 `stylo::imposters`，近乎非監督，最適合「只有一位作者」情境）；(b) mStyleDistance / LUAR 風格向量 cosine。
5. 看能否在**控制話題後**仍把「真 Iven」獨獨挑出來。能 → 找到可規模化的辨識 gate；不能 → 才真的該判這條死刑（目前還沒資格判）。

**⚠️ 這不是零成本、今天就能跑**——步驟 2、3 都要新產語料：
- **語料現況 [已驗證]**：repo `training_data/tier_a_corpus/` 僅 ~3,000 字；`personal-wiki/wiki/soul/` ~42,000 字但多為「關於 Iven 的心智模型」非長篇本人文章；FINDINGS §B7 也記「Tier-A 距 dozens scale 仍差」。**忘機書稿 / QB 原始長文語料的位置與字數尚未證實**（eval_set 只撈了片段）。
- **前置條件**：先找到／彙整忘機+QB 原始長文，確認能供「≥2 話題 × 數個 ≥3000 字樣本」。供不出來就縮小設計（降樣本長度/話題數）並明講限制，別假裝跑得動。

**資料盤點**：純文體計量/驗證要的是**無標註但有作者歸屬的真實語料 + 話題相配 impostor**，**不是** preference pairs。那 10 組 pair 對這條路線無關、量級也差 3 個數量級（training-level 要數萬配對），別混用。

---

## 來源
- 炸彈客：The Conversation (Kreuz) / Wikipedia David Kaczynski
- 跨話題驗證：PAN（Springer 10.1007/978-3-319-98932-7_25）、Stamatatos 2018 distortion、Mikros & Argiri 2007 (E17-1107)
- 中文 Delta：Orekhov 全唐詩 arXiv 2407.08099、Eder 樣本長度
- style embedding：Rivera-Soto ICLR 2024 (2401.06712)、StyleDistance (2410.12757)、Wegmann 2022 (repl4nlp-1.26)、LUAR (2310.00436)
- C-LIWC：黃金蘭等 2012《中華心理學刊》54(2):185-201、Pennebaker
- Impostors：Koppel & Winter 2014 JASIST 65(1)、`stylo::imposters`

待查證：成語反轉真偽、C-LIWC 逐條詞表、mStyleDistance 繁中覆蓋、中文字單位的樣本長度。
