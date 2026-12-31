"""One page with all ideas, to choose from. It is not a part of the docs."""

import base64

from banner import banner
from hats import HATS
from ideas import IDEAS, PALETTES, icon, logo, mark

TEXT = {
    "duo": (
        "Two people",
        "The m is two people who speak different languages and understand each other. They look at each other, they hop when they speak, and as an icon they work without the name.",
    ),
    "dot": (
        "The dot",
        "The dot of the i is the paper plane. This is the one on the site now, and it stands still.",
    ),
    "gap": (
        "The space between them",
        "Look between the two people: the empty space is a paper plane that points up. Nothing is added to the logo, so it stays as calm and as small as before, and it still works at 16 pixels.",
    ),
    "fold": (
        "Folded from paper",
        "The two people are the plane. Each one is a wing, and only together they can fly. The strongest icon of all, but they look less like the two people you liked, and less like an m.",
    ),
    "cap-plain": (
        "Cap: plain",
        "One colour, one big plane. The visor points at the one he replies to.",
    ),
    "cap-team": (
        "Cap: his friend's colour",
        "The cap has the colour of the first one, so he wears the language that he answers in. The plane is white, like the one of Telegram.",
    ),
    "cap-two": (
        "Cap: two colours",
        "The same cap with a dark visor. It has more contrast, and the visor stands out from the first head.",
    ),
    "cap-stripes": (
        "Cap: airline",
        "Two stripes in the colours of both people run around the cap, and the plane flies over them.",
    ),
    "cap-tail": (
        "Cap: airliner tail",
        "The back is painted like the tail of a plane, and the plane is at the front, over his eyes.",
    ),
    "cap-patch": (
        "Cap: patch",
        "The plane is on a round patch, like a badge that is sewn on. The strongest hint at Telegram, and close to its real logo.",
    ),
    "cap-giant": (
        "Cap: giant plane",
        "The plane is bigger than the cap and is cut off at its edge. Loud, and more of a pattern than a plane when it is small.",
    ),
    "cap-ribbon": (
        "Cap: ribbon",
        "A bright ribbon goes around the cap, with a smaller plane above it.",
    ),
    "fedora-sadu": (
        "Fedora: Sadu",
        "Deep red, with a woven ribbon and a white plane on the front.",
    ),
    "fedora-badge": (
        "Fedora: badge",
        "The plane is on the front, over a bright ribbon. All colours of the logo are in one hat.",
    ),
    "fedora-feather": (
        "Fedora: feather",
        "The plane is tucked behind the ribbon, where others have a feather. The one with the most wit.",
    ),
    "fedora-green": (
        "Fedora: bright feather",
        "The same hat with the ribbon and the plane in the colour of the first one.",
    ),
    "fedora-stripes": (
        "Fedora: airline",
        "The ribbon has the colours of both people, with the plane as its feather.",
    ),
    "fedora-press": (
        "Fedora: reporter",
        "A press card is stuck in the ribbon, with the plane on it: he brings the news in your language. The plane is small.",
    ),
    "fedora-two": (
        "Fedora: bright brim",
        "The brim and the ribbon are bright and the top is dark, so the hat has a clear edge.",
    ),
    "fedora-team": (
        "Fedora: his friend's colour",
        "The whole hat has the colour of the first one, with a dark ribbon and a white plane.",
    ),
    "fedora-giant": (
        "Fedora: giant plane",
        "The plane covers the whole top of the hat and is cut off at its edge.",
    ),
    "chest": (
        "The shirt",
        "The plane is on the shirt of the second one. It is easy to see, and the outline of the logo stays simple.",
    ),
    "wings": (
        "One wing each",
        "Each of them holds up half of a plane, in their own colour. The halves meet in the middle, like two languages.",
    ),
    "kite": (
        "The kite",
        "The first one holds the plane on a string, so it can not fly away. Playful, but the string is thin in small sizes.",
    ),
    "held": (
        "In their hands",
        "They hold the plane together, like a message that goes from one to the other.",
    ),
    "watch": (
        "They look at it",
        "The plane is the dot of the i and stands still, and both of them look up at it. The icon has no plane.",
    ),
    "parrot": (
        "The parrot",
        "The a is a parrot. It hears a word and says it again in another language. The most cheerful one, and the one that is easiest to turn into stickers.",
    ),
    "coin": (
        "The coin",
        "The o is a coin with a letter on it. Every turn shows another script: Arabic, Chinese, Cyrillic, Latin.",
    ),
    "bubbles": (
        "Two bubbles",
        "The o is two speech bubbles, one in front of the other. Clear at once, but many chat apps look like this.",
    ),
    "swap": (
        "The tile",
        "The a and its Arabic cousin ع share a tile and change places. Close to what people know from translation apps.",
    ),
}


