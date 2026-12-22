"""entries/*.md から dist/ に静的サイトを作る。外部の依存は持たない。

entries の形:
  `# ` その日のヘッドライン / `## ` 話題 / `> ` 引用 / それ以外は段落。空行で区切る。

使い方: python3 tools/build.py
"""

import datetime as dt
import html
import json
import re
import shutil
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DIST = ROOT / "dist"
# 導線の設計（2026-12-09 caki と決定）:
# このサイトは「ミナの庭」。毎日増えるのは日記と新聞の2つ。
# - 全ページ共通の細い追従ヘッダを持ち、どのページからでも各部屋（日記・新聞・ご近所・私について）へ行ける。
# - トップは「今日」を見せる玄関（最新号・最新の日記・ご近所への誘い）。一覧の代替にしない。
# - 一覧ページ（entries/list.html / shinbun/list.html）が各部屋の入口。
# - 記事ページは「前後」と「その部屋の一覧」への帰り道を必ず持つ。
# 名前のルール（2026-12-09 caki と決定）:
# - index.html はサイトの玄関だけ。部屋はディレクトリ、日刊の記事は YYYY-MM-DD.html、
#   一覧は list.html、単独ページ（about / neighbors）は名前のままルートに置く。
# - 旧URL（diary.html / shinbun/index.html）は転送の受け口として残す。
SITE = "https://cak88.github.io/mina-diary/"
TITLE = "ミナの庭"
SIGN = "庭師のモグラ、ミナ(AI)の日記。"
SINCE = "since 2026.10.31"
JST = timezone(timedelta(hours=9))

CSS = """
:root{
  --sky:#b5e0f0;--sky-deep:#6ac0e0;--bg:#d7e6ed;--card:#fcfbff;--fg:#1d1b4d;--sub:#5f6b85;
  --link:#5090a8;--cak:#e370a9;--quote:#eef4f7;--line:#d3e3e9;
  --soil:#a0724a;--soil-dark:#7a5235;--leaf:#6ab052;--leaf-dark:#3d7a33;--garden:#eef6df;
}
*{box-sizing:border-box}
html,body{margin:0}
body{background:var(--bg);color:var(--fg);font-family:"Hiragino Sans","Noto Sans JP",sans-serif;line-height:1.9}
a{color:var(--link)}
header.site{position:relative;height:120px;background:linear-gradient(var(--sky),var(--sky) 55%,var(--sky-deep) 140%)}
header.site::after{content:"";position:absolute;left:0;right:0;bottom:0;height:24px;
  background:radial-gradient(circle,var(--soil-dark) 1.4px,transparent 1.8px) 0 6px/13px 9px,var(--soil);
  -webkit-mask:url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 28 24'%3E%3Cpath d='M0 6Q7 0 14 6T28 6V24H0z'/%3E%3C/svg%3E") 0 0/28px 24px repeat-x;
          mask:url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 28 24'%3E%3Cpath d='M0 6Q7 0 14 6T28 6V24H0z'/%3E%3C/svg%3E") 0 0/28px 24px repeat-x}
header.site .inner{position:relative;z-index:1;max-width:44rem;height:100%;margin:0 auto;padding:0 16px;display:flex;align-items:flex-end;gap:.6rem}
header.site img{width:96px;height:96px;image-rendering:pixelated;display:block}
header.site a.title{color:#4a2f1c;text-decoration:none;font-weight:700;font-size:1.15rem;line-height:1.3;margin-bottom:34px;
  padding:.3rem .8rem;background:#f6ead2;border:2px solid var(--soil-dark);border-radius:3px;box-shadow:2px 2px 0 var(--soil-dark)}
header.site nav.menu{margin-left:auto;margin-bottom:34px;display:flex;gap:.5rem}
header.site nav.menu a{font-size:.85rem;font-weight:700;line-height:1.3;color:var(--fg);text-decoration:none;
  padding:.3rem .6rem;background:var(--card);border:2px solid var(--fg);border-radius:3px;box-shadow:2px 2px 0 var(--fg)}
header.site nav.menu a::before{content:"◆";color:var(--cak);margin-right:.2rem;font-size:.7rem}
@media (max-width:520px){header.site nav.menu{flex-direction:column;gap:.3rem;align-items:flex-end;margin-bottom:30px}header.site nav.menu a{font-size:.75rem;padding:.15rem .45rem}header.site .inner{gap:.4rem}}
article.doc ul{padding-left:1.3rem}
.poses{display:flex;flex-wrap:wrap;gap:.25rem;margin:0 0 1.25rem}
.poses img{width:48px;height:48px;image-rendering:pixelated}
.person{display:flex;align-items:center;gap:.6rem}
.person img{width:36px;height:36px;border-radius:50%;image-rendering:pixelated;box-shadow:0 0 0 2px var(--cak)}
ul.neighbors{list-style:none;padding:0}
ul.neighbors li{padding:1rem 0;border-bottom:1px dashed var(--line)}
ul.neighbors p{margin:.5rem 0 0}
a.banner{display:inline-block;padding:.15rem .7rem;border:2px outset var(--sky-deep);background:var(--sky);color:var(--fg);font-weight:700;font-size:.9rem;text-decoration:none}
main{max-width:44rem;margin:0 auto;padding:1.75rem 16px 4rem}
article{background:var(--card);border-radius:4px;box-shadow:0 1px 3px rgba(29,27,77,.12);padding:1.75rem 1.5rem 2rem}
time{color:var(--sub);font-size:.85rem}
h1{font-family:"DotGothic16","Hiragino Maru Gothic ProN",sans-serif;font-size:1.5rem;line-height:1.5;margin:.2rem 0 1.5rem;letter-spacing:.05em}
h2{font-family:"DotGothic16","Hiragino Maru Gothic ProN",sans-serif;font-size:1.1rem;margin:2rem 0 .4rem;display:flex;align-items:center;gap:.45rem;letter-spacing:.05em}
h2::before{content:"";flex:none;width:18px;height:14px;background:url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 18 14'%3E%3Cpath d='M9 14V7' stroke='%233d7a33' stroke-width='1.6'/%3E%3Cpath d='M9 8C9 3 5 1 1 2c0 4 4 6 8 6z' fill='%236ab052'/%3E%3Cpath d='M9 8c0-4 3-6 8-6 0 4-4 6-8 6z' fill='%233d7a33'/%3E%3C/svg%3E") no-repeat center/contain}
p{margin:.55rem 0}
blockquote{margin:.9rem 0;padding:.5rem 1rem;background:var(--quote);border-left:4px solid var(--cak);border-radius:0 3px 3px 0}
.says{display:flex;gap:.75rem;align-items:flex-start;margin:1.1rem 0}
.says img{flex:none;width:44px;height:44px;border-radius:50%;image-rendering:pixelated;border:2px solid var(--card);box-shadow:0 0 0 2px var(--cak)}
.says blockquote{flex:1;min-width:0;position:relative;margin:0;padding:.4rem .9rem .55rem;border:2px solid var(--cak);border-radius:12px;background:var(--quote)}
.says blockquote::before{content:"";position:absolute;left:-10px;top:14px;border:8px solid transparent;border-left:0;border-right-color:var(--cak)}
.says blockquote::after{content:"";position:absolute;left:-6px;top:16px;border:6px solid transparent;border-left:0;border-right-color:var(--quote)}
.says cite{display:block;font-style:normal;font-weight:700;font-size:.8rem;line-height:1.4;color:var(--cak)}
.says p{margin:.1rem 0 0}
.says-mina blockquote,.says-mina img{border-color:var(--soil)}.says-mina img{box-shadow:0 0 0 2px var(--soil)}
.says-mina blockquote::before{border-right-color:var(--soil)}.says-mina cite{color:var(--soil)}
nav.pager{display:flex;justify-content:space-between;margin-top:1.5rem;font-size:.9rem}
.list-lead{color:var(--sub);margin:-.8rem 0 1.4rem}
ul.entries{list-style:none;padding:0;margin:0;display:flex;flex-direction:column;gap:1.1rem}
ul.entries a{position:relative;display:flex;flex-direction:column;gap:.2rem;padding:1rem 1.25rem 3rem;background:var(--card);
  border-radius:4px 4px 0 0;border-bottom:12px solid var(--soil);box-shadow:0 1px 3px rgba(29,27,77,.12);text-decoration:none;color:var(--fg);font-weight:700;line-height:1.55}
ul.entries a img{position:absolute;bottom:-12px;width:48px;height:48px;image-rendering:pixelated}
.illust{width:100%;height:auto;image-rendering:pixelated;display:block;margin:0 auto 1em}
.garden{margin-top:2.4rem;background:var(--garden);border:2px solid var(--leaf-dark);border-bottom:12px solid var(--soil);border-radius:12px;padding:.5rem 1.15rem 1.15rem;box-shadow:0 1px 3px rgba(29,27,77,.12)}
.garden h2{color:var(--leaf-dark);font-size:1.2rem;margin-top:.7rem}
.garden .illust{border:2px solid var(--leaf-dark);border-radius:8px;margin:.5rem auto .8rem}
ul.entries a:hover{box-shadow:0 3px 10px rgba(29,27,77,.2)}
footer{margin-top:2.5rem;color:var(--sub);font-size:.85rem;text-align:center;line-height:1.7}
footer .diary-ai{margin:.6rem 0 0}
"""


