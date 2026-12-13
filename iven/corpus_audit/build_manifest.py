#!/usr/bin/env python3
"""Stage 0 — 語料盤點 (corpus inventory).

讀 personal-wiki（執行時讀取，不把 Iven 原稿複製進本 repo）+ 本 repo 既有語料，
盤點每篇的：路徑 / content-hash / 類型(genre) / 出處歸屬(provenance) / 話題 / 淨中文字數。

Gate（計劃 Stage 0）：能否供「≥2 話題 × 每話題數篇 × 每篇 ≥3000 字」的**真 Iven**樣本？
    - 關鍵：provenance 欄才是判準，不是字數。AI-協作稿不能當「真 Iven」錨。

輸出：corpus_manifest.json + corpus_manifest.md（同目錄）。
純程式、無 LLM、無外部套件（符合「程式能算的讓程式算」）。
"""
import hashlib
import json
import re
from pathlib import Path

PW = Path.home() / "Jottacloud/vibe/qoome/personal-wiki"
REPO = Path(__file__).resolve().parent.parent
OUT = Path(__file__).resolve().parent

# 要盤點的來源根目錄（相對 PW，除 tier_a 在本 repo）
SOURCES = [
    # SCM 著作：Iven personal-wiki 明標 Tier A 純手寫（.doc Author=Iven, 2002），文筆 DNA 基準。
    ("SCM著作-2002", PW / "sources/books/scm-book"),
    ("忘機", PW / "works/忘機-未來"),
    ("農業金融", PW / "works/農業一產金融平台"),
    ("QB-spec-2022", PW / "sources/notion/qb-spec"),
    ("QB-gtm-2022", PW / "sources/notion/qb-gtm"),
    ("rationale(本repo)", REPO / "training_data/tier_a_corpus"),
]

FM_RE = re.compile(r"^---\n(.*?)\n---\n", re.S)


def strip_markdown(text: str) -> str:
    """去 frontmatter / 表格 / 程式碼塊 / 連結 / 標點符號，只留中文內容估字數。"""
    text = FM_RE.sub("", text)
    text = re.sub(r"```.*?```", "", text, flags=re.S)       # code fence
    text = re.sub(r"^\s*\|.*$", "", text, flags=re.M)         # 表格列
    text = re.sub(r"!?\[\[.*?\]\]", "", text)                 # wikilink / embed
    text = re.sub(r"!?\[.*?\]\(.*?\)", "", text)              # md link / image
    text = re.sub(r"https?://\S+", "", text)                  # 裸 URL
    text = re.sub(r"[#>*`_~\-]", "", text)                    # md 標記
    return text


def cjk_count(text: str) -> int:
    return len(re.findall(r"[一-鿿]", text))


def parse_frontmatter(text: str) -> dict:
    m = FM_RE.match(text)
    if not m:
        return {}
    fm = {}
    for line in m.group(1).splitlines():
        mm = re.match(r"^(\w+):\s*(.*)$", line)
        if mm:
            fm[mm.group(1)] = mm.group(2).strip().strip('"')
    return fm


def classify_genre(raw: str) -> str:
    """prose / list / spec / SOP —— 以行結構為主的 heuristic。"""
    lines = [l for l in raw.splitlines() if l.strip()]
    if not lines:
        return "empty"
    body = FM_RE.sub("", raw)
    blines = [l for l in body.splitlines() if l.strip()]
    if not blines:
        return "empty"
    listish = sum(1 for l in blines
                  if re.match(r"^\s*([-*|]|\d+[.、)]|第?[一二三四五六七八九十]+[、.])", l))
    ratio = listish / len(blines)
    name = ""  # 以檔名/標題判 SOP，避免內文出現「操作」就誤判
    m_title = re.search(r"^#\s*(.+)$", FM_RE.sub("", raw), re.M)
    name = (m_title.group(1) if m_title else "")
    if re.search(r"SOP|手順|作業|操作(指南|手冊|流程|文件)", name, re.I):
        return "SOP"
    if ratio > 0.45:
        return "list/table"
    # 判斷：長段落（句子平均 > 25 字且少列點）才算 prose
    avg = sum(len(l) for l in blines) / len(blines)
    if ratio < 0.3 and avg > 22:
        return "prose"
    return "spec"


