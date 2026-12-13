# Stage 1 — C-LIWC 可解釋特徵（偵測端）

計劃：`Vault 43-Plan-語氣指紋-辨識層優化可執行計劃_2026-10-18.md` Stage 1。
研究底：`notes/2026-10-18-stylometry-forensic-linguistics-research.md` §4。

> ## ⚠️ 重大更正（2026-10-18 晚）—— 先讀這段
> 本輪下方「未分離」結果的**根因是用錯語料**：當時手上沒有純 Iven 錨，被迫拿 Tier B 忘機（AI 協作）當 Iven 來源。
> 後來在 personal-wiki 發現 Iven ingest pipeline **早已標註 Tier A 純手寫語料**（SCM 著作 2002, ~84k 字）、
> 且 `wiki/soul/表達dna-文筆基準.md` **已用它算過文筆指紋**（含確定性/猶疑詞/千字、轉折、類比密度 + Iven 本人證言的時間演化）。
> 也就是：本 Stage 1 與 personal-wiki 既有工作**高度重疊且被其超越**（它有正確 Tier A 錨、Iven 證言）。
> **不要**把下方 AUROC 當結論；正確做法是接 `表達dna-文筆基準` 的 Tier A 基準，不是重跑我這套 Tier B 混淆版。
> 本目錄保留作「用錯語料會得到什麼」的負面示範 + 自建詞表/distortion/AUROC 的可重用程式。

## 做了什麼

純程式 deterministic 計分器（無 LLM，符合「程式能算的讓程式算」）：

- `reasoning_score = (cause + insight) 命中率 / 1000 token`
- `tentativeness   = (tentative + 0.5) / (certainty + 0.5)`（add-0.5 平滑）

詞表 `cogproc_lexicon_zh_v0.1.json`：**自建、非 C-LIWC**。C-LIWC（黃金蘭等 2012）是授權詞典、未取得，
不冒用其條目；只借 LIWC2007 的四類別名 (cause/insight/tentative/certainty)。計劃明訂「取不到就自建小詞表」。
v0→v0.1：移除 `其實`、`說穿了`（兩者同時是 style_pack 的 `connective_overuse` AI-slop 標記，
留在 insight 會讓 reasoning_score 變成量 slop 密度、構成循環）。`cogproc_lexicon_zh_v0.json` 保留為歷史。

**鐵律③ distortion**：只數封閉類認知線索詞、忽略低頻內容詞 —— 計數本身即 distortion，未略過此步。

斷詞 jieba，多字線索詞（因為／或許／毫無疑問…）進 userdict 保證切成單一 token。AUROC 純 Python，無 numpy。

## 語料分組

| 組 | 來源 | n(chunk) | 備註 |
|---|---|---:|---|
| pure-Iven | 本 repo `tier_a_corpus`（盲測 rationale/訪談） | 2 | 純 Iven，但量極小且是「解釋推理」的 meta 文本 |
| iven-AI協作 | personal-wiki 忘機 Iven-思維長文（全文+白皮書+卷一） | 26 | 執筆·AI 協作 L2，**非純 Iven 文筆**；卷六/卷八已排除（被全文包含） |
| ai-naive | blind_test v1-3 `naive_prof` 稿 | 10 | 未調校 AI slop（v1 的 naive_threads 排除：register 不同、僅 v1 有） |
| ai-real-attempt | blind_test v1-3 `real` 稿 | 10 | AI 模仿 Iven、Iven 盲測否定 |
| slop | `eval_set.json` slop | 5 | 通用 AI slop / 企業模板 |

## 結果 ⚠️ 未分離／不可判讀（gate 未過，誠實記錄）

**v0.1（現行，已去 slop 重疊詞）**

| 組 | reasoning μ | tentativeness μ |
|---|---:|---:|
| pure-Iven (n=2) | 8.14 | 0.666 |
| iven-AI協作 (n=26) | 4.34 | 0.720 |
| ai-naive (n=10) | 9.12 | 1.102 |
| ai-real-attempt (n=10) | 6.73 | 0.422 |
| slop (n=5) | 2.60 | 0.600 |

**AUROC（Iven 來源 vs 純 AI）**：`reasoning_score = 0.39`、`tentativeness = 0.398`
（0.5=隨機；兩者皆**無可見分離**）。

**v0（歷史，含 其實/說穿了）**：reasoning AUROC 0.21、tentativeness 0.386。去掉兩個 slop 重疊詞後
slop 組 reasoning μ 由 5.38→2.60、AUROC 由 0.21→0.39 —— 直接證實 v0 的 reasoning_score 有一部分
是在量 slop connective 密度，不是量推理深度。

### 判讀（謹慎，不過度解讀）

- 兩個特徵都**沒有**把 Iven 來源與純 AI 分開。
- 但這**不是對「推理深度特徵無效」的證據**：正例 28 篇裡 26 篇是道家哲學 **AI-協作**長文，
  對照組是 AI 商業短貼文 —— 話題、文類、長度、作者純度**同時**不同。任何分離或不分離都被混淆綁死，
  跟 B3.5 同型。**沒有純 Iven prose 錨（見 Stage 0），這組數字不具判準地位。**
- `ai-naive` reasoning 最高：AI 稿確實比忘機長文更密集地用顯性 cause/insight 連接詞。
  這頂多提示「淺層詞頻 ≠ 篇章推理結構」，但樣本混淆下**不足以**當結論。

### 結論

計劃 Stage 1 gate：「有可見分離 → 保留；無 → 記錄為負結果，不硬調。」
→ **gate 未過（未分離且語料混淆不可判讀），不硬調，不導入 `style_pack.json`**
（計劃對接步驟只在 gate 過才做；`short_assertive`/`redefinition` 亦未動）。

### 重跑

```bash
.venv/bin/python3 liwc_features/liwc_features.py   # → baseline_result.json
```

### 已知限制 / 若要翻案該怎麼做

- v0.1 已把 slop 重疊詞（其實/說穿了）移出 insight，但分離仍不出現 —— 問題不只在詞表，
  更可能是「層層推導」本就不是單層詞頻能捕捉的篇章級結構（但樣本混淆下這也只能當假說，不能當結論）。
- 真正判準需 **Stage 2 話題控制 + distortion + impostors**，且前提是先解 Stage 0 blocker
  （目前無純 Iven ≥3000 字 prose 語料；QB 2022 稿或可縮設計，待 Iven 確認作者歸屬，見
  `corpus_audit/corpus_manifest.md`）。
