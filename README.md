# AI Workflow Portfolio — 知識庫問答與品質閘門

## 問題
企業文件散落各處，員工找不到答案；直接把文件丟給生成式 AI，
又怕它編造不存在的規定。需要一個「查得到、附來源、查不到就說不知道」的流程。

## 做法（四層）
| 層 | 內容 |
|---|---|
| 資料層 | `sample_docs/*.md` 範例文件（虛構電商規章，可換成自己的公開文件） |
| 檢索層 | TF-IDF + cosine 相似度；英文切詞 + 中文 bigram，中英文皆可查 |
| 規則層 | 信心門檻：分數太低直接拒答並說明原因；回答附引用（檔名＋段落） |
| 品質閘門 | 文件入庫前檢核：標題、段落數、佔位字、疑似金鑰，擋下不合格文件 |

## 怎麼跑（零依賴，Python 3.10+）
```bash
python app.py search "退貨流程是什麼"     # CLI 查詢，輸出 JSON 附引用
python app.py search "量子電腦配方"       # 查不到 → 拒答，不編造
python app.py check sample_docs/returns.md # 品質閘門檢核
python app.py serve --port 8000           # Web UI：http://localhost:8000
python -m unittest discover tests         # 7 個測試
```

## 技術
Python 標準函式庫（http.server、re、math、collections）、TF-IDF 檢索、
規則式防幻覺、unittest。無外部套件，clone 下來就能跑。

## 結果（誠實版）
個人專案驗證：範例文件 3 份、段落級引用、拒答機制與品質閘門皆有測試覆蓋。
尚未接 LLM 生成與向量資料庫——目前是「檢索＋規則」的可靠底座。

## 限制與下一步
- TF-IDF 是關鍵字匹配，同義詞效果有限；下一步接 embedding 向量檢索。
- 回答是引用原文段落；下一步在引用之上接 LLM 摘要，並保留引用與拒答規則。
- 金鑰一律讀環境變數（見 `.env.example`），不寫死在程式碼。
