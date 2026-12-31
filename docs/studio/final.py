"""One page with everything as people will see it: the README, the logo, the icon, the card, the site."""

import re
from html import escape
from pathlib import Path

import markdown
from cards import faces
from scene import PAIRS

ROOT = Path(__file__).parents[2]
SITE = "http://localhost:8765"
BADGES = (("pypi", "v0.1.0"), ("Python", "3.10+"), ("downloads", "new"), ("", "Documentation"))

STYLE = """
:root{color-scheme:light dark;--bg:light-dark(#f3f9f6,#071912);--card:light-dark(#fff,#0d2a20);--ink:light-dark(#0b2a20,#e8f5ef);--soft:light-dark(#4b6a5e,#9dbcaf);--line:light-dark(#d5eae0,#1d4a3a)}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);font:400 17px/1.55 "Readex",sans-serif}
main{max-width:1180px;margin:0 auto;padding:48px 24px 96px}
h1{font-size:40px;line-height:1.15;margin:0 0 8px}h1+p{margin:0;color:var(--soft)}
section{margin-top:72px}section>h2{font-size:26px;margin:0 0 4px}section>h2+p{margin:0 0 20px;color:var(--soft);max-width:70ch}
a{color:inherit}figure{margin:0}figcaption{margin-top:8px;font-size:14px;color:var(--soft)}
.pairs{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,480px),1fr));gap:24px}
.pair{all:unset;cursor:pointer;display:flex;flex-direction:column;box-sizing:border-box;padding:14px;border-radius:20px;background:var(--card);box-shadow:inset 0 0 0 1px var(--line)}
.pair:focus-visible{outline:3px solid #14b37a;outline-offset:3px}
.pair[aria-pressed=true]{box-shadow:inset 0 0 0 3px #a3202e}
.pair img{display:block;width:100%;height:auto}.pair img+img{margin-top:4px}
.pair b{display:block;margin-top:12px}.pair b i{font-style:normal;font-weight:400;font-size:13px;color:#fff;background:#a3202e;border-radius:99px;padding:2px 10px;margin-left:8px}
.pair span{font-size:15px;color:var(--soft)}
.bar{display:flex;gap:8px;margin-bottom:12px}.bar button{font:inherit;font-size:15px;padding:6px 16px;border-radius:99px;border:1px solid var(--line);background:var(--card);color:inherit;cursor:pointer}
.bar button[aria-pressed=true]{background:#0b2a20;color:#fff;border-color:#14b37a}
.hub{--b:#fff;--f:#1f2328;--l:#d1d9e0;--c:#f6f8fa;--a:#0969da;background:var(--b);color:var(--f);border:1px solid var(--l);border-radius:12px;overflow:hidden}
.hub.dark{--b:#0d1117;--f:#f0f6fc;--l:#3d444d;--c:#151b23;--a:#4493f8}
.hub>header{padding:12px 20px;border-bottom:1px solid var(--l);font:600 14px system-ui,sans-serif}
.hub article{max-width:900px;margin:0 auto;padding:32px;font:400 16px/1.5 -apple-system,"Segoe UI","Noto Sans",Helvetica,Arial,sans-serif;max-height:860px;overflow:auto}
.hub article>div{text-align:center}.hub article img{max-width:100%;height:auto;vertical-align:middle}
.hub h2{font-size:24px;border-bottom:1px solid var(--l);padding-bottom:8px;margin:24px 0 16px}
.hub a{color:var(--a);text-decoration:none}.hub pre{background:var(--c);padding:16px;border-radius:6px;overflow:auto;font-size:14px;line-height:1.45}
.hub :not(pre)>code{background:var(--c);padding:.2em .4em;border-radius:6px;font-size:85%}
.hub table{border-collapse:collapse}.hub td,.hub th{border:1px solid var(--l);padding:6px 13px}
.badge{display:inline-flex;font:11px/20px Verdana,sans-serif;border-radius:3px;overflow:hidden;color:#fff;background:#14b37a;margin:0 2px}.badge span{padding:0 6px}.badge span:first-child:not(:only-child){background:#0b2a20}
.tiles{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,250px),1fr));gap:20px}
.tile{display:grid;place-items:center;height:210px;padding:28px;border-radius:18px;box-shadow:inset 0 0 0 1px var(--line)}.tile img{max-width:100%;max-height:100%}
.tab{display:inline-flex;align-items:center;gap:8px;background:#fff;color:#202124;font:13px system-ui,sans-serif;padding:9px 16px;border-radius:10px 10px 0 0}
.tabs{width:100%;background:#dee3e8;padding:10px 10px 0;border-radius:10px;overflow:hidden}
.chat{width:100%;background:#fff;color:#111;border-radius:12px;font:15px/1.35 system-ui,sans-serif;padding:10px}.chat div{display:flex;gap:10px;align-items:center;padding:7px}.chat img{width:46px;height:46px;border-radius:50%}.chat span{display:block;color:#707579;font-size:14px}
.sizes{display:flex;align-items:end;gap:16px}
.link{max-width:620px;background:#eeffde;color:#111;border-radius:14px;padding:10px 12px;font:15px/1.4 system-ui,sans-serif}.link a{color:#168acd}
.link blockquote{margin:8px 0 0;padding-left:10px;border-left:3px solid #14b37a}.link b{display:block}.link img{display:block;width:100%;height:auto;border-radius:8px;margin-top:8px}
.frames{display:grid;grid-template-columns:minmax(0,1fr) 300px;gap:24px;align-items:start}
.screen{position:relative;overflow:hidden;border-radius:14px;box-shadow:0 0 0 1px var(--line);background:var(--card);container-type:inline-size;height:560px}
.screen iframe{border:0;width:var(--w);height:calc(560px * var(--w) / var(--v));transform-origin:0 0;position:absolute;inset:0 auto auto 0}
@media(max-width:820px){.frames{grid-template-columns:minmax(0,1fr)}.hub article{padding:16px}}
"""