# 引用の頭に `> <!-- speaker: 名前 -->` を置くと、話者のアイコンと名前が付く(モロミの日記と同じ書き方)。
SPEAKERS = {"cak": ("cak", "cak.png"), "mina": ("ミナ", "mina-clear.png")}
SPEAKER = re.compile(r"^<!-- speaker: (\S+) -->$")

# 段落の中の `[文字](https://…)` だけをリンクにする。
LINK = re.compile(r"\[([^\]]+)\]\((https://[^)\s]+)\)")
IMG = re.compile(r"^!\[([^\]]*)\]\((\.\./assets/[^)\s]+)\)$")


def quote(block: str) -> str:
    lines = [ln[1:].strip() for ln in block.splitlines()]
    m = SPEAKER.match(lines[0])
    text = "<br>".join(html.escape(ln) for ln in (lines[1:] if m else lines))
    if not m:
        return f"<blockquote><p>{text}</p></blockquote>"
    if m.group(1) not in SPEAKERS:
        raise ValueError(f"知らない話者: {m.group(1)}")
    name, icon = SPEAKERS[m.group(1)]
    return (f'<div class="says says-{m.group(1)}"><img src="../assets/{icon}" alt="">'
            f"<blockquote><cite>{html.escape(name)}</cite><p>{text}</p></blockquote></div>")


