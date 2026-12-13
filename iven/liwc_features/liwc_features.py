#!/usr/bin/env python3
"""Stage 1 — C-LIWC 風格偵測端可解釋特徵（deterministic，無 LLM）。

兩個數值（計劃 Stage 1）：
  reasoning_score  = (cause + insight) 命中率，每 1000 token
  tentativeness    = (tentative + 0.5) / (certainty + 0.5)   # add-0.5 平滑
詞表：`cogproc_lexicon_zh_v0.json`（自建、**非** C-LIWC，見該檔 disclaimer）。
鐵律③ distortion：只數封閉類認知線索詞、忽略低頻內容詞 —— 計數本身即 distortion。

語料分組：
  pure-Iven       本 repo tier_a_corpus（Iven 盲測 rationale / 訪談，純 Iven，但量極小）
  iven-AI協作     personal-wiki 忘機 Iven-思維 長文（執筆·AI 協作 L2，非純 Iven 文筆）
  ai-naive        blind_test v1-3 naive_prof 稿（未調校 AI slop）
  ai-real-attempt blind_test v1-3 real 稿（AI 模仿 Iven 風格、Iven 盲測否定）
  slop            eval_set.json slop（通用 AI slop / 企業模板）

輸出：baseline_result.json（同目錄）。純 Python AUROC，無 numpy / matplotlib。

⚠️ 混淆（寫明、不假裝）：各組**話題與文類不同**（忘機=道家哲學長文、drafts=AI商業短貼文）。
   任何分離都可能是話題/文類差異，不等於風格訊號 —— 同 B3.5 陷阱。Stage 1 只做可解釋輔助
   特徵的 baseline 分布，真正的風格判準要 Stage 2 的話題控制實驗才有資格下。
"""
import json
import re
from pathlib import Path

import jieba

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
PW = Path.home() / "Jottacloud/vibe/qoome/personal-wiki"
LEX = json.loads((HERE / "cogproc_lexicon_zh_v0.1.json").read_text(encoding="utf-8"))
CATS = LEX["categories"]

# 多字線索詞進 jieba userdict，確保「因為」「或許」「毫無疑問」切成單一 token
for words in CATS.values():
    for w in words:
        jieba.add_word(w, freq=10000)

CAT_SET = {c: set(ws) for c, ws in CATS.items()}
FM_RE = re.compile(r"^---\n.*?\n---\n", re.S)


def clean(text: str) -> str:
    text = FM_RE.sub("", text)
    text = re.sub(r"```.*?```", "", text, flags=re.S)
    text = re.sub(r"^\s*\|.*$", "", text, flags=re.M)
    text = re.sub(r"!?\[\[.*?\]\]", "", text)
    text = re.sub(r"!?\[.*?\]\(.*?\)", "", text)
    text = re.sub(r"https?://\S+", "", text)
    return text


def cjk_len(text: str) -> int:
    return len(re.findall(r"[一-鿿]", text))


def chunk(text: str, target: int = 800, floor: int = 300):
    """以中文字數切 ~target 字視窗；按段落累積，低於 floor 的尾段併入前段或丟棄。"""
    paras = [p for p in re.split(r"\n{2,}", text) if p.strip()]
    chunks, buf = [], ""
    for p in paras:
        buf += ("\n" + p if buf else p)
        if cjk_len(buf) >= target:
            chunks.append(buf)
            buf = ""
    if cjk_len(buf) >= floor:
        chunks.append(buf)
    elif chunks and buf.strip():
        chunks[-1] += "\n" + buf
    if not chunks and cjk_len(text) >= floor:   # 整篇就比 target 短（drafts）
        chunks = [text]
    return chunks


def score(text: str) -> dict:
    toks = [t for t in jieba.cut(text) if t.strip()]
    n = len(toks) or 1
    counts = {c: sum(1 for t in toks if t in CAT_SET[c]) for c in CAT_SET}
    reasoning = (counts["cause"] + counts["insight"]) / n * 1000
    tent = (counts["tentative"] + 0.5) / (counts["certainty"] + 0.5)
    return {
        "tokens": n, "cjk": cjk_len(text), "counts": counts,
        "reasoning_score": round(reasoning, 2),
        "tentativeness": round(tent, 3),
    }


def auroc(pos, neg):
    """Mann-Whitney U / AUROC，含 tie 校正。pos/neg 為數值 list。"""
    if not pos or not neg:
        return None
    wins = 0.0
    for a in pos:
        for b in neg:
            wins += 1.0 if a > b else (0.5 if a == b else 0.0)
    return round(wins / (len(pos) * len(neg)), 3)


