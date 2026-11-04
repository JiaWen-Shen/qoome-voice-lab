#!/usr/bin/env python3
"""editorial-loop 原型 adapter：CF content.ideation 兩版輸出 + Iven pick → 一條 preference_pair。

證明 Iven 新 CF（platform/ persona_pack）的 ideation 產出，能端到端接進
qoome-iven-voice-spike/training_data/preference_pairs.jsonl 的既有 schema，
逐步側面填 golden-set（不發 15 題問卷）。

- 輸入 ideation JSON 用 CF 真實形狀（見 gateway src/lib/platform/providers.ts
  testIdeationV2 回傳：core_message / angle / claims[]（claim 帶 thinking_ref）…）。
- 輸出 preference_pair 欄位比對 spike 既有行（prompt/chosen/rejected/rationale/
  source/dimensions_scored/confidence/confidence_note）＋新增 thinking_refs（可追溯）。
- 不碰 DB、不碰 staging；離線純轉換。真跑 staging 需 gateway job API＋n8n webhook＋憑證（Iven 環境）。

用法：python3 cf_ideation_to_pair.py topic.json ideation_soul.json ideation_naive.json iven_pick.json
"""
import json
import sys
from pathlib import Path

# spike preference_pairs.jsonl 的欄位（忠於既有行，見 build_pairs.py）
PAIR_KEYS = ["prompt", "chosen", "rejected", "rationale", "source",
             "dimensions_scored", "confidence", "confidence_note"]


def load(p):
    return json.loads(Path(p).read_text(encoding="utf-8"))


def render_blind(ide):
    """展示給 Iven 用：盲化——不帶 thinking_ref、不帶 kind（soul/research 會洩漏哪版是 soul）。
    只留內容決策（切角＋核心＋主張文字）。A/B 的排序由呼叫端隨機（見 build_pair）。"""
    lines = [f"【切角】{ide.get('angle', '')}",
             f"【核心】{ide.get('core_message', '')}"]
    for c in ide.get("claims", []):
        lines.append(f"- {c.get('text', '')}")
    return "\n".join(lines)


def render_full(ide):
    """存檔用：可帶 thinking_ref／kind（供事後追溯），絕不展示給 Iven。"""
    lines = [f"【切角】{ide.get('angle', '')}",
             f"【核心】{ide.get('core_message', '')}"]
    for c in ide.get("claims", []):
        tag = f" ⟨{c['thinking_ref']}⟩" if c.get("thinking_ref") else ""
        lines.append(f"- ({c.get('kind', '?')}) {c.get('text', '')}{tag}")
    return "\n".join(lines)


def thinking_refs(ide):
    return [c["thinking_ref"] for c in ide.get("claims", []) if c.get("thinking_ref")]


def build_pair(topic, ide_soul, ide_naive, pick):
    picked = pick["picked"]  # "soul" | "naive"
    # 存檔用全文（帶 ref）；展示給 Iven 的盲化版見 render_blind（本函式不輸出展示版）
    soul_txt, naive_txt = render_full(ide_soul), render_full(ide_naive)
    chosen, rejected = (soul_txt, naive_txt) if picked == "soul" else (naive_txt, soul_txt)
    synthetic = bool(topic.get("is_synthetic") or pick.get("is_synthetic")
                     or ide_soul.get("is_synthetic") or ide_naive.get("is_synthetic"))
    pair = {
        "prompt": topic["prompt"],
        "chosen": chosen,
        "rejected": rejected,
        "rationale": pick["rationale"],
        "source": pick.get("source", f"cf_job:{topic.get('job_id', 'unknown')}"),
        "dimensions_scored": pick.get("dimensions_scored", []),
        "confidence": pick.get("confidence", "weak"),
        "confidence_note": pick.get("confidence_note", ""),
        # editorial-loop 專用欄位
        "thinking_refs": thinking_refs(ide_soul),
        "picked": picked,
        "capture_trigger": pick.get("trigger", "C"),  # A/B/C，見 training_data README
        "use": pick.get("use", "train"),              # train｜eval 互斥：被拿去調 soul 的不得當驗收題
        "is_synthetic": synthetic,                    # 合成資料不得流進真 preference_pairs.jsonl（鐵則一）
    }
    return pair


def validate(pair):
    missing = [k for k in PAIR_KEYS if k not in pair]
    if missing:
        raise SystemExit(f"❌ 缺 spike 必要欄位：{missing}")
    if pair["picked"] == "soul" and not pair["thinking_refs"]:
        raise SystemExit("❌ 選了 soul 版卻沒有任何 thinking_ref——soul recipe 應帶 grounded ref")
    if pair["use"] not in ("train", "eval"):
        raise SystemExit("❌ use 必須是 train 或 eval（互斥）")
    return True


def main():
    topic, ide_soul, ide_naive, pick = (load(a) for a in sys.argv[1:5])
    pair = build_pair(topic, ide_soul, ide_naive, pick)
    validate(pair)
    if pair["is_synthetic"]:
        sys.stderr.write(
            "⚠️ is_synthetic=true：此 pair 為合成/樣本，"
            "⛔ 不得 append 進真的 preference_pairs.jsonl（鐵則一：不編造）。僅供原型/fixtures。\n")
    print(json.dumps(pair, ensure_ascii=False))


if __name__ == "__main__":
    main()
