#!/usr/bin/env python3
"""
Fold the whole marketing site into a single self-contained HTML file.

Every page becomes a section in one document, switched by the hash, so
offline/lumera-offline.html on its own is the entire site: no other files, no server, no
folder to keep together. Run after build-site.py:

    python3 build-site.py && python3 build-onefile.py
"""

import base64
import os
import importlib.util as _ilu
_spec = _ilu.spec_from_file_location('build_app', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'build-app.py'))
APPBUILD = _ilu.module_from_spec(_spec)
_spec.loader.exec_module(APPBUILD)
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
# The page content lives in one place, next door, so the single file and the
# multi-file site can never disagree about what the sections say.
import importlib.util as _ilu
_spec = _ilu.spec_from_file_location('lumera_content',
    os.path.join(os.path.dirname(os.path.abspath(__file__)), 'build-site.py'))
_content = _ilu.module_from_spec(_spec)
_spec.loader.exec_module(_content)
WORLDS, FEATURES, STEPS = _content.WORLDS, _content.FEATURES, _content.STEPS

ROOT = os.path.dirname(os.path.abspath(__file__))

# The pages, in nav order. Each becomes #/<key>.
PAGES = [
    ('home', 'landing.html', 'Lumera | All financial intelligence. One place.'),
    ('worlds', 'worlds.html', 'The Lumera family'),
    ('leaf', 'leaf.html', 'Leaf by Lumera'),
    ('atlas', 'atlas.html', 'Atlas by Lumera'),
    ('shield', 'shield.html', 'Shield by Lumera'),
    ('forge', 'forge.html', 'Forge by Lumera'),
    ('features', 'features.html', 'Features'),
    ('how-it-works', 'how-it-works.html', 'How it works'),
    ('about', 'about.html', 'About Lumera'),
    ('team', 'team.html', 'The team'),
    ('pricing', 'pricing.html', 'Pricing'),
    ('privacy', 'privacy.html', 'Privacy Policy'),
    ('terms', 'terms.html', 'Terms & Conditions'),
    ('cookies', 'cookies.html', 'Cookies & storage'),
    ('refunds', 'refunds.html', 'Refunds & cancellation'),
]

src = {}
for key, fname, _ in PAGES:
    src[key] = open(os.path.join(ROOT, fname)).read()

landing = src['home']

# ---------------------------------------------------------------- shared bits
head_links = landing[landing.index('<link rel="icon"'):landing.index('<style>')]
style = landing[landing.index('<style>'):landing.rindex('</style>') + len('</style>')]
sub_style = src['about'][src['about'].index('<style>\n/* Sub-pages'):]
sub_style = sub_style[:sub_style.index('</style>') + len('</style>')]
# the third-party switch travels with the single file too, so the cookies
# page's button works there and the choice is honoured
_ca = landing.index('<aside class="consent"')
consent_box = landing[_ca:landing.index('</aside>', _ca) + len('</aside>')]
# the landing's own section script (worlds, the feature deck, the flow, trust)
# travels with the single file, or those sections arrive empty
_sa = landing.index('/* ============================================================\n   The rest of the page: content is data, rendered once.')
_sb = landing.index('})();', landing.index('items.forEach(el => io.observe(el));', _sa)) + 5
sections_js = landing[_sa:_sb]

_ja = landing.index('/* ============================================================\n   Third-party content switch.')
consent_js = landing[_ja:landing.index('})();', landing.index('data-consent-reopen', _ja)) + 5]

atmo = landing[landing.index('<div class="atmo"'):landing.index('</div>', landing.index('<span class="grain">')) + 6]
footer = landing[landing.index('    <footer class="site-footer">'):
                 landing.index('    </footer>') + len('    </footer>')]

# accent triples, read back out of each generated page
def accents(key):
    m = re.search(r'--accent-a: (#\w+); --accent-b: (#\w+); --accent-c: (#\w+)', src[key])
    return m.groups() if m else ('#6366f1', '#a855f7', '#fcd34d')


