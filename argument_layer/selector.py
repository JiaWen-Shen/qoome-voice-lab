#!/usr/bin/env python3
"""立論 selector — 「先存再選」的選立論那一步（提案 §4）。

管線（提案 §4）：
    現況： soul →（生成時推立論 centerRefs）→ 寫稿           算完即丟
    改為： soul → 立論庫（可列舉）→ 選 k 條立論 → 選口吻版型 → 寫稿

本檔只做「選 k 條」。三道關卡分工刻意分清楚：

  1. 硬篩（程式·deterministic）：status=="現役"、platform 命中、id 不在 used_ids
     —— usage_log 跨篇去重是純程式邏輯，不需要模型。
  2. **選**（模型）：題目 × 立論的語意相關性，取前 k
     —— 鐵律 #11：語意判定交模型，不用關鍵字／詞表。
  3. **排序**（程式·deterministic）：選中的 k 條再依 evidence_level 強先排
     —— 接 #1428／agent-pool#74。該單明寫「選點不變只改輸出順序」，所以證據強度
        **只決定順序、不決定誰被選**；提案 §4／§5 也沒把證據當 selector。
        （若日後要改成「證據決定誰被選」，那是 v0.2 的明文決策，不是預設。）
        --stub 用 deterministic 假判定（只為讓管線跑得起來，**不是**語意判定，見 JUDGE_STUB）。
        --real 用真 LLM 語意判定。

不碰 production、不讀真 Edge 資料。
"""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path

HERE = Path(__file__).parent
EVIDENCE_RANK = {"strong": 0, "moderate": 1, "weak": 2}


def load(p: str | Path) -> dict:
    return json.loads(Path(p).read_text(encoding="utf-8"))


# ---------------------------------------------------------------- 1. 硬篩
def eligible(library: dict, platform: str, used_ids: set[str]) -> list[dict]:
    """程式級硬篩。候選區（status=="候選"）不出場——比照 soul 的 candidate_pool，回饋先不升（提案 §3）。"""
    return [
        a for a in library["arguments"]
        if a["status"] == "現役"
        and platform in a["platforms"]
        and a["id"] not in used_ids
    ]


# ------------------------------------------------------- 3. 相關性判定（兩種）
def judge_stub(topic: str, candidates: list[dict]) -> dict[str, float]:
    """⚠️ STUB — 不是語意判定。

    deterministic 假分數（topic+id 的 hash），只為證明管線串得起來、名次會變動。
    它**不能**用來證明「挑到的立論真的切題」；那要 --real。
    刻意不用關鍵字比對：關鍵字比對會假裝自己是語意判定，反而掩蓋鐵律 #11 的要求。
    """
    out = {}
    for a in candidates:
        h = hashlib.sha256(f"{topic}|{a['id']}".encode("utf-8")).hexdigest()
        out[a["id"]] = int(h[:8], 16) / 0xFFFFFFFF
    return out


def judge_file(topic: str, candidates: list[dict], path: str) -> dict[str, float]:
    """真語意判定，但分數來自已存檔的模型評分（judges/*.json），不打 API、不需金鑰。
    用途：在拿不到 API key 的環境下仍能驗「挑到的立論真的切題嗎」，且結果可重跑覆核。
    檔裡缺某個 id 就丟錯——不靜默補 0，免得把「沒評到」當成「不相關」。
    """
    import json, pathlib
    d = json.loads(pathlib.Path(path).read_text(encoding="utf-8"))
    table = d["scores"].get(topic)
    if table is None:
        raise SystemExit(f"judge 檔沒有這個題目的評分：{topic}")
    missing = [a["id"] for a in candidates if a["id"] not in table]
    if missing:
        raise SystemExit(f"judge 檔缺這些候選的評分：{missing}（題目：{topic}）")
    return {a["id"]: float(table[a["id"]]) for a in candidates}


