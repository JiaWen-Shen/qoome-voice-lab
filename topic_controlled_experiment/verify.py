#!/usr/bin/env python3
"""Stage 2（縮版）— 字元層 distortion + Delta + Impostors 作者驗證。

計劃 43-Plan Stage 2。本輪只跑**方法驗證 + 正對照**（不含 AI 模仿稿，待外送帳號確認）：
  目標作者 = Iven（SCM 著作 2002, Tier A 純手寫）
  impostor 背景 = 范冰《增長黑客》（范冰 native 中文作者，s2twp 簡→繁）
  （Al Ries 定位/22律 為次要 impostor，translationese，另報）

⚠️ 結果意義的邊界（務必連同數字一起讀）：
  - SCM 是 **2002** 錨，`表達dna-文筆基準` 記錄文筆已大幅演化（句長 70→42-59、猶疑 1.52→≤0.72）。
    → 正向結果只證明「繁中、話題控制下的作者驗證**方法**可行」，**不是** present-self gate，
      不可對現役草稿打分、不可進 style_pack。
  - 跨作者（Iven vs 范冰）話題也不同（供應鏈 vs 成長駭客）；用**字元層 top-k distortion**
    （中文高頻字以 的/是/了/在 等功能字為主）壓話題。殘留話題洩漏仍可能，故**正對照**
    （范冰 當 known、SCM 當 impostor 反向再跑一次）是判 pipeline 有沒有鑑別力的關卡：
    若連 held-out 都驗不出來，任何 Iven 數字都是雜訊。

方法：
  distortion  只保留語料池 top-k 高頻字元，其餘 mask（Stamatatos 2018 char distortion）。
  features    每 chunk 的 top-k 字元相對頻率向量。
  Delta       Burrows's Delta（對池化語料 z-score 後的 Manhattan 距離）。
  impostors   Koppel-Winter GI：隨機抽特徵子集多輪，算 target chunk 與 known 比 impostor 更近的比例。
  AUROC       target held-out（正例）vs impostor chunks（負例）的排序分離。

純 Python、無 numpy/R。語料執行時讀 personal-wiki，**不輸出任何原文**（只存特徵/分數）。
"""
import json
import random
import re
from pathlib import Path

random.seed(42)
PW = Path.home() / "Jottacloud/vibe/qoome/personal-wiki"
HERE = Path(__file__).resolve().parent
SCM = PW / "sources/books/scm-book"
FANBING = PW / "sources/books/zengzhang-heike/ch-08.md"
ALRIES = PW / "sources/books/dingwei/full-text.md"

CHUNK = 1000      # CJK 字/chunk
TOPK = 200        # distortion 保留的高頻字元數
N_ITER = 200      # impostors 迭代
FEAT_FRAC = 0.5   # 每輪抽的特徵比例

try:
    from opencc import OpenCC
    _s2tw = OpenCC("s2twp").convert
except Exception:
    _s2tw = lambda x: x   # noqa: E731


def cjk_only(text: str) -> str:
    """去 frontmatter/標點/空白/拉丁，只留 CJK —— 同時中和 2002 標點與 OCR 雜訊。"""
    text = re.sub(r"^---\n.*?\n---\n", "", text, flags=re.S)
    return "".join(re.findall(r"[一-鿿]", text))


def chunks(text: str, size: int = CHUNK):
    return [text[i:i + size] for i in range(0, len(text), size) if len(text[i:i + size]) >= size * 0.6]


def load_scm():
    known = cjk_only((SCM / "01-concepts.md").read_text(encoding="utf-8"))
    test = cjk_only((SCM / "02-practice.md").read_text(encoding="utf-8")) + \
        cjk_only((SCM / "03-industry-cases.md").read_text(encoding="utf-8"))
    return chunks(known), chunks(test)


def load_other(path, convert=True):
    raw = cjk_only(path.read_text(encoding="utf-8"))
    if convert:
        raw = cjk_only(_s2tw(raw))
    cs = chunks(raw)
    half = len(cs) // 2
    return cs[:half], cs[half:]


def top_chars(texts, k=TOPK):
    freq = {}
    for t in texts:
        for ch in t:
            freq[ch] = freq.get(ch, 0) + 1
    return [c for c, _ in sorted(freq.items(), key=lambda x: -x[1])[:k]]


def vec(text, feats):
    n = len(text) or 1
    c = {f: 0 for f in feats}
    for ch in text:
        if ch in c:
            c[ch] += 1
    return [c[f] / n for f in feats]