def body_of(key):
    """The hero band plus the page body, for a generated sub-page."""
    s = src[key]
    hero = s[s.index('    <div class="page-hero'):s.index('</div>\n</div>\n\n<main class="rest" id="main">')]
    main = s[s.index('<main class="rest" id="main">') + len('<main class="rest" id="main">'):s.index('    <footer class="site-footer">')]
    return ('<div class="page-top"><div class="wash"></div>\n' + hero + '</div></div>\n'
            + '<div class="rest">' + main + '</div>')


def landing_grids(html):
    """The landing now writes its own sections from its own script, which
    travels with the page, so there is nothing to pre-render here."""
    return html


def home_body():
    """The landing: video hero, marquee, and its own sections."""
    s = landing
    wrap = s[s.index('<div class="page-wrap">'):s.index('<main class="rest" id="main">')]
    main = s[s.index('<main class="rest" id="main">') + len('<main class="rest" id="main">'):s.index('    <footer class="site-footer">')]
    return wrap + '<div class="rest">' + main + '</div>'


# nav + footer links become hash routes; the app stays an outside link
def hashify(html):
    for key, fname, _ in PAGES:
        target = '#/' if key == 'home' else '#/' + key
        html = html.replace('href="%s"' % fname, 'href="%s"' % target)
    html = html.replace('href="index.html"', 'href="#/"')
    # the app and the portal live in this file too, as framed routes
    html = re.sub(r'href="app\.html#/([a-z-]+)"', r'href="#/app/\1"', html)
    html = html.replace('href="app.html"', 'href="#/app"')
    html = html.replace('href="admin.html"', 'href="#/admin"')
    return html


# The shared bar is the landing's own header (official logo, Log In, Sign Up).
NAV = hashify(landing[landing.index('            <header>'):landing.index('            </header>') + len('            </header>')])


# ---------------------------------------------------------------- assets
# The single file carries its fonts and the brand artwork. Fonts and anything
# referenced once are inlined where they stand. Images that repeat on every
# route (the logo in each header and footer) are stored once in a map and
# resolved at runtime, so the file does not carry fifteen copies of each.
_MIME = {'.webp': 'image/webp', '.png': 'image/png', '.woff2': 'font/woff2', '.svg': 'image/svg+xml'}
def asset_uri(rel):
    path = os.path.join(ROOT, 'assets', rel)
    ext = os.path.splitext(path)[1].lower()
    with open(path, 'rb') as fh:
        return 'data:%s;base64,%s' % (_MIME[ext], base64.b64encode(fh.read()).decode('ascii'))

def inline_assets(html):
    # every remaining assets/... reference becomes a data URI
    return re.sub(r"assets/((?:brand|fonts|team|site)/[\w.-]+)", lambda m: asset_uri(m.group(1)), html)

def defer_images(html):
    # <img src="assets/brand/x.webp"> (also inside JS templates) -> data-asset
    return re.sub(r'src="assets/brand/([^"]+)"', r'data-asset="\1"', html)

ASSET_MAP_JS = '<script>\n/* Brand artwork, stored once and filled into any <img data-asset>. */\n(function () {\n    var A = {%s};\n' % ','.join(
    "'%s':'%s'" % (f, asset_uri('brand/' + f)) for f in sorted(os.listdir(os.path.join(ROOT, 'assets', 'brand')))
    if f.endswith('.webp')) + '''    function fill(root) {
        (root || document).querySelectorAll('img[data-asset]').forEach(function (i) {
            var u = A[i.getAttribute('data-asset')];
            if (u && i.getAttribute('src') !== u) i.setAttribute('src', u);
        });
    }
    fill(document);
    new MutationObserver(function (ms) {
        ms.forEach(function (m) { m.addedNodes.forEach(function (n) { if (n.nodeType === 1) fill(n.parentNode || document); }); });
    }).observe(document.body, { childList: true, subtree: true });
})();
</script>'''