def uri(svg):
    return "data:image/svg+xml;base64," + base64.b64encode(svg.encode()).decode()


def shot(svg, alt, **attributes):
    extra = "".join(f' {name}="{value}"' for name, value in attributes.items())
    return f'<img src="{uri(svg)}" alt="{alt}"{extra}>'


def alone(svg, color):
    return svg.replace("<svg ", f'<svg xmlns="http://www.w3.org/2000/svg" color="{color}" ', 1)


def idea_section(number, idea, p, picked):
    name, text = TEXT[idea]
    app, avatar = icon(idea, p), icon(idea, p, radius=0, room=0.6)
    middle = icon(idea, p, radius=0.24, room=0.84, bold=idea not in HATS)
    small = icon(idea, p, radius=0.24, room=0.84, bold=True)
    pick = '<span class="pick">My pick</span>' if picked else ""
    return f"""<section id="{slug(p)}-{idea}">
<header><h2><span>{number}</span> {name} {pick}</h2><p>{text}</p></header>
<div class="banner">{shot(banner(idea, p), "aiomt, animated", width=1200, height=320)}<button type="button">Play again</button></div>
<div class="row">
<figure class="paper">{shot(alone(logo(idea, p), p["dark"]), "On white")}</figure>
<figure style="background:{p["dark"]}">{shot(alone(logo(idea, dict(p, ground=p["dark"], fly="#fff")), "#fff"), "On dark")}</figure>
<figure class="icons">{shot(app, "App icon", width=84, height=84)}{shot(avatar, "Avatar", width=72, height=72, style="border-radius:50%")}{shot(mark(idea, p), "The picture alone", height=52)}{shot(middle, "32 pixels", width=32, height=32)}{shot(small, "16 pixels", width=16, height=16)}</figure>
</div>
<div class="row two">
<figure class="chat"><div class="message">{shot(avatar, "", width=44, height=44, style="border-radius:50%")}<div><b>aiomt bot</b><span>Good morning! ← صباح الخير!</span></div><time>9:41</time></div>
<div class="message quiet"><i></i><div><b></b><span></span></div></div></figure>
<figure class="tab"><div class="tabs"><div class="active">{shot(small, "", width=16, height=16)} aiomt - Fast translation for Python</div><div><i></i> Another tab</div></div><div class="address"><span>aiomt</span></div></figure>
</div></section>"""


CSS = """
:root{color-scheme:light dark;--bg:light-dark(#f6f7f6,#101413);--card:light-dark(#fff,#1a201e);--ink:light-dark(#14201c,#eef4f1);--muted:light-dark(#5a6a64,#9db0a9);--line:light-dark(#dfe5e2,#2c3532)}
:root[data-theme=light]{color-scheme:light}:root[data-theme=dark]{color-scheme:dark}
*{box-sizing:border-box}[hidden]{display:none!important}
body{margin:0;background:var(--bg);color:var(--ink);font:16px/1.6 "Readex Pro",system-ui,"Segoe UI",sans-serif}
.bar{position:sticky;top:0;z-index:2;display:flex;flex-wrap:wrap;gap:.5rem;align-items:center;padding:.7rem max(1rem,(100% - 75rem)/2);background:var(--bg);border-bottom:1px solid var(--line)}
.bar b{margin-right:auto}
button{font:inherit;font-size:.9rem;padding:.35rem .9rem;border:1px solid var(--line);border-radius:2rem;background:var(--card);color:inherit;cursor:pointer}
button[aria-pressed=true]{background:var(--ink);color:var(--bg)}
button:focus-visible{outline:2px solid currentColor;outline-offset:2px}
.dots{display:inline-flex;gap:3px;margin-right:.45rem;vertical-align:-1px}.dots i{width:11px;height:11px;border-radius:50%}
main{max-width:75rem;margin:auto;padding:1.5rem 1rem 5rem}
.intro{max-width:44rem;color:var(--muted)}
section{margin:3.5rem 0 0;scroll-margin-top:5rem}
h1{font-size:2rem;letter-spacing:-.03em;margin:1rem 0 .3rem}h2{margin:0;font-size:1.5rem;letter-spacing:-.02em}h2>span:first-child{color:var(--muted)}
.pick{margin-left:.5rem;padding:.2rem .7rem;border-radius:2rem;background:#14b37a;color:#06221a;font-size:.85rem;letter-spacing:0;vertical-align:3px}
section header p{max-width:46rem;margin:.3rem 0 1rem;color:var(--muted)}
img{display:block;max-width:100%}.banner{position:relative}.banner img{width:100%;height:auto}
.banner button{position:absolute;right:1rem;bottom:1rem;opacity:0;transition:opacity .15s}.banner:hover button,.banner button:focus-visible{opacity:1}@media(hover:none){.banner button{opacity:1}}
.row{display:grid;grid-template-columns:repeat(3,1fr);gap:1rem;margin-top:1rem}.two{grid-template-columns:1fr 1fr}
figure{display:grid;place-items:center;min-height:9rem;margin:0;padding:1.2rem;border-radius:1rem;background:var(--card)}
.paper{background:#fff}.icons{display:flex;justify-content:space-evenly;align-items:center;gap:.6rem}
.chat,.tab{place-items:normal}.chat{display:block}.message{display:flex;gap:.8rem;align-items:center;padding:.5rem 0}.message>div{flex:1}.message b,.message span{display:block;line-height:1.4}.message span,time{color:var(--muted);font-size:.92rem}
.quiet i{width:44px;height:44px;border-radius:50%;background:var(--line)}.quiet b,.quiet span{height:.7rem;margin:.35rem 0;border-radius:1rem;background:var(--line);width:40%}.quiet span{width:75%}
.tab{display:block;padding:0;overflow:hidden}.tabs{display:flex;gap:.3rem;padding:.6rem .6rem 0;background:var(--line)}.tabs div{display:flex;align-items:center;gap:.5rem;padding:.45rem .9rem;border-radius:.6rem .6rem 0 0;font-size:.8rem;white-space:nowrap;overflow:hidden}.tabs .active{background:var(--card)}.tabs i{width:16px;height:16px;border-radius:4px;background:var(--muted);opacity:.4}
.address{padding:.7rem}.address span{display:block;padding:.3rem 1rem;border-radius:2rem;background:var(--bg);color:var(--muted);font-size:.8rem}
.lineup{display:grid;grid-template-columns:repeat(auto-fit,minmax(15rem,1fr));gap:1rem;margin-top:2rem}.lineup a{display:grid;justify-items:center;align-items:end;gap:.8rem;padding:1.4rem 1rem 1rem;border-radius:1rem;background:#fff;color:#14201c;text-decoration:none;text-align:center;font-size:.95rem}.lineup a:hover{outline:2px solid #14b37a}
@media(max-width:48rem){.row,.two{grid-template-columns:1fr}}
"""