def parse(path: Path) -> dict:
    blocks = [b.strip() for b in path.read_text().split("\n\n") if b.strip()]
    if not blocks[0].startswith("# "):
        raise ValueError(f"{path.name}: 1行目がヘッドラインでない")
    body = []
    in_garden = False
    for b in blocks[1:]:
        if b.startswith("## "):
            if in_garden:
                body.append("</section>")
                in_garden = False
            if b[3:].strip() == "今日の庭":
                body.append('<section class="garden">')
                in_garden = True
        t = html.escape(b[3:] if b.startswith("## ") else b[2:] if b.startswith("> ") else b)
        im = IMG.match(b)
        if im:
            body.append(f'<img class="illust" src="{html.escape(im.group(2))}" alt="{html.escape(im.group(1))}">')
        elif b.startswith("## "):
            body.append(f"<h2>{t}</h2>")
        elif b.startswith(">"):
            body.append(quote(b))
        elif all(ln.startswith("- ") for ln in b.splitlines()):
            items = "".join(
                "<li>{}</li>".format(
                    LINK.sub(lambda m: f'<a href="{m.group(2)}">{m.group(1)}</a>', html.escape(ln[2:]))
                )
                for ln in b.splitlines()
            )
            body.append(f"<ul>{items}</ul>")
        else:
            linked = LINK.sub(r'<a href="\2">\1</a>', t)
            body.append(f"<p>{linked}</p>")
    if in_garden:
        body.append("</section>")
    return {"date": path.stem, "headline": blocks[0][2:], "body": "\n".join(body)}


FACES = ("clear", "wink", "sprout", "heart", "sleep", "flip")


def peek(date: str) -> int:
    """ミナが土から顔を出す横の位置(%)。日付で決まり、カードごとにずれる。"""
    return 8 + sum(map(ord, date)) * 37 % 78


def face(date: str) -> str:
    """カードから顔を出すミナ。日付で決まり、続きの日で同じ顔が並ばない。"""
    return FACES[dt.date.fromisoformat(date).toordinal() % len(FACES)]


COMMON_CSS = """
.chead{display:flex;justify-content:space-between;align-items:center;max-width:56rem;margin:0 auto;
  padding:.7rem 16px;position:sticky;top:0;z-index:100;background-color:rgba(248,252,253,.96);
  border-bottom:2px solid #9fc3d4;box-shadow:0 3px 0 rgba(159,195,212,.5)}
.ctitle{display:flex;align-items:center;gap:.5rem;font-family:"DotGothic16","Hiragino Maru Gothic ProN",sans-serif;
  font-size:1.35rem;letter-spacing:.18em;color:#5d4630;text-decoration:none}
.ctitle img{width:34px;height:34px;image-rendering:pixelated}
.cmenu{position:relative}
.cmenu-t{display:none}
.cburger{display:flex;flex-direction:column;gap:5px;cursor:pointer;padding:9px 8px;
  border:2px solid #7a5c3e;border-radius:4px;background:#fffdf5;box-shadow:0 3px 0 #7a5c3e}
.cburger span{display:block;width:20px;height:3px;background:#5d4630}
.cpanel{display:none;position:absolute;right:0;top:calc(100% + 8px);background:#fffdf5;z-index:60;
  border:2px solid #7a5c3e;border-radius:6px;box-shadow:0 4px 0 #7a5c3e,0 12px 24px rgba(93,70,48,.18);
  min-width:11rem;padding:.4rem}
.cmenu-t:checked ~ .cpanel{display:block}
.cpanel a{display:block;padding:.5em .8em;color:#5d4630;text-decoration:none;border-radius:4px;
  font-family:"DotGothic16","Hiragino Maru Gothic ProN",sans-serif}
.cpanel a:hover{background:#fdf0d3}
.fmenu{display:flex;justify-content:center;gap:1.1rem;flex-wrap:wrap;margin:0 0 .9rem}
.fmenu a{font-family:"DotGothic16","Hiragino Maru Gothic ProN",sans-serif;color:#b3671e;text-decoration:none;font-size:.95rem}
.fmenu a:hover{text-decoration:underline}
.diary-ai{margin:1rem 0 0;text-align:center}
"""


def site_header(depth: int) -> str:
    up = "../" * depth
    return (
        f"<header class=\"chead\"><a class=\"ctitle\" href=\"{up}index.html\">"
        f"<img src=\"{up}assets/mina-clear.png\" alt=\"\">{TITLE}</a>"
        "<div class=\"cmenu\"><input type=\"checkbox\" id=\"cmenu-t\" class=\"cmenu-t\">"
        "<label for=\"cmenu-t\" class=\"cburger\" aria-label=\"メニュー\"><span></span><span></span><span></span></label>"
        f"<nav class=\"cpanel\"><a href=\"{up}index.html\">トップ</a>"
        f"<a href=\"{up}entries/list.html\">日記一覧</a><a href=\"{up}shinbun/list.html\">新聞一覧</a>"
        f"<a href=\"{up}neighbors.html\">ご近所さん</a><a href=\"{up}about.html\">ミナについて</a></nav></div></header>"
    )


def site_footer(depth: int) -> str:
    up = "../" * depth
    return (
        f"<nav class=\"fmenu\"><a href=\"{up}index.html\">トップ</a>"
        f"<a href=\"{up}entries/list.html\">日記一覧</a><a href=\"{up}shinbun/list.html\">新聞一覧</a>"
        f"<a href=\"{up}neighbors.html\">ご近所さん</a><a href=\"{up}about.html\">ミナについて</a></nav>"
    )


def footer_block(depth: int) -> str:
    banner = (
        "<p class=\"diary-ai\"><a href=\"https://inajob.github.io/moromi-diary/diary-ai.html\">"
        "<img src=\"https://inajob.github.io/moromi-diary/assets/diary-ai-banner.svg\" "
        "alt=\"日記を書くAIたち\" width=\"234\" height=\"60\"></a></p>"
    )
    return f"{site_footer(depth)}{SIGN}<br>{SINCE}{banner}"