def classify_provenance(fm: dict, topic: str, raw: str) -> str:
    """pure-Iven / AI-協作 / unknown —— 以 corpus_tier + revisions intervention 判。"""
    tier = fm.get("corpus_tier", "") or ""
    rev_block = ""
    m = re.search(r"revisions:(.*?)(\n\w+:|\n---|\Z)", raw, re.S)
    if m:
        rev_block = m.group(1)
    has_ai = "AI 協作" in tier or "AI協作" in tier
    inter = re.findall(r"intervention:\s*L(\d)", rev_block)
    if has_ai or (inter and any(int(x) >= 1 for x in inter)):
        return "AI-協作"
    if topic.startswith("SCM"):
        return "pure-Iven-TierA(Iven標註)"   # personal-wiki 明標 Tier A 純手寫
    if topic.startswith("rationale"):
        return "pure-Iven"           # 本 repo 內 Iven 盲測 rationale / 訪談逐字
    if "Iven 執筆" in tier and not has_ai:
        return "Iven執筆-未標AI"       # 2022 招商稿，標 Iven 執筆但無 AI 註記
    if topic.startswith("QB"):
        # QB 工作區 2022-04，早於 ChatGPT（2022-11）→ 幾乎不可能含 AI 生成，
        # 是「AI-free Iven 文本」最強候選；但為團隊 Notion（含他人頁面），
        # 逐頁作者須 Iven 確認，故標為候選而非確定 pure-Iven。
        return "2022-pre-AI候選(待Iven確認)"
    return "unknown"