def dist(vals):
    vals = sorted(vals)
    n = len(vals)
    if not n:
        return None
    mean = sum(vals) / n
    med = vals[n // 2] if n % 2 else (vals[n // 2 - 1] + vals[n // 2]) / 2
    return {"n": n, "mean": round(mean, 3), "median": round(med, 3),
            "min": round(vals[0], 3), "max": round(vals[-1], 3)}


def collect():
    groups = {k: [] for k in
              ["pure-Iven", "iven-AI協作", "ai-naive", "ai-real-attempt", "slop"]}

    # pure-Iven（本 repo）
    for p in sorted((REPO / "training_data/tier_a_corpus").glob("*.md")):
        for ch in chunk(clean(p.read_text(encoding="utf-8"))):
            groups["pure-Iven"].append((p.name, ch))

    # iven-AI協作（忘機 Iven-思維 長文）
    # ⚠️ 卷六/卷八 內容被「品牌哲學系統-全文」包含（6-char shingle 驗證），排除避免重複計數；
    #    卷一 措辭與全文不同、保留。
    wj = PW / "works/忘機-未來"
    for fn in ["品牌哲學系統-全文.md", "omo白皮書-v3-敘事完整版.md", "卷一-陰陽應象.md"]:
        f = wj / fn
        if f.exists():
            for ch in chunk(clean(f.read_text(encoding="utf-8"))):
                groups["iven-AI協作"].append((fn, ch))

    # AI drafts（blind_test v1-3）
    for f in ["blind_test_drafts.json", "blind_test_drafts_v2.json",
              "blind_test_drafts_v3.json"]:
        d = json.loads((REPO / f).read_text(encoding="utf-8"))
        for item in d["drafts"]:
            for mode, md in item["modes"].items():
                if mode not in ("real", "naive_prof"):
                    continue   # 排除 v1 的 naive_threads（register 不同，只有 v1 有，保持一致）
                draft = md["draft"] if isinstance(md, dict) else md
                key = "ai-real-attempt" if mode == "real" else "ai-naive"
                groups[key].append((f"{item['topic_id']}/{mode}", draft))

    # slop（eval_set）
    es = json.loads((REPO / "seeds/eval_set.json").read_text(encoding="utf-8"))
    for s in es.get("slop", []):
        groups["slop"].append((s.get("id", "slop"), s["text"]))
    return groups


def main():
    groups = collect()
    per_group = {}
    for g, items in groups.items():
        rows = [{"src": src, **score(txt)} for src, txt in items]
        per_group[g] = {
            "samples": rows,
            "reasoning_dist": dist([r["reasoning_score"] for r in rows]),
            "tentativeness_dist": dist([r["tentativeness"] for r in rows]),
        }

    def feat(g, key):
        return [r[key] for r in per_group[g]["samples"]]

    # AUROC：Iven 來源 (pure+AI協作) 為正，純 AI slop/naive 為負
    iven_r = feat("pure-Iven", "reasoning_score") + feat("iven-AI協作", "reasoning_score")
    ai_r = feat("ai-naive", "reasoning_score") + feat("slop", "reasoning_score")
    iven_t = feat("pure-Iven", "tentativeness") + feat("iven-AI協作", "tentativeness")
    ai_t = feat("ai-naive", "tentativeness") + feat("slop", "tentativeness")

    result = {
        "meta": {
            "stage": "1 — C-LIWC 可解釋特徵 baseline",
            "generated": "2026-10-18",
            "lexicon": "cogproc_lexicon_zh_v0.1（自建，非 C-LIWC；已移除與 slop 重疊的 其實/說穿了）",
            "features": {
                "reasoning_score": "(cause+insight) 命中率 / 1000 token",
                "tentativeness": "(tentative+0.5)/(certainty+0.5)",
            },
            "distortion": "只數封閉類認知線索詞、忽略內容詞 = 鐵律③ 的 distortion",
            "confound_warning": "各組話題/文類/長度不同，分離未必是風格訊號（同 B3.5 陷阱）；"
                                "此為偵測端輔助特徵 baseline，非風格判準。",
            "chunk_target_chars": 800,
        },
        "auroc_iven_vs_ai": {
            "note": "正=Iven來源(pure+AI協作)，負=純AI(naive+slop)。0.5=隨機。",
            "reasoning_score": auroc(iven_r, ai_r),
            "tentativeness": auroc(iven_t, ai_t),
            "n_iven": len(iven_r), "n_ai": len(ai_r),
        },
        "group_distributions": {g: {"reasoning": per_group[g]["reasoning_dist"],
                                    "tentativeness": per_group[g]["tentativeness_dist"]}
                                for g in groups},
        "per_group": per_group,
    }
    (HERE / "baseline_result.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")

    print("== group distributions ==")
    for g in groups:
        rd = per_group[g]["reasoning_dist"]
        td = per_group[g]["tentativeness_dist"]
        print(f"{g:16s} n={rd['n'] if rd else 0:2} "
              f"reasoning μ={rd['mean'] if rd else '-':>6} "
              f"tentativeness μ={td['mean'] if td else '-':>6}")
    print("\n== AUROC (Iven 來源 vs 純 AI) ==")
    print(f"  reasoning_score : {result['auroc_iven_vs_ai']['reasoning_score']}")
    print(f"  tentativeness   : {result['auroc_iven_vs_ai']['tentativeness']}")
    print(f"  (n_iven={len(iven_r)}, n_ai={len(ai_r)})")


if __name__ == "__main__":
    main()