SCRIPT = """
const pairs=[...document.querySelectorAll('.pair')],top2=document.querySelectorAll('.hub article img');
let count=0;
function start(images){                       // Both pictures begin again in the same moment
  const stamp=++count;
  const loads=[...images].map(image=>{const next=new Image();next.src=image.dataset.src+'?'+stamp;return next.decode().catch(()=>{}).then(()=>next.src)});
  return Promise.all(loads).then(all=>all.forEach((src,i)=>images[i].src=src));
}
function choose(pair){
  pairs.forEach(other=>other.setAttribute('aria-pressed',other===pair));
  pair.querySelectorAll('img').forEach((image,i)=>top2[i].dataset.src=image.dataset.src);
  start([...top2].slice(0,2));
}
pairs.forEach(pair=>{pair.onclick=()=>choose(pair);start(pair.querySelectorAll('img'))});
choose(pairs[0]);
document.querySelectorAll('.bar button').forEach(button=>button.onclick=()=>{
  document.querySelectorAll('.bar button').forEach(other=>other.setAttribute('aria-pressed',other===button));
  document.querySelector('.hub').classList.toggle('dark',button.value==='dark');
});
const fit=()=>document.querySelectorAll('.screen').forEach(screen=>{
  const frame=screen.firstElementChild,width=+frame.dataset.width,scale=screen.clientWidth/width;
  frame.style.cssText=`width:${width}px;height:${560/scale}px;transform:scale(${scale})`;
});
fit();addEventListener('resize',fit);
"""


def readme():
    """The README as GitHub shows it, with the pictures of this page and drawn badges."""
    text = ROOT.joinpath("README.md").read_text(encoding="utf-8")
    head, rest = text.split("</div>", 1)
    links = re.findall(r"\]\((https://[^)\s]+)\)$", head, re.M)
    badges = "".join(
        '<span class="badge">'
        + "".join(f"<span>{part}</span>" for part in badge if part)
        + "</span>"
        for badge in BADGES
    )
    body = markdown.markdown(rest, extensions=["fenced_code", "tables"])
    return (
        f'<div><a href="{escape(links[0])}"><img data-src="banner-0.svg" src="banner-0.svg" alt=""></a>\n'
        f'<a href="{escape(links[1])}"><img data-src="button-0.svg" src="button-0.svg" alt=""></a><p>{badges}</p></div>{body}'
    )


def tile(name, background, caption):
    return (
        f'<figure><div class="tile" style="background:{background}"><img src="assets/brand/{name}" alt=""></div>'
        f"<figcaption>{caption}</figcaption></figure>"
    )