def judge_real(topic: str, candidates: list[dict], model: str = "claude-sonnet-5-5") -> dict[str, float]:
    """真語意判定：把題目與候選立論交給模型評相關性（鐵律 #11）。需要 ANTHROPIC_API_KEY（花 Karen 的額度）。"""
    import anthropic  # 延後 import：--stub 不需要這個依賴

    client = anthropic.Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"])
    listing = "\n".join(f"{a['id']}: {a['claim']}" for a in candidates)
    prompt = (
        "你在為一篇貼文挑「立論角度」。下面是題目與可用的立論清單。\n"
        "請依「這條立論拿來寫這個題目有多切題」給每條 0–1 分，只輸出 JSON 物件 {id: 分數}，不要其他字。\n"
        f"\n題目：{topic}\n\n立論清單：\n{listing}\n"
    )
    resp = client.messages.create(
        model=model, max_tokens=512,
        messages=[{"role": "user", "content": prompt}],
    )
    text = "".join(b.text for b in resp.content if getattr(b, "type", "") == "text").strip()
    text = text[text.find("{"): text.rfind("}") + 1]
    scored = json.loads(text)
    return {a["id"]: float(scored.get(a["id"], 0.0)) for a in candidates}


# ---------------------------------------------------------------- 選 k 條
def select(
    library: dict, topic: str, platform: str, k: int = 2,
    used_ids: set[str] | None = None, real: bool = False, model: str = "claude-sonnet-5-5",
    judge_path: str | None = None,
) -> dict:
    used_ids = used_ids or set()
    cands = eligible(library, platform, used_ids)
    if not cands:
        return {"picked": [], "judge": "none", "exhausted": True, "pool_size": 0}

    if judge_path:
        scores = judge_file(topic, cands, judge_path)
    elif real:
        scores = judge_real(topic, cands, model)
    else:
        scores = judge_stub(topic, cands)
    # ① 選：相關性取前 k（id 收尾讓結果 deterministic）
    by_relevance = sorted(cands, key=lambda a: (-scores[a["id"]], a["id"]))
    picked = by_relevance[:k]
    # ② 排序：選中的再依證據強度強先排（#74「選點不變只改輸出順序」）
    picked = sorted(picked, key=lambda a: (EVIDENCE_RANK[a["evidence_level"]], a["id"]))
    return {
        "picked": picked,
        "judge": ("MODEL(存檔評分：" + judge_path + ")") if judge_path else ("real-llm" if real else "STUB(非語意判定)"),
        "exhausted": False,
        "pool_size": len(cands),
        "scores": {a["id"]: round(scores[a["id"]], 4) for a in cands},
    }


# ------------------------------------------------- 注入（提案 §4 的預算約束）
def injection_text(picked: list[dict]) -> str:
    """只注入挑中的 k 條，**不是**把整個立論庫塞進 prompt（提案 §4）。

    這段要**取代** social-writer 現有的 centerRefs，不是加在它旁邊——寫手 prompt 已撞上限
    （#1575，r51-5 實測 min1 0.190082）。verify.py 會把這段的字數跟全庫與 centerRefs 基線比。
    """
    lines = ["【本篇立論】"]
    for a in picked:
        lines.append(f"- {a['id']}（{a['evidence_level']}）：{a['claim']}")
    return "\n".join(lines)


if __name__ == "__main__":
    import argparse

    ap = argparse.ArgumentParser()
    ap.add_argument("--topic", default="要不要現在就導入 AI 工具")
    ap.add_argument("--platform", default="threads")
    ap.add_argument("-k", type=int, default=2)
    ap.add_argument("--real", action="store_true", help="用真 LLM 語意判定（需 ANTHROPIC_API_KEY，會花額度）")
    ap.add_argument("--judge-file", help="改用已存檔的模型語意評分（judges/*.json）：真語意判定、不打 API、可重跑覆核")
    ap.add_argument("--library", default=str(HERE / "fixtures/library.synthetic.json"))
    args = ap.parse_args()

    r = select(load(args.library), args.topic, args.platform, args.k, real=args.real)
    print(f"judge={r['judge']}  pool={r['pool_size']}")
    print(injection_text(r["picked"]))
