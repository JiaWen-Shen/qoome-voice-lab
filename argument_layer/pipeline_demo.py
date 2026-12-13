#!/usr/bin/env python3
"""先存再選 pipeline demo：soul → 立論庫 → 選 k → 口吻版型 → 稿。

連跑 N 篇（預設 5），每篇把挑中的立論寫進 usage_log，下一篇就不會再挑到它
——這就是「無法標記用過」那個現況問題（提案 §1）被修掉的樣子。

寫手是 deterministic stub：本檔要證的是**選立論這一步會動、且跨篇不重複**，
不是證文章寫得像人。像不像本人要走 blind_test／style_distance（本 repo 既有），
語意層面「兩條不同 id 講同一件事」stub 證不了（見 README 的 L 表）。

用法：
    python3 pipeline_demo.py                  # 5 篇、k=1、threads
    python3 pipeline_demo.py -k 2 -n 5        # 看立論庫枯竭
    python3 pipeline_demo.py --real           # 真 LLM 選立論（花額度）
"""
from __future__ import annotations

import argparse
import json
from datetime import date, timedelta
from pathlib import Path

from selector import injection_text, load, select

HERE = Path(__file__).parent

# 口吻版型：立論選完才選口吻（提案 §4 管線的下一棒）。
# 這裡只放平台層；口吻層 N 切面（重構③）與 B-023 收斂是相鄰案，不在本 POC。
VOICE_TEMPLATES = {
    "threads": "短、先立常識再反轉、不用前指懸念句",
    "longform": "長、讀者會問的格式、結論不放開頭",
}

TOPICS = [
    "要不要現在就導入 AI 工具",
    "導入前該先問什麼",
    "小團隊的導入節奏",
    "導入失敗最常見的原因",
    "怎麼判斷該自己做還是外包",
]


def stub_write(topic: str, injection: str, voice: str, picked: list[dict]) -> str:
    """deterministic 假寫手。只把輸入拼回去，證明注入真的到了寫稿那一步。"""
    ids = "+".join(a["id"] for a in picked)
    return f"[稿·stub] 題目={topic}｜立論={ids}｜口吻={voice}\n{injection}"


def run(library: dict, n: int, k: int, platform: str, real: bool, judge_path: str | None = None) -> dict:
    used: set[str] = set()
    posts = []
    d0 = date(2026, 12, 13)
    for i in range(n):
        topic = TOPICS[i % len(TOPICS)]
        r = select(library, topic, platform, k, used_ids=used, real=real, judge_path=judge_path)
        if r["exhausted"] or len(r["picked"]) < k:
            posts.append({
                "post_id": f"P{i+1}", "date": str(d0 + timedelta(days=i)), "topic": topic,
                "picked_ids": [a["id"] for a in r["picked"]],
                "exhausted": True,
                "note": f"立論庫可用條目不足（可用 {r['pool_size']}、需 {k}）——要補庫（校準產生／A2 回流）才排得下去",
            })
            break
        inj = injection_text(r["picked"])
        for a in r["picked"]:
            used.add(a["id"])
            a.setdefault("usage_log", []).append(
                {"post_id": f"P{i+1}", "date": str(d0 + timedelta(days=i)), "platform": platform}
            )
        posts.append({
            "post_id": f"P{i+1}", "date": str(d0 + timedelta(days=i)), "topic": topic,
            "picked_ids": [a["id"] for a in r["picked"]],
            "judge": r["judge"], "pool_size": r["pool_size"],
            "injection": inj, "injection_chars": len(inj),
            "draft": stub_write(topic, inj, VOICE_TEMPLATES[platform], r["picked"]),
            "exhausted": False,
        })
    return {
        "config": {"n": n, "k": k, "platform": platform,
                   "judge": (f"MODEL(存檔評分：{judge_path})" if judge_path else ("real-llm" if real else "STUB(非語意判定)"))},
        "posts": posts,
        "library_after": library,
    }


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("-n", type=int, default=5, help="連跑幾篇")
    ap.add_argument("-k", type=int, default=1, help="每篇挑幾條立論")
    ap.add_argument("--platform", default="threads", choices=list(VOICE_TEMPLATES))
    ap.add_argument("--real", action="store_true")
    ap.add_argument("--judge-file", help="用存檔的模型語意評分（judges/*.json），不打 API")
    ap.add_argument("--library", default=str(HERE / "fixtures/library.synthetic.json"))
    ap.add_argument("--out", default=str(HERE / "results/run.json"))
    args = ap.parse_args()

    out = run(load(args.library), args.n, args.k, args.platform, args.real, args.judge_file)
    Path(args.out).write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    for p in out["posts"]:
        if p["exhausted"]:
            print(f"{p['post_id']}  ⛔ {p['note']}")
        else:
            print(f"{p['post_id']}  {p['date']}  立論={'+'.join(p['picked_ids'])}  注入 {p['injection_chars']} 字  pool={p['pool_size']}")
    print(f"\n→ {args.out}")