def screen(address, width, caption):
    return (
        f'<figure><div class="screen"><iframe src="{SITE}{address}" data-width="{width}" title="{caption}"></iframe></div>'
        f'<figcaption><a href="{SITE}{address}">{caption}</a></figcaption></figure>'
    )


def final():
    pairs = "".join(
        f'<button class="pair" aria-pressed="{str(not i).lower()}">'
        f'<img data-src="banner-{i}.svg" src="banner-{i}.svg" width="1200" height="360" alt="">'
        f'<img data-src="button-{i}.svg" src="button-{i}.svg" width="1200" height="150" alt="Buy me a cup of Gram">'
        f"<b>{i + 1}. {name}{'<i>My pick</i>' if not i else ''}</b><span>{text}</span></button>"
        for i, (name, text, _, _) in enumerate(PAIRS)
    )
    logos = (
        tile("aiomt-logo.svg", "#fff", "On light")
        + tile("aiomt-logo-dark.svg", "#0b2a20", "On dark")
        + tile("aiomt-logo-on-green.svg", "#14b37a", "On green")
        + tile("aiomt-logo-black.svg", "#ffb02e", "One colour, black")
        + tile("aiomt-logo-white.svg", "#a3202e", "One colour, white")
        + tile("aiomt-mark.svg", "#fff", "The two alone")
    )
    icon = "assets/brand/aiomt-icon.svg"
    use = (
        '<figure><div class="tile" style="background:var(--card)"><div class="sizes">'
        + "".join(
            f'<img src="{icon}" width="{size}" height="{size}" alt="">' for size in (112, 64, 32)
        )
        + "</div></div><figcaption>The icon at 112, 64 and 32 pixels</figcaption></figure>"
        '<figure><div class="tile" style="background:var(--card)"><div class="tabs"><span class="tab"><img src="assets/favicon.svg" width="16" height="16" alt="">aiomt</span></div></div><figcaption>A browser tab, where the hat is left out</figcaption></figure>'
        '<figure><div class="tile" style="background:var(--card)"><div class="chat"><div><img src="assets/brand/aiomt-avatar.png" alt=""><p style="margin:0"><b>aiomt</b><span dir="rtl">صباح الخير!</span></p></div></div></div><figcaption>The avatar in a chat</figcaption></figure>'
    )
    return (
        '<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width">'
        f'<title>aiomt, the final product</title><link rel="icon" href="assets/favicon.svg"><style>{faces()}{STYLE}</style><main>'
        "<h1>aiomt, all of it</h1><p>Everything as people will see it.</p>"
        "<section><h2>The donate button</h2><p>Banner and button are two pictures that play one story together. Click one to see it in the README below.</p>"
        f'<div class="pairs">{pairs}</div></section>'
        "<section><h2>The README</h2><p>As on GitHub. The badges are drawn here, because the package is not on PyPI yet.</p>"
        '<div class="bar"><button value="light" aria-pressed="true">Light</button><button value="dark" aria-pressed="false">Dark</button></div>'
        f'<div class="hub"><header>README.md</header><article>{readme()}</article></div></section>'
        f'<section><h2>The logo</h2><p>The hat is the same on every ground.</p><div class="tiles">{logos}</div></section>'
        f'<section><h2>The icon</h2><p>In the places where it is small.</p><div class="tiles">{use}</div></section>'
        "<section><h2>The card for links</h2><p>B1, the woven seam. It appears when someone shares a link to the docs.</p>"
        '<div class="link"><a href="https://aiomt.pages.dev/">https://aiomt.pages.dev/</a><blockquote><b>aiomt</b>Fast async translation for Python, on your own machine.'
        '<img src="assets/brand/social-card.png" width="1200" height="630" alt="Hello and its Arabic translation, with a woven seam between them"></blockquote></div></section>'
        '<section><h2>The site</h2><p>These are live, you can scroll and click in them.</p><div class="frames">'
        + screen("/", 1280, "Home")
        + screen("/", 390, "Home on a phone")
        + screen("/brand/", 1280, "Brand page")
        + screen("/404.html", 390, "Page not found")
        + f"</div></section></main><script>{SCRIPT}</script></html>"
    )