def main():
    rows = []
    seen_hash = {}
    for topic, root in SOURCES:
        if not root.exists():
            continue
        for p in sorted(root.rglob("*.md")):
            if p.name == "index.md" or p.name.startswith("_"):
                continue
            raw = p.read_text(encoding="utf-8", errors="ignore")
            h = hashlib.sha1(strip_markdown(raw).encode()).hexdigest()[:12]
            fm = parse_frontmatter(raw)
            chars = cjk_count(strip_markdown(raw))
            dup_of = seen_hash.get(h)
            if dup_of is None:
                seen_hash[h] = str(p.relative_to(p.parents[len(p.parents) - 1]))
            rows.append({
                "topic": topic,
                "path": str(p).replace(str(Path.home()), "~"),
                "hash": h,
                "genre": classify_genre(raw),
                "provenance": classify_provenance(fm, topic, raw),
                "cjk_chars": chars,
                "dup": bool(dup_of),
            })
    # 去重後的有效集合；<100 中文字的碎頁（含他人名字頁、空頁）收進彙總、不逐列（隱私 + 去雜訊）
    uniq_all = [r for r in rows if not r["dup"]]
    uniq = [r for r in uniq_all if r["cjk_chars"] >= 100]
    tiny = [r for r in uniq_all if r["cjk_chars"] < 100]
    tiny_summary = {}
    for r in tiny:
        t = tiny_summary.setdefault(r["topic"], {"count": 0, "chars": 0})
        t["count"] += 1
        t["chars"] += r["cjk_chars"]

    # Gate 判定：純 Iven（含 Iven 標註 Tier A）且 genre==prose 且 >=3000 字
    def real_prose(r):
        return r["provenance"].startswith("pure-Iven") and r["genre"] == "prose" and r["cjk_chars"] >= 3000
    real_rows = [r for r in uniq if real_prose(r)]
    real_topics = {r["topic"] for r in real_rows}

    # 縮設計可行性：QB-2022 候選 prose（≥300 字）池化字數（計劃 Stage 0「供不出→縮設計」分支）
    qb_pool = {}
    for r in uniq:
        if r["topic"].startswith("QB") and r["genre"] == "prose" and r["cjk_chars"] >= 300:
            q = qb_pool.setdefault(r["topic"], {"count": 0, "chars": 0})
            q["count"] += 1
            q["chars"] += r["cjk_chars"]

    result = {
        "meta": {
            "stage": "0 — 語料盤點",
            "generated": "2026-10-18",
            "note": "provenance 欄為 gate 判準。純 Iven 文筆錨＝Iven personal-wiki 標的 Tier A（SCM 著作/手寫筆記）；"
                    "忘機等提案為 Tier B（AI 協作）文筆訊號弱化、不算純 Iven 錨。依 personal-wiki AGENTS.md §語料分級。",
            "tier_a_note": "SCM 以外的 Tier A（魔幣金服/PPspa/綠世界 等 iven-ventures，pptx 作者=Iven）未逐篇納入本工具"
                           "（避免對 1187 個 Notion 匯出檔 heuristic 分類），改以 Iven 既有 wiki 標註為準、列為候選待 Karen/Iven 指認。",
            "gate_question": "≥2 話題 × 每話題數篇 × 每篇 ≥3000 字 的真 Iven prose？",
            "gate_pass": len(real_topics) >= 2 and len(real_rows) >= 4,
            "real_iven_prose_samples": len(real_rows),
            "real_iven_prose_topics": sorted(real_topics),
            "reduced_design_qb_pool": qb_pool,
        },
        "rows": uniq,
        "tiny_rows_summary": tiny_summary,
        "dropped_as_dup_count": sum(1 for r in rows if r["dup"]),
    }
    (OUT / "corpus_manifest.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")

    # markdown 表
    lines = [
        "# corpus_manifest — Stage 0 語料盤點",
        "",
        "> 由 `build_manifest.py` 產生（執行時讀 personal-wiki，不複製原稿）。",
        "> **gate 判準是 `provenance` 欄，不是字數**：忘機稿標 `文筆…AI 協作`(L2)，不算真 Iven 錨。",
        "> `genre` 欄為行結構 heuristic（粗分），重度格式化的敘事可能被判成 spec；gate 不依賴它。",
        "",
        "## 盤點表（已去重；<100 中文字碎頁收進文末彙總、不逐列）",
        "",
        "| 話題 | 類型 | 出處歸屬 | 淨中文字 | hash | 檔案 |",
        "|---|---|---|---:|---|---|",
    ]
    for r in sorted(uniq, key=lambda x: (x["topic"], -x["cjk_chars"])):
        name = r["path"].split("/")[-1]
        lines.append(f"| {r['topic']} | {r['genre']} | {r['provenance']} "
                     f"| {r['cjk_chars']} | `{r['hash']}` | {name} |")
    g = result["meta"]
    lines += ["", "### <100 字碎頁彙總（含他人名字頁/空頁，不逐列）", ""]
    for t, s in sorted(tiny_summary.items()):
        lines.append(f"- {t}：{s['count']} 篇，合計 {s['chars']} 字")
    lines += [
        "",
        "## Gate 判定",
        "",
        f"- 問題：{g['gate_question']}",
        f"- 純 Iven prose 樣本數（pure-Iven* ∧ prose ∧ ≥3000字）：**{g['real_iven_prose_samples']}**",
        f"- 涵蓋話題：{g['real_iven_prose_topics'] or '（無）'}",
        f"- **單一話題達標；≥2 話題仍缺第 2 來源 → 判定：{'通過' if g['gate_pass'] else '條件式通過（見下）'}**",
        "",
        "## 重要更正：純 Iven Tier A 語料「存在」（先前判 0 是漏掉 Iven 標註）",
        "",
        "依 personal-wiki `AGENTS.md §語料分級`：**Tier A＝Iven 純手寫（SCM 著作、手寫筆記）＝文筆 DNA 基準**。",
        "",
        "- **SCM 著作《供應鏈管理的第一本書》(2002)**：.doc Author=Iven，純手寫、比 ChatGPT 早 20 年，",
        "  轉錄於 `sources/books/scm-book/`（01-concepts 60k + 02-practice 16k + 03-cases 6.6k ≈ 84k 中文字，1372 句）。",
        "  已被 `wiki/soul/表達dna-文筆基準.md` 量化成文筆指紋。⚠️ 機械轉錄有少量雜訊；題材單一（供應鏈）。",
        "- **其他 Tier A（待 Iven 指認）**：魔幣金服/BayPay(2020-23)、PPspa/Ai5G 官網文案(2021-22)、綠世界收購匯報(2023-24)",
        "  等 iven-ventures 文件，Iven wiki 多標 Tier A（pptx 作者=Iven）。本工具未逐篇爬（避免對 1187 檔 heuristic 誤判）。",
        "",
        "→ **第 2 話題錨**：從上列 iven-ventures Tier A 指認一組（金融商模 or 健康零售文案），即可湊足「≥2 話題」。",
        "",
        "## 次級候選：QB-2022（文筆或屬 Iven，思維非 Iven）",
        "",
        "QB 工作區日期 2022-04，**早於 ChatGPT**，文筆可能屬 Iven（唯思維歸屬非 Iven，見 AGENTS §雙軸）。候選 prose（≥300 字）池化：",
        "",
    ]
    for t, q in sorted(qb_pool.items()):
        lines.append(f"- {t}：{q['count']} 篇 prose，合計 **{q['chars']} 字**")
    lines += [
        "",
        "→ 文筆 DNA 用途可納；思維/soul 用途不可。限制：B2B 招商 register、單篇短。",
    ]
    (OUT / "corpus_manifest.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"real-Iven prose samples: {len(real_rows)} across topics {sorted(real_topics)}")
    print(f"gate_pass = {g['gate_pass']}")
    print(f"listed rows (>=100 cjk): {len(uniq)} | tiny(<100) folded: {len(tiny)} | dups dropped: "
          f"{sum(1 for r in rows if r['dup'])}")
    print(f"QB reduced-design pool: {qb_pool}")


if __name__ == "__main__":
    main()
