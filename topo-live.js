/* Lumera's living background: a topographic map that drifts very slowly,
   leans toward the pointer, and ripples outward from a click. Contour lines
   cycle through the brand colours (purple, gold, teal, pink) and pick up the
   page's own accent. Drawn on a canvas inside .atmo, behind everything.
   - Reduced motion (or the site's "Pause motion"): one still frame, no ripples.
   - Paused while the tab is hidden; capped at about 30 frames a second.
   - If this script does not run, the static topo.webp texture stays. */
(function () {
    if (window.__lumeraTopo) return; window.__lumeraTopo = true;
    var root = document.documentElement;
    var canvas = document.createElement('canvas'); canvas.className = 'topo-live'; canvas.setAttribute('aria-hidden', 'true');
    canvas.style.cssText = 'position:absolute;inset:0;width:100%;height:100%;pointer-events:none;opacity:.55';
    var ctx = canvas.getContext('2d'); if (!ctx) return;

    // ---- smooth 3D gradient noise (seeded, so every visit starts the same) ----
    var seed = 20261218; function rnd() { seed = (seed * 16807) % 2147483647; return seed / 2147483647; }
    var perm = new Uint8Array(512), G = [];
    for (var i = 0; i < 256; i++) perm[i] = i;
    for (i = 255; i > 0; i--) { var j = Math.floor(rnd() * (i + 1)), t = perm[i]; perm[i] = perm[j]; perm[j] = t; }
    for (i = 0; i < 256; i++) { perm[i + 256] = perm[i]; var a = rnd() * Math.PI * 2, z = rnd() * 2 - 1, r = Math.sqrt(1 - z * z); G.push([r * Math.cos(a), r * Math.sin(a), z]); }
    function fade(t) { return t * t * t * (t * (t * 6 - 15) + 10); }
    function dot(h, x, y, z) { var g = G[h]; return g[0] * x + g[1] * y + g[2] * z; }
    function noise(x, y, z) {
        var X = Math.floor(x), Y = Math.floor(y), Z = Math.floor(z); x -= X; y -= Y; z -= Z; X &= 255; Y &= 255; Z &= 255;
        var u = fade(x), v = fade(y), w = fade(z);
        var A = perm[X] + Y, AA = perm[A] + Z, AB = perm[A + 1] + Z, B = perm[X + 1] + Y, BA = perm[B] + Z, BB = perm[B + 1] + Z;
        function L(a, b, t) { return a + t * (b - a); }
        return L(L(L(dot(perm[AA], x, y, z), dot(perm[BA], x - 1, y, z), u), L(dot(perm[AB], x, y - 1, z), dot(perm[BB], x - 1, y - 1, z), u), v),
                 L(L(dot(perm[AA + 1], x, y, z - 1), dot(perm[BA + 1], x - 1, y, z - 1), u), L(dot(perm[AB + 1], x, y - 1, z - 1), dot(perm[BB + 1], x - 1, y - 1, z - 1), u), v), w);
    }

    // ---- colours: the page accent first, then the brand palette ----
    function hexOf(s) { s = (s || '').trim(); if (/^#[0-9a-f]{6}$/i.test(s)) return s; var m = /^(\d+)\s*,\s*(\d+)\s*,\s*(\d+)$/.exec(s);
        return m ? '#' + [m[1], m[2], m[3]].map(function (n) { return (+n).toString(16).padStart(2, '0'); }).join('') : null; }
    function rgba(hex, a) { var n = parseInt(hex.slice(1), 16); return 'rgba(' + (n >> 16) + ',' + ((n >> 8) & 255) + ',' + (n & 255) + ',' + a + ')'; }
    var palette = [];
    function readPalette() {
        var cs = getComputedStyle(root), page = hexOf(cs.getPropertyValue('--accent-b')) || hexOf(cs.getPropertyValue('--glow'));
        palette = [page || '#9D86FF', '#B9A8FF', '#EBC77A', '#5EE6D0', '#F08BC4'];
    }

    // ---- state ----
    var W = 0, H = 0, dpr = 1, step = 10, cols = 0, rows = 0, field = null;
    var ptr = { x: -9999, y: -9999, tx: -9999, ty: -9999 }, ripples = [];
    function size() {
        dpr = Math.min(window.devicePixelRatio || 1, 1.5); W = window.innerWidth; H = window.innerHeight;
        canvas.width = Math.round(W * dpr); canvas.height = Math.round(H * dpr);
        step = W < 700 ? 9 : 11; cols = Math.ceil(W / step) + 1; rows = Math.ceil(H / step) + 1; field = new Float32Array(cols * rows);
    }
    function still() { return root.getAttribute('data-motion') === 'off' || (window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches); }

    var LEVELS = 15, LO = -0.95, HI = 0.95;
    function draw(time) {
        var s = time / 1000, sc = 1 / 560, drift = s * 0.018;
        ptr.x += (ptr.tx - ptr.x) * 0.06; ptr.y += (ptr.ty - ptr.y) * 0.06;
        ripples = ripples.filter(function (r) { return s - r.t < 4.5; });
        for (var j = 0; j < rows; j++) for (var i = 0; i < cols; i++) {
            var x = i * step, y = j * step;
            var v = noise(x * sc, y * sc, drift) + 0.38 * noise(x * sc * 2.2 + 11, y * sc * 2.2 + 5, drift * 1.6);
            var dx = x - ptr.x, dy = y - ptr.y; v += 0.22 * Math.exp(-(dx * dx + dy * dy) / (2 * 170 * 170));   // the map leans toward the pointer
            for (var k = 0; k < ripples.length; k++) {                                                    // a click sends a ring outward
                var R = ripples[k], age = s - R.t, ex = x - R.x, ey = y - R.y, d = Math.sqrt(ex * ex + ey * ey), front = age * 240;
                v += 0.32 * Math.exp(-age * 0.9) * Math.exp(-((d - front) * (d - front)) / (2 * 70 * 70)) * Math.cos((d - front) / 26);
            }
            field[j * cols + i] = v;
        }
        ctx.setTransform(dpr, 0, 0, dpr, 0, 0); ctx.clearRect(0, 0, W, H); ctx.lineCap = 'round';
        var shift = Math.floor(s / 7);   // colours rotate through the levels, slowly
        for (var lv = 1; lv < LEVELS; lv++) {
            var Lv = LO + (HI - LO) * lv / LEVELS, major = lv % 5 === 0;
            ctx.strokeStyle = rgba(palette[(lv + shift) % palette.length], major ? 0.62 : 0.4); ctx.lineWidth = major ? 1.5 : 1;
            ctx.beginPath();
            for (j = 0; j < rows - 1; j++) for (i = 0; i < cols - 1; i++) {
                var a = field[j * cols + i], b = field[j * cols + i + 1], c = field[(j + 1) * cols + i + 1], e = field[(j + 1) * cols + i];
                var code = (a > Lv ? 1 : 0) | (b > Lv ? 2 : 0) | (c > Lv ? 4 : 0) | (e > Lv ? 8 : 0); if (code === 0 || code === 15) continue;
                var X = i * step, Y = j * step;
                var tx = X + (Lv - a) / (b - a) * step, ty = Y, rx = X + step, ry = Y + (Lv - b) / (c - b) * step,
                    bx = X + (Lv - e) / (c - e) * step, by = Y + step, lx = X, ly = Y + (Lv - a) / (e - a) * step;
                switch (code) {
                    case 1: case 14: ctx.moveTo(lx, ly); ctx.lineTo(tx, ty); break;
                    case 2: case 13: ctx.moveTo(tx, ty); ctx.lineTo(rx, ry); break;
                    case 3: case 12: ctx.moveTo(lx, ly); ctx.lineTo(rx, ry); break;
                    case 4: case 11: ctx.moveTo(rx, ry); ctx.lineTo(bx, by); break;
                    case 6: case 9: ctx.moveTo(tx, ty); ctx.lineTo(bx, by); break;
                    case 7: case 8: ctx.moveTo(lx, ly); ctx.lineTo(bx, by); break;
                    case 5: ctx.moveTo(lx, ly); ctx.lineTo(tx, ty); ctx.moveTo(rx, ry); ctx.lineTo(bx, by); break;
                    case 10: ctx.moveTo(tx, ty); ctx.lineTo(rx, ry); ctx.moveTo(lx, ly); ctx.lineTo(bx, by); break;
                }
            }
            ctx.stroke();
        }
    }

    // ---- mount inside .atmo (re-attached if the app re-renders it) ----
    function attach() { var host = document.querySelector('.atmo'); if (host && canvas.parentNode !== host) { host.insertBefore(canvas, host.firstChild); readPalette(); }
        root.classList.toggle('topo-on', !!canvas.parentNode); return !!host; }

    var last = 0, raf = 0, startStill = -1;
    function loop(now) {
        raf = 0; attach();
        if (document.hidden) return;
        if (still()) { if (startStill < 0) { startStill = now; draw(60000); } return; }   // one fixed frame
        startStill = -1;
        if (now - last >= 33) { last = now; draw(now); }
        raf = requestAnimationFrame(loop);
    }
    function wake() { if (!raf) raf = requestAnimationFrame(loop); }

    size(); readPalette();
    window.addEventListener('resize', function () { size(); startStill = -1; wake(); });
    window.addEventListener('pointermove', function (e) { ptr.tx = e.clientX; ptr.ty = e.clientY; if (ptr.x < -9000) { ptr.x = ptr.tx; ptr.y = ptr.ty; } }, { passive: true });
    window.addEventListener('pointerdown', function (e) { if (still()) return; ripples.push({ x: e.clientX, y: e.clientY, t: performance.now() / 1000 }); if (ripples.length > 5) ripples.shift(); }, { passive: true });
    document.addEventListener('visibilitychange', wake);
    new MutationObserver(function () { readPalette(); startStill = -1; wake(); }).observe(root, { attributes: true, attributeFilter: ['data-motion', 'data-product', 'data-theme', 'style'] });
    if (window.matchMedia) { var mq = window.matchMedia('(prefers-reduced-motion: reduce)'); if (mq.addEventListener) mq.addEventListener('change', function () { startStill = -1; wake(); }); }
    // the app mounts .atmo after start-up, so keep looking briefly
    var tries = 0; (function find() { if (!attach() && tries++ < 100) setTimeout(find, 150); else wake(); })();
})();