def compile_jsx(source):
    """Run the app's JSX through Babel once, at build time, using node."""
    import json
    import subprocess
    import tempfile
    with tempfile.NamedTemporaryFile('w', suffix='.jsx', delete=False) as fh:
        fh.write(source)
        src_path = fh.name
    out_path = src_path + '.out'
    script = (
        "const babel=require(%s);const fs=require('fs');"
        "const code=fs.readFileSync(%s,'utf8');"
        "const out=babel.transform(code,{presets:['react'],compact:false,comments:false}).code;"
        "fs.writeFileSync(%s,out);"
        % (json.dumps(os.path.join(ROOT, 'node_modules', '@babel', 'standalone', 'babel.min.js')),
           json.dumps(src_path), json.dumps(out_path))
    )
    subprocess.run(['node', '-e', script], check=True, cwd=ROOT,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    out = open(out_path).read()
    os.unlink(src_path)
    os.unlink(out_path)
    return out


def payload(fname):
    """The app and the portal, parked in the document as inert text.

    They are full HTML documents with their own stylesheets and React
    runtime, so they cannot share this page's DOM. Kept in a
    <script type="text/plain"> they parse as nothing, and the router
    turns one into a Blob URL for an iframe when you open that route.
    Their meta CSP is dropped because a blob: document has no origin of
    its own for 'self' to resolve against."""
    doc = open(os.path.join(ROOT, fname)).read()
    doc = re.sub(r'<meta http-equiv="Content-Security-Policy".*?>\n', '', doc, flags=re.S)
    # Inside the frame there is no sibling file to open, so links between the
    # app and the portal are neutralised; the bar at the bottom switches them.
    doc = re.sub(r'href="(app|admin-portal|index)\.html[^"]*"', 'href="#"', doc)
    doc = re.sub(r"'(app|admin-portal|index)\.html'", "'#'", doc)

    # A framed document has an opaque origin, where even *reading*
    # window.localStorage throws SecurityError, and the property cannot be
    # redefined. So the payload's own references are pointed at a shim that
    # uses the real storage when it works and memory when it does not.
    shim = '''<script>
window.__LS = (function () {
  function memory() {
    var map = {};
    return {
      getItem: function (k) { return Object.prototype.hasOwnProperty.call(map, k) ? map[k] : null; },
      setItem: function (k, v) { map[k] = String(v); },
      removeItem: function (k) { delete map[k]; },
      clear: function () { map = {}; },
      key: function (i) { return Object.keys(map)[i] || null; },
      get length() { return Object.keys(map).length; }
    };
  }
  try {
    var s = window.localStorage;
    s.setItem('__probe', '1'); s.removeItem('__probe');
    return s;
  } catch (e) { return memory(); }
})();
/* Fragment navigation does nothing in a framed document, so the app's route
   lives here instead. The frame's name carries the page to open on. */
window.__hash = (window.name && window.name.charAt(0) === '/') ? '#' + window.name : '#/';
window.__go = function (to) {
  var next = (String(to).charAt(0) === '#') ? String(to) : '#' + String(to);
  if (next === window.__hash) return;
  window.__hash = next;
  try { window.dispatchEvent(new HashChangeEvent('hashchange')); }
  catch (e) { var ev = document.createEvent('Event'); ev.initEvent('hashchange', true, true); window.dispatchEvent(ev); }
  try { window.scrollTo(0, 0); } catch (e) {}
};
/* Leaving the app (log out, the logo on sign-in pages) opens this file's own
   landing route in the outer page, never an in-app copy of a landing page. */
window.__exitToSite = function () { try { window.parent.location.hash = '#/'; } catch (e) {} };

window.__SS = (function () {
  try {
    var s = window.sessionStorage;
    s.setItem('__probe', '1'); s.removeItem('__probe');
    return s;
  } catch (e) { return window.__LS; }
})();
</script>
'''
    # A blob: document ignores fragment navigation: setting location.hash is a
    # no-op there, so every button in the app did nothing. Route in memory
    # instead, and let the frame's name carry the page to open on.
    doc = doc.replace("useState(()=> (location.hash.replace('#','')||'/'))",
                      "useState(()=> (window.__hash.replace('#','')||'/'))")
    doc = doc.replace("setRoute(location.hash.replace('#','')||'/')",
                      "setRoute(window.__hash.replace('#','')||'/')")
    doc = doc.replace("const nav = useCallback((to)=>{ location.hash = to; },[]);",
                      "const nav = useCallback((to)=>{ window.__go(to); },[]);")
    doc = doc.replace("location.hash=redirect;", "window.__go(redirect);")
    doc = re.sub(r"location\.replace\('[^']*'\);", "window.__go('/');", doc)

    doc = re.sub(r'\blocalStorage\b', '__LS', doc)
    doc = re.sub(r'\bsessionStorage\b', '__SS', doc)
    doc = doc.replace('<head>', '<head>\n' + shim, 1)

    # A stylesheet blocks every script after it until it resolves. Inside this
    # file the font requests are the only network calls left, and while they
    # are pending nothing in the app or the portal runs, which looked like a
    # dead page. Loaded with media="print" they never block; the onload puts
    # them back for real once they arrive.
    doc = re.sub(r'<link href="(https://(?:fonts\.googleapis|api\.fontshare|cdn\.jsdelivr)[^"]*)" rel="stylesheet">',
                 r'<link href="\1" rel="stylesheet" media="print" onload="this.media=\'all\'">', doc)
    doc = re.sub(r'<link rel="stylesheet" href="(https://[^"]*)">',
                 r'<link rel="stylesheet" href="\1" media="print" onload="this.media=\'all\'">', doc)

    # Compile the JSX here rather than in the browser. Babel-in-the-page took
    # twenty seconds or more on a big file and needed a 2.9MB compiler along
    # for the ride; precompiled, the app paints almost immediately.
    m = re.search(r'<script type="text/babel"[^>]*>(.*?)</script>', doc, re.S)
    if m:
        compiled = compile_jsx(m.group(1))
        doc = doc[:m.start()] + '<script>' + compiled + '</script>' + doc[m.end():]
        doc = re.sub(r'<script src="https://unpkg\.com/@babel/standalone[^"]*"[^>]*></script>', '', doc, count=1)

    # Inline the runtime the app loads from a CDN. A file opened from disk
    # cannot always reach the network, and a blob: document has no base URL
    # to resolve a relative fallback against, so the libraries travel with it.
    # Tailwind is compiled to CSS at build time (the same way as the hosted
    # app, see build-app.py) instead of shipping its in-browser compiler.
    tw = re.search(r'<!-- Tailwind \(Play CDN\) -->\s*<script src="https://cdn\.tailwindcss\.com"></script>\s*'
                   r'<script>\s*tailwind\.config\s*=\s*(\{.*?\n  \})\s*</script>\n?', doc, re.S)
    if tw:
        css = APPBUILD.compile_css(doc, tw.group(1))
        doc = doc[:tw.start()] + doc[tw.end():]
        doc = doc.replace('</head>', '<style>' + css + '</style>\n</head>', 1)
    nm = os.path.join(ROOT, 'node_modules')
    vendor = [
        (r'<script crossorigin src="https://unpkg\.com/react@[^"]*"[^>]*></script>', os.path.join(nm, 'react', 'umd', 'react.production.min.js')),
        (r'<script crossorigin src="https://unpkg\.com/react-dom@[^"]*"[^>]*></script>', os.path.join(nm, 'react-dom', 'umd', 'react-dom.production.min.js')),
    ]
    for pattern, path in vendor:
        if not os.path.exists(path):
            raise SystemExit('build-onefile.py: %s is missing. Run `npm ci` first.' % os.path.relpath(path, ROOT))
        # Library sources contain both "</script>" and "<script>" inside string
        # literals. Either one ends the tag they are inlined into as far as the
        # HTML parser is concerned, which silently drops the rest of the file.
        # \x3c is a valid JS escape for "<", so the strings keep their meaning.
        code = (open(path).read()
                .replace('</script', '<\\/script')
                .replace('<script', '\\x3cscript'))
        doc = re.sub(pattern, lambda m, c=code: '<script>' + c + '</script>', doc, count=1)

    # Fonts, favicon and the brand artwork, inline: the payload has no folder.
    doc = inline_assets(doc)

    # Base64, not raw text. A payload holding HTML comments and the string
    # "<script" pushes the parser into its double-escaped state, where the
    # container never closes and every script after it is swallowed, which is
    # exactly what happened. Base64 has no characters the parser reacts to.
    return base64.b64encode(doc.encode('utf-8')).decode('ascii')


# The admin portal is a server tool and is not part of this public file: it
# would ship the portal's code to every visitor, and it cannot run without
# the server anyway. #/admin shows a short note instead. The real portal is
# kept beside the design previews (git-ignored) so build-previews.py can still
# make the admin preview, which runs on example data.
_admin_b64 = payload('admin-portal.html')
os.makedirs(os.path.join(ROOT, 'dist-previews'), exist_ok=True)
open(os.path.join(ROOT, 'dist-previews', '.admin-payload.b64'), 'w').write(_admin_b64)
ADMIN_NOTICE = '''<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="robots" content="noindex"><title>Lumera admin</title>
<style>
  html,body{ margin:0; min-height:100%; background:#16122C; color:#ECEAF6; font:16px/1.6 Manrope,system-ui,sans-serif; }
  main{ min-height:100vh; display:grid; place-items:center; padding:24px; box-sizing:border-box; }
  .card{ max-width:26rem; text-align:center; padding:32px 28px; border-radius:22px;
    background:rgba(255,255,255,.05); border:1px solid rgba(255,255,255,.12); }
  h1{ margin:0 0 8px; font:400 2rem/1.1 'Instrument Serif',Georgia,serif; color:#fff; }
  p{ margin:0; color:#CFC8EA; }
  a{ display:inline-block; margin-top:22px; padding:12px 22px; border-radius:999px; font-weight:700; text-decoration:none;
    color:#17110A; background:linear-gradient(100deg,#FCD34D,#F5B642); }
  a:focus-visible{ outline:3px solid #fff; outline-offset:3px; }
</style></head>
<body><main><div class="card">
  <h1>Admin portal</h1>
  <p>The admin portal isn&rsquo;t part of the public site. It runs on the Lumera server, where admins sign in with their own accounts.</p>
  <a href="#/" target="_top">Back to Lumera</a>
</div></main></body></html>
'''
PAYLOADS = '''
<script id="payload-app" type="text/plain">%s</script>
<script id="payload-admin" type="text/plain">%s</script>
''' % (payload('Lumera.html'), base64.b64encode(ADMIN_NOTICE.encode('utf-8')).decode('ascii'))

sections = []
for key, fname, title in PAGES:
    body = home_body() if key == 'home' else body_of(key)
    a, b, c = accents(key)
    sections.append(
        '<section class="route" id="route-%s" data-route="%s" data-title="%s" '
        'data-a="%s" data-b="%s" data-c="%s" hidden>\n%s\n</section>'
        % (key, key, title.replace('"', '&quot;'), a, b, c, hashify(body)))

EXTRA_CSS = '''
<style>
/* One document, many pages: the router shows one .route at a time. */
.route[hidden] { display: none !important; }
.site-nav { position: relative; z-index: 3; }
.nav-btn.on { color: hsl(var(--foreground)); }
.nav-btn.on::after {
    content: ""; display: block; height: 2px; margin-top: 4px; border-radius: 2px;
    background: linear-gradient(to left, #6366f1, #a855f7, #fcd34d);
}
/* The landing carries its own header inside the video hero, so the shared bar
   is hidden while the landing is on screen. */
body.on-home .site-nav { display: none; }
/* The app and the portal run in their own document, framed full-bleed. */
.app-frame { position: fixed; inset: 0; width: 100%; height: 100%; border: 0; z-index: 40; background: #080610; }
body.on-app .site-nav, body.on-app .atmo, body.on-app .site-footer, body.on-app .consent { display: none !important; }
</style>
'''

ROUTER = '''<script>
/* ============================================================
   The whole site in one file. Each page is a <section class="route">
   and the hash picks which one is on screen.
   ============================================================ */
(function () {
    var routes = [].slice.call(document.querySelectorAll('.route'));
    var root = document.documentElement;

    function keyFromHash() {
        var h = (location.hash || '').replace(/^#\\/?/, '').trim();
        if (!h) return 'home';
        if (h === 'app' || h.indexOf('app/') === 0) return 'app';
        if (h === 'admin') return 'admin';
        return routes.some(function (r) { return r.dataset.route === h; }) ? h : 'home';
    }

    /* The app and the portal are whole documents. Each is turned into a Blob
       URL once, then framed, so their styles and scripts never touch this page. */
    var frames = {};
    function deepLink() {
        var rest = (location.hash || '').replace(/^#\/(app|admin)\/?/, '');
        return rest ? '/' + rest : '/';
    }
    function frameFor(which) {
        if (frames[which]) return frames[which];
        var node = document.getElementById('payload-' + which);
        if (!node) return null;
        var bin = atob(node.textContent.trim());
        var bytes = new Uint8Array(bin.length);
        for (var i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i);
        var html = new TextDecoder('utf-8').decode(bytes);

        var f = document.createElement('iframe');
        f.className = 'app-frame';
        f.setAttribute('title', which === 'app' ? 'Lumera app' : 'Admin portal');
        /* The page to open on, read by the payload before it boots. */
        f.name = deepLink();
        f.hidden = true;
        document.body.appendChild(f);

        /* Write the document in on the next tick rather than pointing at a
           blob: URL. A blob document is a foreign, non-secure origin, where
           window.crypto.subtle is missing (which broke the portal's key) and
           storage throws. Written into the frame it shares this page's origin
           and behaves like the file you opened. The tick matters: the frame's
           own about:blank load would otherwise clear what we just wrote. */
        setTimeout(function () {
            var d = f.contentDocument || (f.contentWindow && f.contentWindow.document);
            if (!d) return;
            d.open();
            d.write(html);
            d.close();
        }, 0);

        frames[which] = f;
        return f;
    }

    function showFrame(which) {
        document.body.classList.add('on-app');
        ['app', 'admin'].forEach(function (w) {
            var f = frames[w];
            if (f && w !== which) f.hidden = true;
        });
        var f = frameFor(which);
        if (!f) return;
        f.hidden = false;
        /* Carry a deep link through: #/app/login opens the app on Log In.
           The frame's document was written in, so it has no URL of its own:
           pointing its src at "#/login" would load this whole file again
           inside it. The page inside routes in memory, so tell it directly. */
        var deep = (location.hash || '').replace(/^#\\/(app|admin)\\/?/, '');
        if (deep) {
            var w = f.contentWindow;
            if (w && w.__go) w.__go('/' + deep);
            else f.name = '/' + deep;
        }
        document.title = which === 'app' ? 'Lumera app' : 'Lumera admin portal';

    }

    function hideFrames() {
        document.body.classList.remove('on-app');
        ['app', 'admin'].forEach(function (w) { if (frames[w]) frames[w].hidden = true; });

    }

    function reveal(scope) {
        var items = [].slice.call(scope.querySelectorAll('.reveal'));
        items.forEach(function (el, i) { el.style.transitionDelay = ((i % 4) * 0.07) + 's'; });
        var h = window.innerHeight;
        items.forEach(function (el) {
            if (el.getBoundingClientRect().top < h * 0.92) el.classList.add('in');
        });
        return items;
    }

    var observed = null;
    function show(key) {
        if (key === 'app' || key === 'admin') { 
            routes.forEach(function (r) { r.hidden = true; });
            showFrame(key);
            return;
        }
        hideFrames();
        document.body.classList.toggle('on-home', key === 'home');
        var current = null;
        routes.forEach(function (r) {
            var on = r.dataset.route === key;
            r.hidden = !on;
            if (on) current = r;
        });
        if (!current) return;

        root.style.setProperty('--accent-a', current.dataset.a);
        root.style.setProperty('--accent-b', current.dataset.b);
        root.style.setProperty('--accent-c', current.dataset.c);
        document.title = current.dataset.title;

        document.querySelectorAll('.nav-btn').forEach(function (a) {
            var href = a.getAttribute('href') || '';
            a.classList.toggle('on', href === '#/' + key);
        });

        window.scrollTo(0, 0);
        current.classList.remove('route-in'); void current.offsetWidth; current.classList.add('route-in');
        observed = reveal(current);

        var video = current.querySelector('video.bg-video');
        if (video) {
            if (window.__bgResume) window.__bgResume();   /* the loop plays the copy on show, unless motion is reduced */
            else if (!(window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches)) { var p = video.play(); if (p && p.catch) p.catch(function () {}); }
        }
    }

    var ticking = false;
    function sweep() {
        ticking = false;
        if (!observed) return;
        var h = window.innerHeight;
        observed.forEach(function (el) {
            if (!el.classList.contains('in') && el.getBoundingClientRect().top < h * 0.92) {
                el.classList.add('in');
            }
        });
    }
    function onScroll() { if (!ticking) { ticking = true; requestAnimationFrame(sweep); } }
    window.addEventListener('scroll', onScroll, { passive: true });
    window.addEventListener('resize', onScroll);
    if (document.fonts && document.fonts.ready) document.fonts.ready.then(sweep);

    window.addEventListener('hashchange', function () { show(keyFromHash()); });
    show(keyFromHash());

    var y = document.getElementById('year');
    if (y) y.textContent = new Date().getFullYear();
})();

/* ============================================================
   Landing extras: the video fade loop and the logo marquee.
   ============================================================ */
(function () {
    /* Background video: one continuous loop, never dark (see landing.html). */
    (function () {
        var a = document.getElementById('bgVideo');
        if (!a) return;
        var XF = 1.4, FIRST = 0.6;               // seconds of overlap; first fade-in
        var front = a, back = null, swapping = false, t0 = null, raf = null;
        var motionOn = function () {
            if (window.__motionOn) return window.__motionOn();
            try { return !window.matchMedia('(prefers-reduced-motion: reduce)').matches; } catch (e) { return true; }
        };
        var play = function (v) { var p = v.play(); if (p && p.catch) p.catch(function () {}); };

        function makeBack() {
            if (back || !a.getAttribute('src')) return;
            back = a.cloneNode(false);
            back.removeAttribute('id');
            back.preload = 'auto';
            back.style.opacity = '0';
            back.style.zIndex = '0';
            front.style.zIndex = '1';
            a.parentNode.insertBefore(back, a.nextSibling);
            back.addEventListener('ended', onEnded);
        }
        function swap() {
            front.pause(); front.style.opacity = '0';
            var old = front; front = back; back = old;
            front.style.zIndex = '1'; back.style.zIndex = '0'; front.style.opacity = '1';
            swapping = false;
        }
        function beginSwap() {
            swapping = true;
            back.currentTime = 0; back.style.opacity = '1';
            play(back);
        }
        function tick(now) {
            raf = requestAnimationFrame(tick);
            if (!motionOn()) return;
            var d = front.duration;
            if (!d || !isFinite(d)) return;
            if (t0 === null) t0 = now;
            var left = d - front.currentTime;
            if (!swapping) {
                front.style.opacity = String(Math.min(1, (now - t0) / (FIRST * 1000)));
                if (back && left <= XF) beginSwap();
            } else {
                front.style.opacity = String(Math.max(0, Math.min(1, left / XF)));
                if (front.ended || left <= 0.04) swap();
            }
        }
        // A background tab can skip frames; if the top copy ends unseen, cut over.
        function onEnded(e) {
            if (e.target !== front) return;
            if (!back) { front.currentTime = 0; play(front); return; }
            if (!swapping) beginSwap();
            swap();
        }
        a.addEventListener('ended', onEnded);

        // After the video was switched off and on again (Cookies page), start over
        // from the original element.
        function reset() {
            [front, back].forEach(function (v) { if (v && v !== a && v.parentNode) v.parentNode.removeChild(v); });
            front = a; back = null; swapping = false;
        }
        function start() {
            if ((back && back !== a && !back.getAttribute('src')) || (front !== a && !front.getAttribute('src'))) reset();
            makeBack();
            if (window.__showMotionToggle) window.__showMotionToggle();
            if (!motionOn()) { front.style.opacity = '1'; return; }
            play(front);
            if (raf === null) raf = requestAnimationFrame(tick);
        }
        a.addEventListener('loadedmetadata', start);
        if (a.readyState >= 1) start();

        window.__bgResume = function () { if (motionOn()) window.__bgMotion(true); };
    // The motion button pauses and resumes whichever copy is showing.
        window.__bgMotion = function (on) {
            if (on) { play(front); if (swapping && back) play(back); if (raf === null) raf = requestAnimationFrame(tick); front.style.opacity = '1'; }
            else { front.pause(); if (back) back.pause(); }
        };
    })();

    var track = document.getElementById('marqueeTrack');
    if (track) {
        var LOGOS = [
            { name: 'Lumera', guide: 'lumi',     c: '#9D7CFF' },
            { name: 'Leaf',   guide: 'sprout',   c: '#22C55E' },
            { name: 'Atlas',  guide: 'nova',     c: '#3B82F6' },
            { name: 'Shield', guide: 'sentinel', c: '#94A3B8' },
            { name: 'Forge',  guide: 'blaze',    c: '#E0A94E' }
        ];
        var row = LOGOS.map(function (l) {
            return '<div class="logo-item"><span class="icon" style="background:radial-gradient(circle at 50% 78%,' + l.c + '66,' + l.c + '1A 70%);box-shadow:inset 0 0 0 1px ' + l.c + '55">'
                + '<img data-asset="' + l.guide + '.webp" alt=""></span><span class="name">' + l.name + '</span></div>';
        }).join('');
        track.innerHTML = row + row;
    }
})();
</script>'''

out = '''<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Lumera | All financial intelligence. One place.</title>
<meta name="description" content="Lumera turns one month of your behaviour into a clear, benchmarked plan. Four worlds, one financial life.">
%s%s
%s
%s
</head>
<body>

%s

<a class="skip-link" href="#main">Skip to content</a>

%s

<div class="site-nav">
%s
</div>

%s

%s

%s

%s
</body>
</html>
''' % (head_links, style, sub_style, EXTRA_CSS, atmo, consent_box, NAV,
       '\n\n'.join(sections), hashify(footer), PAYLOADS,
       ROUTER + '\n<script>' + sections_js + '</script>\n<script>' + consent_js + '</script>\n<script>' + open(os.path.join(ROOT, 'site-fx.js'), encoding='utf-8').read() + '</script>\n<script>' + open(os.path.join(ROOT, 'topo-live.js'), encoding='utf-8').read() + '</script>')

# Images become data-asset references resolved from one map; fonts and the
# favicon are inlined where they stand.
out = inline_assets(defer_images(out))
out = out.replace('</body>', ASSET_MAP_JS + '\n</body>', 1)

# The file must stand alone: a picture left as a file path shows as an empty box.
_left = sorted(set(re.findall(r"assets/[\w./-]+\.(?:webp|png|jpe?g|svg|woff2)", out)))
if _left:
    raise SystemExit('offline build: these files are not embedded and would show empty: ' + ', '.join(_left))

# Its own folder and name: "lumera.html" next to the app source "Lumera.html"
# is the same file on macOS and Windows, where a build could overwrite the source.
os.makedirs(os.path.join(ROOT, 'offline'), exist_ok=True)
path = os.path.join(ROOT, 'offline', 'lumera-offline.html')
open(path, 'w').write(out)
print('built offline/lumera-offline.html  (%d KB, %d pages)' % (len(out) // 1024, len(PAGES)))