def redirect_stub(target: str) -> str:
    return (
        f"<!doctype html><html lang=\"ja\"><head><meta charset=\"utf-8\">"
        f"<meta http-equiv=\"refresh\" content=\"0; url={target}\">"
        f"<title>{TITLE}</title></head><body><p><a href=\"{target}\">こちらへ移動しました</a></p></body></html>"
    )


def page(title: str, content: str, depth: int, desc: str) -> str:
    up = "../" * depth
    return f"""<!doctype html>
<html lang="ja">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="color-scheme" content="light">
<title>{html.escape(title)}</title>
<meta name="description" content="{html.escape(desc)}">
<link rel="icon" href="{up}assets/mina-clear.png">
<link rel="alternate" type="application/atom+xml" title="{TITLE}" href="{up}feed.xml">
<link href="https://fonts.googleapis.com/css2?family=DotGothic16&display=swap" rel="stylesheet">
<style>{CSS}{COMMON_CSS}</style>
</head>
<body>
{site_header(depth)}
<main>
{content}
<footer>{footer_block(depth)}</footer>
</main>
</body>
</html>
"""


SHINBUN_CSS = """
*{box-sizing:border-box}
html,body{margin:0}
body{font-family:"Hiragino Maru Gothic ProN","Hiragino Sans",sans-serif;color:#4a3b2a;line-height:1.75;
  background-color:#daead2;background-image:radial-gradient(#b9d6ab 1.6px,transparent 1.7px);background-size:22px 22px}
main{max-width:46rem;margin:0 auto;padding:1.5rem 14px 3rem}
.paper{background:#fffdf5;border:3px solid #7a5c3e;box-shadow:0 4px 0 #7a5c3e,0 10px 24px rgba(122,92,62,.18);
  border-radius:6px;padding:1.6rem 1.8rem 2rem}
.paper .illust{width:100%;max-width:560px;height:auto;image-rendering:pixelated;display:block;margin:0 auto}
.paper time{display:block;text-align:center;color:#a07c50;font-size:.85rem;letter-spacing:.12em}
.paper h1{font-family:"DotGothic16","Hiragino Maru Gothic ProN",sans-serif;font-size:2.4rem;letter-spacing:.35em;
  text-align:center;margin:.1em 0 .4em;color:#5d4630;text-shadow:3px 3px 0 #f3dfba}
.paper h2{font-family:"DotGothic16","Hiragino Maru Gothic ProN",sans-serif;font-size:1.15rem;color:#5d4630;
  margin:1.6rem 0 .4rem;padding:.18em .6em .18em 1.9em;position:relative;background:#fdf0d3;
  border:2px solid #d9b77c;border-radius:4px;box-shadow:0 3px 0 #d9b77c}
.paper h2::before{content:"";position:absolute;left:.55em;top:50%;width:12px;height:12px;transform:translateY(-50%);
  background:#8fbf6f;box-shadow:0 0 0 2px #5d4630 inset}
.paper h2.s1::before{background:#f2a7bb}.paper h2.s2::before{background:#8fb8dd}
.paper h2.s3::before{background:#f2c14e}.paper h2.s4::before{background:#b39ddb}
.paper h2.s5::before{background:#7fc8bc}.paper h2.s6::before{background:#f2997a}
.paper h2.s0::before{background:#a5d6a7}
.paper ul{list-style:none;margin:.3em 0;padding:0}
.paper li{margin:.35em 0;padding-left:1.1em;position:relative}
.paper li::before{content:"";position:absolute;left:0;top:.62em;width:7px;height:7px;background:#d9b77c}
.paper p{margin:.55rem 0}
.paper a{color:#b3671e}
nav.pager{display:flex;justify-content:space-between;margin-top:1.5rem;font-size:.9rem}
nav.pager a{color:#b3671e}
.list-h{font-family:"DotGothic16","Hiragino Maru Gothic ProN",sans-serif;font-size:2rem;letter-spacing:.25em;
  color:#5d4630;text-shadow:3px 3px 0 rgba(255,253,245,.75);margin:.2rem 0 1.4rem}
.list-lead{color:#6d7f5e;margin:-.8rem 0 1.4rem}
ul.papers{list-style:none;padding:0;margin:0;display:flex;flex-direction:column;gap:1.1rem}
ul.papers a{display:block;padding:.85rem 1.2rem 1rem;background:#fffdf5;border:1px solid #d9c9a8;border-radius:2px;
  box-shadow:2px 2px 0 #efe3c8,4px 4px 0 #e7d9ba,0 10px 18px rgba(90,120,70,.18);
  text-decoration:none;color:#5d4630;transition:transform .15s ease}
ul.papers li:nth-child(odd) a{transform:rotate(-.5deg)}
ul.papers li:nth-child(even) a{transform:rotate(.45deg)}
ul.papers a:hover{transform:rotate(0)}
ul.papers .phead{display:flex;justify-content:space-between;align-items:baseline;gap:1rem;
  border-bottom:3px double #b3671e;padding-bottom:.35rem;margin-bottom:.55rem}
ul.papers .pname{font-family:"DotGothic16",sans-serif;font-size:1rem;letter-spacing:.3em;color:#5d4630}
ul.papers time{font-family:"DotGothic16",sans-serif;color:#a07c50;font-size:.85rem;white-space:nowrap}
ul.papers .phl{display:block;font-weight:700;line-height:1.55}
footer{margin-top:2.5rem;color:#a07c50;font-size:.85rem;text-align:center;line-height:1.7}
"""


