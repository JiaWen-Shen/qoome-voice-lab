# 立論層（argument layer）POC

「立論抬成獨立一層、先存再選」的離線驗證。規格來源：

- `qoome-soul/docs/提案-立論層獨立化-v0.1.md`（PR qoome-soul#12，已合併 main `53e4d17`）
- Vault `Qoome-Edge-Console/01-靈魂模組/寫手像人類寫手/維醫寫手/維醫-執行版本-本人風格三層_2026-12-08.md` §0.6
- 任務單 `iven-qoome/qoome-workspace#1878`（母單 #1323、回覆單 #1583）

⛔ **方向尚未經 Iven 拍板**（提案決策卡④「立論要不要獨立成第 6 段」）。本 POC 的用途正是**在拍板前先證明這個機制會動**，不是已核准的實作。

## ⚠️ 這個 repo 是 public

`gh repo view JiaWen-Shen/qoome-iven-voice-spike` → `PUBLIC`。
所以 POC **不放任何真 Edge 的 soul／立論內容**（提案 §8 原寫「先以單一 Edge（dr-ben）試行」，在 POC 階段改用**合成資料**，形狀相同、驗收等價）。`fixtures/*.json` 都帶 `is_synthetic: true`。維醫語料要等去識別後才談入庫，且不入本 repo。

## 跑

```bash
python3 pipeline_demo.py                 # 5 篇、每篇 1 條立論、threads
python3 verify.py results/run.json       # 驗收

python3 pipeline_demo.py -k 2 -n 5 --out results/run-k2.json   # 看立論庫枯竭
python3 verify.py results/run-k2.json

python3 selector.py --topic "..." -k 2   # 只看選立論那一步

# 真語意判定（三種 judge）
python3 pipeline_demo.py --judge-file judges/scores_model-session_2026-12-13.json \
        --out results/run-judged.json    # 存檔的模型評分：真語意、不打 API、可重跑覆核
python3 verify.py results/run-judged.json
python3 pipeline_demo.py --real          # 打真 LLM（需 ANTHROPIC_API_KEY，花額度）
```

無第三方依賴（只有 `--real` 需要 `anthropic`）。

**三種 judge 的差別**：`stub`＝deterministic 假分數，只證管線會動，**不是語意判定**；
`--judge-file`＝把模型的語意評分先存成檔再餵進來，**是**語意判定且結果可覆核（分數與理由都在檔裡）；
`--real`＝每次現打 LLM。`judges/*.json` 另記 `semantic_overlap_found`（哪幾條其實在講同一件事），供 V5 用。

## 檔案

| 檔 | 做什麼 |
|---|---|
| `schema/argument.schema.json` | 立論條目形狀（提案 §3 的 8 個欄位）。**不是** `soul.schema.json` 的一部分——提案 §10 明定 v1 不改 soul schema |
| `fixtures/soul.synthetic.json` | 合成 soul（思維指紋 F1–F4＋stance S1） |
| `fixtures/library.synthetic.json` | 合成立論庫 8 條（7 現役、1 候選） |
| `selector.py` | 選 k 條立論：硬篩（程式）→ 證據強先排（程式）→ 相關性（模型） |
| `pipeline_demo.py` | soul → 立論庫 → 選 k → 口吻版型 → 稿；連跑 N 篇並寫 `usage_log` |
| `verify.py` | 驗收 V1–V4，並明列 stub 證不到的部分 |

`parent` 欄位沿用本 repo `editorial_loop/fixtures/ideation_soul.json` 既有的 `thinking_ref` 形狀（`v1#/thinking_fingerprints/0`），不另發明一套平行 schema。

## 三道關卡的分工（為什麼這樣切）

1. **硬篩（程式·deterministic）**：`status=="現役"`、平台命中、`id` 不在已用清單。
   `usage_log` 跨篇去重是純程式邏輯，**不需要模型**。
2. **選（模型）**：題目 × 立論的語意相關性，取前 k——**鐵律 #11：語意判定交模型，不用關鍵字／詞表**。
   `--stub` 用 deterministic 假分數，刻意**不做關鍵字比對**（那會假裝自己是語意判定，反而掩蓋鐵律 #11 的要求）。
3. **排序（程式·deterministic）**：選中的 k 條再依 `evidence_level` 強先排。

> ⚠️ **證據強度只排序、不決定誰被選**。agent-pool#74 明寫「選點不變只改輸出順序」，提案 §4／§5 也沒把證據當 selector。
> 第一版寫成「證據先排、同級才比相關性」，等於讓一條**證據強但離題**的立論贏過**證據中等但切題**的——已改掉。
> 若日後要讓證據決定誰被選，那要是 v0.2 的明文決策。

## 驗收結果（2026-12-13）

### 模型語意判定（`--judge-file`，`n=5, k=1, threads`）

| | 項目 | 結果 |
|---|---|---|
| V1 | 同作者連 5 篇立論不重複（id 層） | ✅ A6→A1→A3→A2→A5 |
| V2 | 注入只帶挑中的 k 條，沒把整庫塞進 prompt | ✅ |
| V3 | 注入字數 ≤ 現況 `centerRefs` 基線 | ✅ 最大 57 字｜全庫 2004 字｜基線 242 字（取代後淨省 185 字） |
| V4 | 庫規模天花板 | ✅ 可用現役 6 條、需 5 條 |
| V5 | **語意層不重複** | ❌ **抓到 1 組**：A1＋A2 都架在「誰買單」的框架上 |

`k=2`：第 4 篇枯竭（可用 0、需 2）。

### stub 跑同一組的對照：**stub 在 5 篇裡挑錯 4 篇**

