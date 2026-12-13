#!/usr/bin/env python3
"""驗收腳本。對照執行版本 §0.6「驗收(同作者連 5 篇立論不重複)」＋提案 §4 的預算約束。

誠實邊界（stub 跑出來的綠燈只代表這些）：
  V1 id 層跨篇不重複           ← 證得到（程式邏輯）
  V2 注入只帶挑中的 k 條       ← 證得到
  V3 注入字數沒超過現況基線    ← 證得到（算得出來的字數）
  V4 庫規模＝不重複的硬天花板  ← 證得到（邊界行為）
  V5 語意層不重複（兩條不同 id 其實在講同一件事）← stub 證不到；用 --judge-file／--real 才驗得到
    （POOL-03 的驗收就是用 LLM 語意判三層，見 Vault POOL-03-根因定稿）
  ✗ 寫出來像不像本人 ← 不在本 POC；走本 repo 既有 blind_test／style_distance

用法：python3 verify.py [results/run.json]
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).parent


def centerrefs_baseline_chars(soul: dict) -> tuple[int, str]:
    """照 agent-pool lib/soul.ts:29 `centerRefs` 的現況公式算基線字數。

    現況 social-writer 把它渲染成「## 你的中心思想」那段：refs.map(r => `${r.ref}：${r.label}`).join('\\n')
    （agents/social-writer/tools/index.ts:957 附近）。label＝`name：pattern.slice(0,80)`。
    本 POC 的合成 soul 用 id/text，對應 ref/label，取同樣的 80 字上限。
    """
    lines = []
    for f in soul.get("thinking_fingerprints", []):
        lines.append(f"{f['id']}：{f['text'][:80]}")      # 真實為 `${f.name}：${f.pattern.slice(0,80)}`
    for k, v in (soul.get("soul_layers") or {}).items():
        lines.append(f"{k}：{v.get('label', k)}")
    # ⚠️ 真 centerRefs **不含 stances**（只有 thinking_fingerprints ＋ soul_layers），這裡照它。
    text = "\n".join(lines)
    return len(text), text


def main(path: str) -> int:
    run = json.loads(Path(path).read_text(encoding="utf-8"))
    lib = run["library_after"]
    soul = json.loads((HERE / "fixtures/soul.synthetic.json").read_text(encoding="utf-8"))
    posts = [p for p in run["posts"] if not p.get("exhausted")]
    cfg = run["config"]
    fails = []

    # --- V1 跨篇不重複
    all_ids = [i for p in posts for i in p["picked_ids"]]
    dupes = {i for i in all_ids if all_ids.count(i) > 1}
    v1 = not dupes
    if not v1:
        fails.append(f"V1 跨篇重複：{sorted(dupes)}")

    # --- V2 注入只帶挑中的（其他條目的 claim 不得出現）
    v2 = True
    for p in posts:
        for a in lib["arguments"]:
            if a["id"] not in p["picked_ids"] and a["claim"] in p["injection"]:
                v2 = False
                fails.append(f"V2 {p['post_id']} 注入帶到沒挑中的 {a['id']}")

    # --- V3 預算：注入 vs 全庫 vs centerRefs 現況基線
    full_lib_chars = len(json.dumps(lib["arguments"], ensure_ascii=False))
    base_chars, _ = centerrefs_baseline_chars(soul)
    max_inj = max(p["injection_chars"] for p in posts)
    v3 = max_inj <= base_chars
    if not v3:
        fails.append(f"V3 注入 {max_inj} 字 > centerRefs 基線 {base_chars} 字——提案 §4 要求取代而非加總")

    # --- V4 枯竭邊界
    live = [a for a in lib["arguments"] if a["status"] == "現役" and cfg["platform"] in a["platforms"]]
    need = cfg["n"] * cfg["k"]
    v4 = len(posts) == min(cfg["n"], len(live) // cfg["k"])

    print(f"資料：{path}")
    print(f"設定：n={cfg['n']} k={cfg['k']} platform={cfg['platform']} judge={cfg['judge']}")
    print(f"實際跑完 {len(posts)} 篇，用掉立論 {all_ids}")
    print()
    print(f"{'✅' if v1 else '❌'} V1 同作者連 {len(posts)} 篇立論不重複（id 層）")
    print(f"{'✅' if v2 else '❌'} V2 注入只帶挑中的 {cfg['k']} 條，沒把整庫塞進 prompt")
    print(f"{'✅' if v3 else '❌'} V3 注入最大 {max_inj} 字｜全庫 {full_lib_chars} 字｜centerRefs 現況基線 {base_chars} 字（合成 soul 規模）"
          f"（取代基線後淨省 {base_chars - max_inj} 字）")
    fits = len(live) // cfg["k"]
    print(f"{'✅' if v4 else '⚠️'} V4 庫規模天花板：{cfg['platform']} 可用現役 {len(live)} 條、本輪需 {need} 條"
          f" → {'撐得住' if len(live) >= need else f'只排得下 {fits} 篇，之後要補庫'}")
    print()
    # ---- V5 語意層不重複：id 不同但在講同一件事（stub 沒有語意資訊，驗不到）
    jp = re.search(r"存檔評分：([^)）]+)", cfg["judge"])
    if jp:
        jd = json.loads((HERE / jp.group(1)).read_text(encoding="utf-8"))
        ov = jd.get("semantic_overlap_found", [])
        hits = [o for o in ov if o["pair"][0] in all_ids and o["pair"][1] in all_ids]
        if hits:
            print(f"❌ V5 語意層**有**重複：{len(hits)} 組——id 不同但在講同一件事")
            for o in hits:
                print(f"      {o['pair'][0]}＋{o['pair'][1]}：{o['why']}")
            print("      → V1（id 層）是綠的，但這一輪實際上重複了。去重要做在語意層，不是只比 id")
        else:
            print(f"✅ V5 語意層不重複（比對 judge 檔標出的 {len(ov)} 組近義）")
    else:
        print("➖ V5 語意層不重複：stub 判定沒有語意資訊，驗不到（要 --judge-file 或 --real）")
    print()
    print((

        "✗ 未證（stub 做不到）：語意層不重複（不同 id 講同一件事）、寫出來像不像本人"
        if "STUB" in cfg["judge"] else
        "✗ 未證：寫出來像不像本人（要走 blind_test／style_distance）。"
        "語意層相關性已由模型判定；語意重複見 judge 檔的 semantic_overlap_found"
    ))
    if fails:
        print("\n失敗項：")
        for f in fails:
            print(" -", f)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else str(HERE / "results/run.json")))