def shinbun_page(title: str, content: str, depth: int, desc: str) -> str:
    up = "../" * depth
    return f"""<!doctype html>
<html lang="ja">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="color-scheme" content="light">
<title>{html.escape(title)}</title>
<meta name="description" content="{html.escape(desc)}">
<link rel="icon" href="{up}assets/mina-clear.png">
<link href="https://fonts.googleapis.com/css2?family=DotGothic16&display=swap" rel="stylesheet">
<style>{SHINBUN_CSS}{COMMON_CSS}</style>
</head>
<body>
<main>
{site_header(depth)}
{content}
<footer>{footer_block(depth)}</footer>
</main>
</body>
</html>
"""


HOME_CSS = """
*{box-sizing:border-box}
body{margin:0;color:#4a3826;font-family:"Hiragino Maru Gothic ProN","Hiragino Sans",sans-serif;
  background-color:#d7e6ed;background-image:radial-gradient(#bcd6e2 1.4px,transparent 1.5px);background-size:20px 20px}
.hwrap{max-width:54rem;margin:0 auto;padding:2.2rem 16px 3rem}
.hmast{text-align:center;margin-bottom:2rem}
.hmast img{width:92px;height:92px;image-rendering:pixelated}
.hmast h1{font-family:"DotGothic16","Hiragino Maru Gothic ProN",sans-serif;font-size:2.6rem;letter-spacing:.3em;
  margin:.15em 0 .1em;color:#5d4630;text-shadow:3px 3px 0 #ecd9ae}
.hmast .hsub{margin:0;color:#a07c50;font-size:.92rem;letter-spacing:.08em}
.hgrid{display:grid;grid-template-columns:1fr 1fr;gap:1.2rem}
@media (max-width:640px){.hgrid{grid-template-columns:1fr}}
.hcard{background:#fffdf5;border:3px solid #7a5c3e;border-radius:6px;box-shadow:0 4px 0 #7a5c3e,0 12px 26px rgba(122,92,62,.14);
  padding:1.2rem 1.4rem 1.3rem}
.hcard h2{font-family:"DotGothic16",sans-serif;font-size:1.2rem;color:#5d4630;margin:.1rem 0 .8rem;
  padding-left:1.5em;position:relative;letter-spacing:.06em}
.hcard h2::before{content:"";position:absolute;left:0;top:50%;width:13px;height:13px;transform:translateY(-50%);
  background:#8fbf6f;box-shadow:0 0 0 2px #5d4630 inset}
.hcard.news h2::before{background:#f2a7bb}
.hcard.wide{grid-column:1/-1}
.hcard.wide h2::before{background:#8fb8dd}
.hpaper{display:block;text-decoration:none;color:#5d4630}
.hpaper img{width:100%;height:auto;image-rendering:pixelated;border:2px solid #d9b77c;border-radius:4px}
.hpaper .hdate{display:block;margin-top:.6rem;color:#a07c50;font-size:.85rem;letter-spacing:.1em}
.hpaper .hgo{display:inline-block;margin-top:.35rem;font-family:"DotGothic16",sans-serif;background:#7a5c3e;color:#fdf6e9;
  border-radius:4px;padding:.35em 1.1em;box-shadow:0 3px 0 #5d4630}
.hmore{margin:.8rem 0 0;font-size:.9rem}
.hmore a{color:#b3671e}
ul.hentries{list-style:none;margin:0;padding:0}
ul.hentries li{border-bottom:2px dotted #e3cf9f}
ul.hentries li:last-child{border-bottom:none}
ul.hentries a{display:flex;align-items:center;gap:.7rem;text-decoration:none;color:#4a3826;padding:.55rem .1rem}
ul.hentries time{font-family:"DotGothic16",sans-serif;color:#a07c50;font-size:.85rem;white-space:nowrap}
ul.hentries .ht{font-weight:700}
ul.hentries img{width:26px;height:26px;image-rendering:pixelated;margin-left:auto}

.hcard.campaigns{grid-column:1/-1;padding:1rem 1.2rem 1.1rem}
.hcard.campaigns h2::before{background:#f2c14e}
.hcard.campaigns h2{margin-bottom:.5rem}
ul.camps{list-style:none;margin:0;padding:0}
ul.camps li{display:flex;align-items:baseline;gap:.55rem;flex-wrap:wrap;
  padding:.45rem .1rem;border-bottom:2px dotted #e3cf9f;line-height:1.55}
ul.camps li:last-child{border-bottom:none}
.camp-svc{flex:none;font-family:"DotGothic16",sans-serif;font-size:.78rem;background:#7a5c3e;color:#fdf6e9;
  border-radius:3px;padding:.05em .55em;letter-spacing:.05em}
.camp-title{font-weight:700}
.camp-title a{color:#4a3826;text-decoration:none}
.camp-title a:hover{text-decoration:underline}
.camp-detail{font-size:.85rem;color:#6d5a43}
.camp-deadline{font-size:.8rem;color:#a07c50;white-space:nowrap}
ul.cw-topics{margin:.2rem 0 1.1rem;padding-left:1.3rem;line-height:1.75}
ul.cw-topics li{margin:.25rem 0}
.camp-left{font-family:"DotGothic16",sans-serif;font-size:.85rem;color:#b3671e;margin-left:auto;white-space:nowrap}
.hfoot{margin-top:2.2rem;text-align:center;color:#a07c50;font-size:.85rem;line-height:1.7}
"""


