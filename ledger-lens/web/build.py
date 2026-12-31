"""Build standalone HTML with hash-only inline scripts/styles and no network."""
from pathlib import Path
import base64
import hashlib
import json

root = Path(__file__).resolve().parent
src = root / "src"
demo = {"left": (root / "examples/book.csv").read_text(encoding="utf-8"), "right": (root / "examples/bank.csv").read_text(encoding="utf-8")}
core = (src / "ledger-core.js").read_text(encoding="utf-8")
app = (src / "app.js").read_text(encoding="utf-8").replace("/*__DEMO__*/null", json.dumps(demo, ensure_ascii=True).replace("<", "\\u003c"))
style = (src / "style.css").read_text(encoding="utf-8")
# Bundle the licensed Be Vietnam Pro WOFF font binaries as data URIs at build
# time. No fetch, external font endpoint, or script/style security relaxation.
for weight, name in ((400, "Regular"), (600, "SemiBold"), (700, "Bold")):
    token = f"__BVP_{weight}_BASE64__"
    font_bytes = (src / "fonts" / f"BeVietnamPro-{name}.woff").read_bytes()
    assert font_bytes.startswith(b"wOFF") and style.count(token) == 1
    style = style.replace(token, base64.b64encode(font_bytes).decode("ascii"))
assert "__BVP_" not in style

def sha(text):
    return "'sha256-" + base64.b64encode(hashlib.sha256(text.encode("utf-8")).digest()).decode("ascii") + "'"

policy="; ".join(("default-src 'none'",f"script-src {sha(core)} {sha(app)}",f"style-src {sha(style)}","connect-src 'none'","img-src 'none'","font-src data:","base-uri 'none'","form-action 'none'","object-src 'none'"))
page=(src/"shell.html").read_text(encoding="utf-8").replace("__CSP__",policy).replace("/*__STYLE__*/",style).replace("/*__CORE__*/",core).replace("/*__APP__*/",app)
assert "__CSP__" not in page and "/*__DEMO__*/" not in page
(root/"index.html").write_text(page,encoding="utf-8",newline="\n")
print(f"Built index.html ({len(page.encode('utf-8')):,} bytes)")
