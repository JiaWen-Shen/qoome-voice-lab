# editorial-loop 原型（CF ideation → preference_pair）

證明 Iven 新 CF（gateway `platform/` persona_pack）的 `content.ideation` 兩版產出
（soul recipe `test-ext-ideation` vs naive recipe `test-ideation-v2`）＋ Iven 一次 pick，
能端到端接進 `qoome-iven-voice-spike/training_data/preference_pairs.jsonl` 既有 schema，
逐步側面填 golden-set（不發 15 題問卷）。對應 Vault note 41 §7。

## 跑
```
python3 cf_ideation_to_pair.py fixtures/topic.json fixtures/ideation_soul.json fixtures/ideation_naive.json fixtures/iven_pick.json
```

## 已驗
- 輸出含 spike 全部 8 必要欄位 ＋ 3 新欄位（thinking_refs / picked / capture_trigger），不破壞既有 consumer。
- append 進 preference_pairs.jsonl 副本後全檔仍合法 JSONL。
- soul 版 pick 必帶 grounded thinking_ref（否則 adapter 報錯）。

## 邊界（未做／需 Iven）
- 樣本 ideation 是 CF 真實輸出**形狀**，非 staging 真跑（真跑需 gateway job API＋n8n webhook＋憑證＝Iven 環境）。
- iven_pick.json 是樣本，非 Iven 第一手作答。
- thinking_ref（v1#/thinking_fingerprints/N）待 wiki/soul → soul-v1.json 編譯後才有真實對應。
- 真內容供編輯台選：待 Iven CF 片 2（#48）把真 provider＋soul recipe 綁進 capability slot。
