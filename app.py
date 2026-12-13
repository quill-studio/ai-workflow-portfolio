#!/usr/bin/env python3
"""
AI Workflow Portfolio — 知識庫問答 + 品質閘門（零依賴，Python 3.10+ 標準函式庫）

設計重點（面試可講的四層）：
  資料層   sample_docs/*.md          範例文件（虛構資料，可換成自己的公開文件）
  檢索層   TF-IDF + cosine           中英文皆可（英文詞 + 中文 bigram）
  規則層   信心門檻 + 引用來源        分數太低就拒答，不硬湊答案（防幻覺）
  品質閘門 文件檢核                   標題/段落/佔位字/疑似金鑰，入庫前先擋

用法：
  python app.py search "退貨流程是什麼"
  python app.py check sample_docs/returns.md
  python app.py serve --port 8000     # 開瀏覽器 http://localhost:8000
  python -m unittest discover tests   # 跑測試
"""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
from collections import Counter
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

ROOT = Path(__file__).resolve().parent
DOCS_DIR = ROOT / "sample_docs"
CONFIDENCE_THRESHOLD = 0.08  # 低於此分數拒答；可依文件量調整

SECRET_PATTERNS = [
    re.compile(r"sk-[A-Za-z0-9]{16,}"),
    re.compile(r"(?i)(api[_-]?key|token|secret|password)\s*[:=]\s*\S+"),
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
]
PLACEHOLDERS = ["TODO", "TBD", "待補", "Lorem ipsum", "XXX"]


# ---------- 檢索層 ----------
def tokenize(text: str) -> list[str]:
    """英文/數字切詞 + 中文 bigram，讓中英文文件都能檢索。"""
    text = text.lower()
    tokens = re.findall(r"[a-z0-9]+", text)
    cjk = re.findall(r"[\u4e00-\u9fff]+", text)
    for run in cjk:
        tokens.extend(run[i : i + 2] for i in range(len(run) - 1))
        if len(run) == 1:
            tokens.append(run)
    return tokens


class KnowledgeBase:
    def __init__(self, docs_dir: Path = DOCS_DIR):
        self.docs: list[dict] = []
        for path in sorted(docs_dir.glob("*.md")):
            text = path.read_text(encoding="utf-8")
            title = next(
                (ln.lstrip("# ").strip() for ln in text.splitlines() if ln.startswith("#")),
                path.stem,
            )
            # 以段落為檢索單位，回答才能附精確引用
            for i, para in enumerate(p.strip() for p in text.split("\n\n") if p.strip()):
                if para.startswith("#"):
                    continue
                self.docs.append(
                    {"source": path.name, "title": title, "para": i, "text": para,
                     "tf": Counter(tokenize(para))}
                )
        n = max(len(self.docs), 1)
        df = Counter()
        for d in self.docs:
            df.update(d["tf"].keys())
        self.idf = {t: math.log((n + 1) / (c + 1)) + 1 for t, c in df.items()}

    def _vec(self, tf: Counter) -> dict[str, float]:
        return {t: c * self.idf.get(t, 1.0) for t, c in tf.items()}

    def search(self, query: str, top_k: int = 3) -> dict:
        qvec = self._vec(Counter(tokenize(query)))
        qnorm = math.sqrt(sum(v * v for v in qvec.values())) or 1.0
        scored = []
        for d in self.docs:
            dvec = self._vec(d["tf"])
            dnorm = math.sqrt(sum(v * v for v in dvec.values())) or 1.0
            score = sum(qvec[t] * dvec.get(t, 0.0) for t in qvec) / (qnorm * dnorm)
            if score > 0:
                scored.append((score, d))
        scored.sort(key=lambda x: -x[0])
        hits = [
            {"score": round(s, 4), "source": d["source"], "title": d["title"],
             "paragraph": d["para"], "text": d["text"]}
            for s, d in scored[:top_k]
        ]
        # 規則層：信心不足就拒答，附原因，不編造
        if not hits or hits[0]["score"] < CONFIDENCE_THRESHOLD:
            return {"query": query, "answered": False,
                    "reason": "知識庫中沒有足夠相關的段落，拒絕硬湊答案。",
                    "hits": hits}
        return {"query": query, "answered": True,
                "answer": hits[0]["text"],
                "citation": f"{hits[0]['source']}《{hits[0]['title']}》第 {hits[0]['paragraph']} 段",
                "hits": hits}


# ---------- 品質閘門 ----------
def quality_check(path: Path) -> dict:
    text = path.read_text(encoding="utf-8")
    issues = []
    if not any(ln.startswith("# ") for ln in text.splitlines()):
        issues.append("缺少一級標題（# 標題）")
    if len([p for p in text.split("\n\n") if p.strip()]) < 2:
        issues.append("內容段落少於 2 段，資訊不足")
    for ph in PLACEHOLDERS:
        if ph in text:
            issues.append(f"含佔位字：{ph}")
    for pat in SECRET_PATTERNS:
        if pat.search(text):
            issues.append("疑似含金鑰/密碼，禁止入庫")
            break
    return {"file": path.name, "passed": not issues, "issues": issues}


# ---------- Web UI ----------
PAGE = """<!doctype html><html lang="zh-Hant"><meta charset="utf-8">
<title>知識庫問答 Demo</title>
<style>body{font-family:system-ui;max-width:720px;margin:40px auto;padding:0 16px}
input{width:75%;padding:10px}button{padding:10px 18px}pre{white-space:pre-wrap;
background:#f4f4f4;padding:16px;border-radius:8px}</style>
<h1>知識庫問答 Demo</h1>
<p>檢索範例文件、附引用來源；找不到就拒答，不編造。</p>
<input id=q placeholder="例：退貨流程是什麼"><button onclick=go()>查詢</button>
<pre id=out></pre>
<script>async function go(){const r=await fetch('/api/search?q='+
encodeURIComponent(document.getElementById('q').value));
document.getElementById('out').textContent=JSON.stringify(await r.json(),null,2)}</script>
</html>"""


def serve(port: int) -> None:
    kb = KnowledgeBase()

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):  # noqa: N802
            u = urlparse(self.path)
            if u.path == "/api/search":
                body = json.dumps(
                    kb.search(parse_qs(u.query).get("q", [""])[0]),
                    ensure_ascii=False, indent=2).encode()
                ctype = "application/json; charset=utf-8"
            else:
                body, ctype = PAGE.encode(), "text/html; charset=utf-8"
            self.send_response(200)
            self.send_header("Content-Type", ctype)
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *a):  # 安靜一點
            pass

    print(f"http://localhost:{port}  （Ctrl+C 結束）")
    HTTPServer(("127.0.0.1", port), Handler).serve_forever()


def main() -> int:
    ap = argparse.ArgumentParser(description="知識庫問答 + 品質閘門")
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("search"); s.add_argument("query")
    c = sub.add_parser("check"); c.add_argument("file")
    v = sub.add_parser("serve"); v.add_argument("--port", type=int, default=8000)
    args = ap.parse_args()
    if args.cmd == "search":
        print(json.dumps(KnowledgeBase().search(args.query), ensure_ascii=False, indent=2))
    elif args.cmd == "check":
        result = quality_check(Path(args.file))
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0 if result["passed"] else 1
    else:
        serve(args.port)
    return 0


if __name__ == "__main__":
    sys.exit(main())