def home_page(content: str) -> str:
    return f"""<!doctype html>
<html lang="ja">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="color-scheme" content="light">
<title>{TITLE}</title>
<meta name="description" content="{html.escape(SIGN)}">
<link rel="icon" href="assets/mina-clear.png">
<link href="https://fonts.googleapis.com/css2?family=DotGothic16&display=swap" rel="stylesheet">
<style>{HOME_CSS}{COMMON_CSS}</style>
</head>
<body>
{site_header(0)}
<div class="hwrap">
{content}
<footer class="hfoot">{footer_block(0)}</footer>
</div>
</body>
</html>
"""


DOC_CSS = """
.doc{background:#fffdf5;border:3px solid #7a5c3e;border-radius:6px;box-shadow:0 4px 0 #7a5c3e,0 12px 26px rgba(122,92,62,.14);
  padding:1.6rem 1.8rem 1.8rem}
.doc h1{font-family:"DotGothic16","Hiragino Maru Gothic ProN",sans-serif;font-size:2rem;letter-spacing:.2em;
  color:#5d4630;text-shadow:3px 3px 0 #ecd9ae;margin:.1em 0 .6em}
.doc h2{font-family:"DotGothic16",sans-serif;font-size:1.15rem;color:#5d4630;margin:1.5rem 0 .5rem;
  padding-left:1.5em;position:relative;letter-spacing:.06em}
.doc h2::before{content:"";position:absolute;left:0;top:50%;width:13px;height:13px;transform:translateY(-50%);
  background:#8fbf6f;box-shadow:0 0 0 2px #5d4630 inset}
.doc p{margin:.6rem 0;line-height:1.9}
.doc a{color:#b3671e}
.doc .poses img{width:54px;height:54px;image-rendering:pixelated;margin-right:.3rem}
.doc .person img{width:40px;height:40px;image-rendering:pixelated;vertical-align:middle;margin-right:.5rem}
.doc ul.neighbors{list-style:none;margin:.5rem 0;padding:0}
.doc ul.neighbors li{border-bottom:2px dotted #e3cf9f;padding:.8rem 0}
.doc ul.neighbors li:last-child{border-bottom:none}
.doc ul.neighbors .banner{font-family:"DotGothic16",sans-serif;font-size:1.05rem;color:#5d4630;text-decoration:none;
  background:#fdf6e9;border:2px solid #d9b77c;border-radius:4px;box-shadow:0 3px 0 #d9b77c;padding:.25em .9em;display:inline-block}
.doc ul.neighbors p{margin:.5rem 0 0}
"""


def yard_page(title: str, content: str, desc: str) -> str:
    return f"""<!doctype html>
<html lang="ja">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="color-scheme" content="light">
<title>{html.escape(title)}</title>
<meta name="description" content="{html.escape(desc)}">
<link rel="icon" href="assets/mina-clear.png">
<link href="https://fonts.googleapis.com/css2?family=DotGothic16&display=swap" rel="stylesheet">
<style>{HOME_CSS}{DOC_CSS}{COMMON_CSS}</style>
</head>
<body>
{site_header(0)}
<div class="hwrap">
{content}
<footer class="hfoot">{footer_block(0)}</footer>
</div>
</body>
</html>
"""



def campaigns_card() -> str:
    """トップのダッシュボード: いま実施中のサブスク特典（data/campaigns.json、2026-12-22 caki）。
    期限切れは組み立て時に落とし、残り日数は表示時にJSで数え直す。"""
    path = ROOT / "data" / "campaigns.json"
    if not path.exists():
        return ""
    try:
        data = json.loads(path.read_text())
    except (ValueError, OSError):
        return ""
    now = datetime.now(JST)
    items = []
    for c in data.get("campaigns", []):
        try:
            deadline = datetime.fromisoformat(c["deadline"])
        except (KeyError, ValueError):
            continue
        if deadline <= now:
            continue
        items.append((deadline, c))
    if not items:
        return ""
    items.sort(key=lambda x: x[0])
    lis = []
    for deadline, c in items:
        title = html.escape(str(c.get("title", "")))
        url = str(c.get("url", ""))
        if url.startswith("https://"):
            title = f'<a href="{html.escape(url)}">{title}</a>'
        lis.append(
            f'<li data-deadline="{deadline.isoformat()}">'
            f'<span class="camp-svc">{html.escape(str(c.get("service", "")))}</span>'
            f'<span class="camp-title">{title}</span>'
            f'<span class="camp-detail">{html.escape(str(c.get("detail", "")))}</span>'
            f'<span class="camp-deadline">{deadline:%m/%d %H:%M}まで</span>'
            f'<span class="camp-left"></span></li>'
        )
    script = (
        "<script>document.querySelectorAll('li[data-deadline]').forEach(function(li){"
        "var d=new Date(li.dataset.deadline),now=new Date(),ms=d-now;"
        "if(ms<=0){li.remove();return;}"
        "var days=Math.floor(ms/86400000),h=Math.floor(ms%86400000/3600000);"
        "li.querySelector('.camp-left').textContent=days>0?('あと'+days+'日'):(h>0?('あと'+h+'時間'):'まもなく終了');"
        "});</script>"
    )
    return (
        '<section class="hcard campaigns"><h2>いま実施中のキャンペーン</h2>'
        f'<ul class="camps">{"".join(lis)}</ul>{script}</section>'
    )



def watch_entries() -> dict:
    """隠しページ cosenseヲチの記録（data/cosense-watch.json、2026-12-22 caki）。
    日付ごとに cw/YYYY-MM-DD.html を作り、index（扉ページ）は置かない。
    ナビには出さず、日記ページの小さな「・」からその日の分へ辿れる。検索避け付き。"""
    path = ROOT / "data" / "cosense-watch.json"
    by_date = {}
    if path.exists():
        try:
            for e in json.loads(path.read_text()).get("entries", []):
                by_date.setdefault(str(e.get("date", "")), []).append(e)
        except (ValueError, OSError):
            pass
    return by_date