def zstats(vectors):
    m = len(vectors[0])
    mean = [sum(v[i] for v in vectors) / len(vectors) for i in range(m)]
    sd = []
    for i in range(m):
        var = sum((v[i] - mean[i]) ** 2 for v in vectors) / len(vectors)
        sd.append((var ** 0.5) or 1e-9)
    return mean, sd


def z(v, mean, sd):
    return [(v[i] - mean[i]) / sd[i] for i in range(len(v))]


def delta(a, b):
    return sum(abs(a[i] - b[i]) for i in range(len(a))) / len(a)


def auroc(pos, neg):
    if not pos or not neg:
        return None
    w = sum((1.0 if a > b else 0.5 if a == b else 0.0) for a in pos for b in neg)
    return round(w / (len(pos) * len(neg)), 3)


def impostors(target_known_z, test_z, impostor_z, n_iter=N_ITER, frac=FEAT_FRAC):
    """GI score：多輪隨機特徵子集，test 與 target-centroid 比與各 impostor 更近的比例平均。"""
    m = len(test_z)
    dim = len(target_known_z)
    wins = 0.0
    for _ in range(n_iter):
        idx = random.sample(range(dim), max(1, int(dim * frac)))
        def sub(v):
            return [v[i] for i in idx]
        dt = delta(sub(test_z), sub(target_known_z))
        di = min(delta(sub(test_z), sub(iz)) for iz in impostor_z)
        wins += 1.0 if dt < di else 0.0
    _ = m
    return wins / n_iter


def run_case(name, target_known, target_test, impostor_chunks):
    """target held-out vs impostor，回傳 AUROC（Delta-based）+ impostors 平均 GI。"""
    pool = target_known + target_test + impostor_chunks
    feats = top_chars(pool, TOPK)
    kv = [vec(t, feats) for t in target_known]
    mean, sd = zstats([vec(t, feats) for t in pool])
    kz = [z(v, mean, sd) for v in kv]
    centroid = [sum(v[i] for v in kz) / len(kz) for i in range(len(kz[0]))]
    tz = [z(vec(t, feats), mean, sd) for t in target_test]
    iz = [z(vec(t, feats), mean, sd) for t in impostor_chunks]
    # Delta：分數 = -(到 target centroid 的距離)，越大越像 target
    pos = [-delta(v, centroid) for v in tz]
    neg = [-delta(v, centroid) for v in iz]
    au = auroc(pos, neg)
    # Impostors GI：target-test 應高、impostor 應低
    gi_target = [impostors(centroid, v, iz) for v in tz]
    gi_impostor = [impostors(centroid, v, [z(c, mean, sd) for c in
                   [vec(t, feats) for t in target_known]]) for v in iz]
    return {
        "case": name,
        "n_known": len(target_known), "n_test": len(target_test),
        "n_impostor": len(impostor_chunks),
        "delta_auroc_test_vs_impostor": au,
        "impostors_gi_target_test_mean": round(sum(gi_target) / len(gi_target), 3),
        "impostors_gi_impostor_mean": round(sum(gi_impostor) / len(gi_impostor), 3),
    }


def main():
    scm_known, scm_test = load_scm()
    fb_known, fb_test = load_other(FANBING, convert=True)
    results = {"meta": {
        "stage": "2（縮版，方法驗證，無 AI 模仿稿）",
        "generated": "2026-10-18",
        "chunk_cjk": CHUNK, "topk_chars": TOPK, "impostor_iters": N_ITER,
        "anchor": "SCM 著作 2002 Tier A（Iven 純手寫）",
        "impostor_primary": "范冰《增長黑客》s2twp 簡→繁",
        "boundary": "2002 錨＋單話題＋impostor 池薄；只驗方法，非 present-self gate，不進 style_pack。",
    }}
    # 簡→繁 轉換驗證：范冰 top 字元不得含簡體殘留
    fb_all = top_chars(fb_known + fb_test, 100)
    simp = [c for c in "这们说为会来过还单实现红" if c in fb_all]
    results["meta"]["s2tw_leftover_simp_in_top100"] = simp

    # 主：target=Iven(SCM)，impostor=范冰
    results["iven_vs_fanbing"] = run_case("Iven(SCM) held-out vs 范冰", scm_known, scm_test, fb_known + fb_test)
    # 正對照：target=范冰，impostor=SCM —— pipeline 鑑別力關卡
    results["control_fanbing_vs_scm"] = run_case("范冰 held-out vs SCM", fb_known, fb_test, scm_known + scm_test)

    (HERE / "result_method_validation.json").write_text(
        json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(results, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