| 題目 | stub 挑的 | 模型挑的 |
|---|---|---|
| 要不要現在就導入 AI 工具 | A7 | **A6**（「趁早做錯方向比晚做更貴」直接回答時機） |
| 導入前該先問什麼 | A5（會做不等於能交付——**答非所問**） | **A1**（先定受益者與理由再談功能） |
| 小團隊的導入節奏 | A3 | A3（唯一一致） |
| 導入失敗最常見的原因 | A1 | **A2** |
| 怎麼判斷該自己做還是外包 | A2 | **A5**（拆層封裝、否則永遠賣時間——這題的正解） |

→ 這就是為什麼 stub 的綠燈不能當「挑得準」的證據：**管線會動 ≠ 挑得對**。

⚠️ **V3 的數字是「合成 soul 規模」**，不是產線數字。基線照 `lib/soul.ts` 的 `centerRefs` 真公式算
（`thinking_fingerprints` ＋ `soul_layers`，**不含 `stances`**），但真 soul 的指紋條數與字長都比合成的大。
產線的真實邊際要在 agent-pool 量 `r51-5`。

## 真的寫出來的稿

`stub_write` 只把輸入拼回去（`[稿·stub] 題目=…｜立論=…｜口吻=…`），**看不到文章**。
`drafts/model-session_2026-12-13.md` 補上這一段：由模型照同一組注入與口吻版型真的寫，含兩組對照——
**同題目換立論**（內容全換）、**同立論換口吻**（主張不變、結構全變）。

⚠️ 那份**不是任何人的口吻**：口吻只套 `VOICE_TEMPLATES` 的一句版型，真的口吻層（風格側寫）還沒重寫；
題目也是合成的 AI 導入題，不是醫美題。它證的是「三層可以分開挑」，不是「像本人」。

## 這個 POC 證到什麼、證不到什麼

| | stub | 要什麼才證得到 |
|---|---|---|
| L1 立論可列舉、可標記用過、跨篇 id 不重複 | ✅ | — |
| L2 「先存再選」管線串得起來（選立論→選口吻→寫稿） | ✅ | — |
| L3 注入預算：取代 `centerRefs` 而非加總 | ✅ 字數算得出來 | 真 prompt 要在 agent-pool 量 `r51-5` 邊際 |
| L4 挑到的立論真的切題 | ✅ 已用模型判定（`--judge-file`） | 產線要接真 LLM judge |
| L5 語意層不重複（不同 id 其實在講同一件事） | ⚠️ **已驗出問題**：V5 抓到 A1＋A2 | 自動化要讓 judge 每輪回報近義對，不是查靜態清單 |
| L6 寫出來像不像本人 | ❌ 不在本 POC | 本 repo 既有 `blind_test_drafts`／`style_distance_calibrate` |

## POC 跑出來的四個設計發現（1–3 已回寫進提案 v0.2 PR iven-qoome/qoome-soul#13；第 4 項是模型判定後才發現）

1. **庫規模＝跨篇不重複的硬天花板**：連 N 篇 × 每篇 k 條 ≤ 可用現役條目數。合成庫 7 條現役（threads 命中 6）時，`k=2` 只撐 3 篇就枯竭。
   → 提案缺一段「補庫機制」：枯竭時走校準產生／A2 回流補條目，還是允許重用最久沒用過的？**這是提案 v0.2 要補的空白**。
2. **`centerRefs` 的主要消費端是 `author-argument`，不是 `social-writer`；而且它有兩個用途**。
   提案 §5 把 `centerRefs` 標成 social-writer，**標錯了**（v0.2 要更正）。實際用它的有四處：
   - `agents/author-argument/tools/index.ts:538`（`chainsUser`，立論）
   - 同檔 `:586`（`judgeUser`，評審）
   - 同檔 `:684`（鏈驗證白名單）—— **這裡是硬擋**：`refs.includes(center.ref)` 不中就 `problems.push('中心思想的參照…不在 soul 裡')`，整條鏈被丟掉
   - `agents/social-writer/tools/index.ts:957/977`（注入文字＋`judgeAction` 的白名單，不中只記 warning）

   所以兩個用途都要接：**注入文字**＋**`center_ref` 白名單**。立論條目的 `parent` 可以推出白名單
   （`parent` 指回 F-id／層名），但提案 §5 只寫了「改讀立論庫選中的條目」，沒寫白名單那一半。
   漏掉的後果不只是 warning——在 author-argument 會讓鏈**整條被丟**。
   （POOL-03 的根因「立論 centerRefs 每天錨同一條 F4」也是住在 author-argument，不是寫手。）
3. **候選區（`status=="候選"`）要有升級路徑**：POC 讓候選不出場（比照 `candidate_pool`，回饋先不升），但提案沒定「候選→現役」由誰、依什麼升。
   → 依七題 §2「立論由操盤手自理」推論應該是操盤手手動升，但提案該寫明。
4. **跨篇去重要做在語意層，不是只比 id**（2026-12-13 模型判定跑出來的新發現）。
   模型判定那一輪 **V1（id 層）是綠的，但實際上重複了**：A1「先定誰有理由買單」與 A2「一開始沒人買單的日後最貴」
   是同一個「誰買單」框架的兩種說法，卻被排進同一組 5 篇裡。
   → 提案的 `usage_log` 只擋得住同一個 id 再用，擋不住「換個 id 講同一件事」。
   需要的是**選立論時讓 judge 同時回報與已用條目的近義關係**，或在建庫時就標 `near_duplicate_of`。
   也因此 V1 綠燈的意義很有限——它只證明程式沒重複發同一個 id。

## 不碰什麼

不連 production、不讀真 Edge 資料、不碰 `qoome-soul` 工廠、不改 `soul.schema.json`。驗過才談進真 soul（Karen 2026-12-08）。