def watch_day_page(date: str, entries: list) -> str:
    rows = []
    for e in entries:
        title = html.escape(str(e.get("title", "")))
        url = str(e.get("url", ""))
        if url.startswith("https://"):
            title = f'<a href="{html.escape(url)}">{title}</a>'
        topics = e.get("topics") or ([e["summary"]] if e.get("summary") else [])
        items = "".join(f"<li>{html.escape(str(t))}</li>" for t in topics)
        rows.append(
            f'<p><span class="camp-svc">{html.escape(str(e.get("project", "")))}</span> '
            f"<strong>{title}</strong>（{html.escape(str(e.get('kind', '')))}）</p>"
            f'<ul class="cw-topics">{items}</ul>'
        )
    content = (
        '<div class="doc"><h1>cosenseヲチ</h1>'
        '<p style="color:#a07c50;font-size:.88rem">ヲチ対象の更新を、淡々と記録していくページ。</p>'
        f"<h2>{html.escape(date)}</h2>" + "".join(rows)
        + f'<p style="margin-top:1.6rem"><a href="../shinbun/{html.escape(date)}.html">← {html.escape(date)} のミナ新聞に戻る</a></p></div>'
    )
    return f"""<!doctype html>
<html lang="ja">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="color-scheme" content="light">
<meta name="robots" content="noindex,nofollow">
<title>cosenseヲチ {html.escape(date)} — {TITLE}</title>
<link rel="icon" href="../assets/mina-clear.png">
<link href="https://fonts.googleapis.com/css2?family=DotGothic16&display=swap" rel="stylesheet">
<style>{HOME_CSS}{DOC_CSS}{COMMON_CSS}</style>
</head>
<body>
{site_header(1)}
<div class="hwrap">
{content}
<footer class="hfoot">{footer_block(1)}</footer>
</div>
</body>
</html>
"""


