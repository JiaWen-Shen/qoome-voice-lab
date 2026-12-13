# karen/ — Karen 本人風格（抽取後的特徵，不放原文）

## ⛔ 這個資料夾只放「抽取過的規則」

Karen 2026-12-13 的裁定：

> 都用，但只抽取口吻與行文習慣；不可公開我的個人原始語料。
> exemplar_pool 可以用我的原文，只是這份保持 private，只有抽取過的規則可以推上公開的 public。

所以：

| 東西 | 放這裡？ | 住哪 |
|---|---|---|
| 口吻層 `style_pack`（句長、節奏、標點、人稱、連接方式、收尾手法、反轉結構…） | ✅ 可以 | 本資料夾 |
| `exemplar_pool` 的**逐字原文** | ❌ **不行** | Vault，之後由中台寫入 `persona_bundle`（要金鑰，走 GitHub 單） |
| 原始語料（`~/Vaults/JW_cloud/5_Write/`） | ❌ **不行** | 只留 Vault |
| 主題、立場、個人經歷 | ❌ 不抽 | 立論一律走醫美主題 |

## 規則與選篇在哪

Vault：`Qoome-Edge-Console/01-靈魂模組/寫手像人類寫手/維醫寫手/語料使用規則-5_Write_2026-12-13.md`
（79 檔的 E1／E3／E2／E4 分類與逐篇理由；E1 27 篇可逐字進 `exemplar_pool`）

## 機制事實（別誤會這個 repo 的角色）

產線人設包**不從 repo 讀**：中台讀口 `background/sources` 組出 `persona_bundle`
（四段 `thinking`／`identity`／`voice`=`style_pack`／`exemplars`=`exemplar_pool`，見
`qoome-agent-pool/lib/background/persona.ts`）。

→ **編輯這裡改不到產線。** 這裡是設計真相，要生效得另做一條 repo→中台的寫入線（現況沒有）。