JS = """
const root=document.documentElement;
const show=name=>{for(const b of document.querySelectorAll("[data-palette]"))b.setAttribute("aria-pressed",b.dataset.palette===name);for(const m of document.querySelectorAll("main>div"))m.hidden=m.dataset.name!==name};
document.addEventListener("click",e=>{const b=e.target.closest("button");if(!b)return;
if(b.dataset.palette){const y=scrollY;show(b.dataset.palette);scrollTo(0,y)}
else if(b.id==="theme"){const dark=root.dataset.theme?root.dataset.theme==="dark":matchMedia("(prefers-color-scheme: dark)").matches;root.dataset.theme=dark?"light":"dark"}
else{const i=b.previousElementSibling,n=i.cloneNode();n.src=i.src+"#"+Date.now();i.replaceWith(n)}});
"""


def slug(p):
    """The palettes repeat the ideas, so an address needs both."""
    return p["one"].strip("#")


def lineup(ideas, p):
    """All ideas next to each other, as links to the details."""
    cards = "".join(
        f'<a href="#{slug(p)}-{idea}">{shot(mark(idea, p), "", height=112)}<span>{n} {TEXT[idea][0]}</span></a>'
        for n, idea in enumerate(ideas, 1)
    )
    return f'<nav class="lineup">{cards}</nav>'


def gallery(chosen, palette, ideas=IDEAS, title="Pick a face for aiomt"):
    buttons, bodies = [], []
    for name, p in PALETTES.items():
        first = name == palette
        dots = "".join(f'<i style="background:{p[key]}"></i>' for key in ("one", "two", "dark"))
        buttons.append(
            f'<button type="button" data-palette="{name}" aria-pressed="{str(first).lower()}"><span class="dots">{dots}</span>{name}</button>'
        )
        sections = "".join(
            idea_section(n, idea, p, idea == chosen) for n, idea in enumerate(ideas, 1)
        )
        bodies.append(
            f'<div data-name="{name}"{"" if first else " hidden"}>{lineup(ideas, p)}{sections}</div>'
        )
    return (
        '<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
        f'<title>aiomt logo ideas</title><link rel="icon" href="{uri(icon(chosen, PALETTES[palette], bold=True, room=0.84))}"><style>{CSS}</style>'
        f'<div class="bar"><b>aiomt logo ideas</b>{"".join(buttons)}<button type="button" id="theme">Light or dark</button></div>'
        f'<main><h1>{title}</h1><p class="intro">{len(ideas)} ideas in four palettes. Each one is shown as the animated README banner, '
        "on white and on dark, as icons down to 16 pixels, in a chat and in a browser tab.</p>"
        f"{''.join(bodies)}</main><script>{JS}</script></html>"
    )