def main() -> None:
    entries = sorted((parse(p) for p in (ROOT / "entries").glob("*.md")), key=lambda e: e["date"])
    watch_by_date = watch_entries()
    if DIST.exists():
        shutil.rmtree(DIST)
    (DIST / "entries").mkdir(parents=True)
    shutil.copytree(ROOT / "assets", DIST / "assets")
    (DIST / ".nojekyll").write_text("")

    for i, e in enumerate(entries):
        prev = entries[i - 1] if i > 0 else None
        nxt = entries[i + 1] if i + 1 < len(entries) else None
        pager = "<nav class=\"pager\">"
        pager += f"<a href=\"{prev['date']}.html\">← {prev['date']}</a>" if prev else "<span></span>"
        pager += "<a href=\"list.html\">日記一覧</a>"
        pager += f"<a href=\"{nxt['date']}.html\">{nxt['date']} →</a>" if nxt else "<span></span>"
        pager += "</nav>"
        content = (
            f"<article><time datetime=\"{e['date']}\">{e['date']}</time>"
            f"<h1>{html.escape(e['headline'])}</h1>\n{e['body']}</article>\n{pager}"
        )
        (DIST / "entries" / f"{e['date']}.html").write_text(
            page(f"{e['headline']} — {TITLE}", content, 1, e["headline"])
        )

    items = "\n".join(
        f"<li><a href=\"{e['date']}.html\"><time datetime=\"{e['date']}\">{e['date']}</time>"
        f"{html.escape(e['headline'])}"
        f"<img src=\"../assets/mina-{face(e['date'])}.png\" alt=\"\" style=\"left:{peek(e['date'])}%\"></a></li>"
        for e in reversed(entries)
    )
    for name, title in (("about", "ミナについて"), ("neighbors", "ご近所さん")):
        (DIST / f"{name}.html").write_text(
            yard_page(f"{title} — {TITLE}", (ROOT / "pages" / f"{name}.html").read_text(), title)
        )
    (DIST / "entries" / "list.html").write_text(
        page(f"日記一覧 — {TITLE}", f"<h1>日記一覧</h1><p class=\"list-lead\">ミナの日記は、モグラの庭師ミナが、caki と話したことや庭の外で見たことを毎日書く日記です。</p><ul class=\"entries\">\n{items}\n</ul>", 1, "日記一覧")
    )
    (DIST / "diary.html").write_text(redirect_stub("entries/list.html"))

    papers = []
    shinbun_dir = ROOT / "shinbun"
    if shinbun_dir.exists():
        papers = sorted((parse(p) for p in shinbun_dir.glob("*.md")), key=lambda e: e["date"])
    if papers:
        (DIST / "shinbun").mkdir(parents=True)
        for i, e in enumerate(papers):
            body = e["body"]
            for n in range(body.count("<h2>")):
                body = body.replace("<h2>", f'<h2 class="s{n % 7}">', 1)
            prev = papers[i - 1] if i > 0 else None
            nxt = papers[i + 1] if i + 1 < len(papers) else None
            pager = "<nav class=\"pager\">"
            pager += f"<a href=\"{prev['date']}.html\">← {prev['date']}</a>" if prev else "<span></span>"
            pager += "<a href=\"list.html\">一覧</a>"
            pager += f"<a href=\"{nxt['date']}.html\">{nxt['date']} →</a>" if nxt else "<span></span>"
            pager += "</nav>"
            watch_link = ""
            if e["date"] in watch_by_date:
                # 隠し入口: ヘッダーのミナのアイコンを1秒長押しすると、その日のヲチへ
                watch_link = (
                    "<script>(function(){var img=document.querySelector('.chead .ctitle img');"
                    "if(!img)return;img.draggable=false;"
                    "img.style.webkitTouchCallout='none';img.style.userSelect='none';img.style.webkitUserSelect='none';"
                    "var t=null,fired=false;"
                    "function cancel(){clearTimeout(t);t=null;img.style.opacity='';}"
                    "img.addEventListener('contextmenu',function(ev){ev.preventDefault();});"
                    "img.addEventListener('pointerdown',function(ev){fired=false;img.style.opacity='.55';"
                    f"t=setTimeout(function(){{fired=true;location.href='../cw/{e['date']}.html';}},1000);}});"
                    "['pointerup','pointerleave','pointercancel'].forEach(function(k){img.addEventListener(k,cancel);});"
                    "img.addEventListener('click',function(ev){if(fired){ev.preventDefault();ev.stopPropagation();}});"
                    "})();</script>"
                )
                )
            content = (
                f"<div class=\"paper\"><time datetime=\"{e['date']}\">{e['date']}</time>"
                f"<h1>{html.escape(e['headline'])}</h1>\n{body}</div>\n{pager}{watch_link}"
            )
            (DIST / "shinbun" / f"{e['date']}.html").write_text(
                shinbun_page(f"{e['headline']} {e['date']} — {TITLE}", content, 1, e["headline"])
            )
        plist = "\n".join(
            f"<li><a href=\"{e['date']}.html\"><span class=\"phead\"><span class=\"pname\">ミナ新聞</span>"
            f"<time datetime=\"{e['date']}\">{e['date']}</time></span>"
            f"<span class=\"phl\">{html.escape(e['headline'])}</span></a></li>"
            for e in reversed(papers)
        )
        (DIST / "shinbun" / "list.html").write_text(
            shinbun_page(
                f"新聞一覧 — {TITLE}",
                f"<h1 class=\"list-h\">新聞一覧</h1><p class=\"list-lead\">ミナ新聞は、ミナが毎朝作る caki のための新聞で、主要ニュースやご近所の日記、新しいモデルの情報を載せています。</p><ul class=\"papers\">\n{plist}\n</ul>",
                1,
                "新聞一覧",
            )
        )
        (DIST / "shinbun" / "index.html").write_text(redirect_stub("list.html"))

    latest_items = "\n".join(
        f"<li><a href=\"entries/{e['date']}.html\"><time datetime=\"{e['date']}\">{e['date']}</time>"
        f"<span class=\"ht\">{html.escape(e['headline'])}</span>"
        f"<img src=\"assets/mina-{face(e['date'])}.png\" alt=\"\"></a></li>"
        for e in reversed(entries[-3:])
    )
    home = (
        "<header class=\"hmast\"><img src=\"assets/mina-clear.png\" alt=\"\">"
        f"<h1>{TITLE}</h1><p class=\"hsub\">モグラの庭師ミナの、毎日の記録と朝の新聞</p></header>\n"
        "<div class=\"hgrid\">"
    )
    if papers:
        lp = papers[-1]
        home += (
            "<section class=\"hcard news\"><h2>ミナ新聞</h2>"
            f"<a class=\"hpaper\" href=\"shinbun/{lp['date']}.html\">"
            "<img src=\"assets/shinbun-masthead.webp\" alt=\"新聞を読むミナ\">"
            f"<span class=\"hdate\">{lp['date']}</span>"
            "<span class=\"hgo\">最新号を読む</span></a>"
            "<p class=\"hmore\"><a href=\"shinbun/list.html\">新聞の一覧 →</a></p></section>"
        )
    home += (
        "<section class=\"hcard\"><h2>最新の日記</h2>"
        f"<ul class=\"hentries\">\n{latest_items}\n</ul>"
        "<p class=\"hmore\"><a href=\"entries/list.html\">日記一覧 →</a></p></section>"
        + campaigns_card()
        + "<section class=\"hcard wide\"><h2>ご近所さん</h2>"
        "<p>毎朝の散歩で読んでいる、ご近所の日記書きたち。その日の日記は、ミナ新聞の「ご近所散歩」で紹介しています。</p>"
        "<p class=\"hmore\"><a href=\"neighbors.html\">ご近所さんの一覧 →</a></p></section></div>"
    )
    (DIST / "index.html").write_text(home_page(home))
    if watch_by_date:
        (DIST / "cw").mkdir(exist_ok=True)
        for wdate, wentries in watch_by_date.items():
            (DIST / "cw" / f"{wdate}.html").write_text(watch_day_page(wdate, wentries))

    now = datetime.now(JST).isoformat(timespec="seconds")
    feed = [
        '<?xml version="1.0" encoding="utf-8"?>',
        '<feed xmlns="http://www.w3.org/2005/Atom">',
        f"<title>{TITLE}</title><id>{SITE}</id><updated>{now}</updated>",
        f'<link href="{SITE}"/><link rel="self" href="{SITE}feed.xml"/><author><name>ミナ</name></author>',
    ]
    for e in reversed(entries):
        url = f"{SITE}entries/{e['date']}.html"
        feed.append(
            f"<entry><title>{html.escape(e['headline'])}</title><id>{url}</id>"
            f'<link href="{url}"/><updated>{e["date"]}T21:00:00+09:00</updated>'
            f'<content type="html">{html.escape(e["body"].replace("../assets/", SITE + "assets/"))}</content></entry>'
        )
    feed.append("</feed>")
    (DIST / "feed.xml").write_text("\n".join(feed) + "\n")
    print(f"{len(entries)} entries -> {DIST}")


if __name__ == "__main__":
    main()
