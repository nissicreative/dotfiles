// Paste into the Chrome javascript_tool on any page of the site (same origin), logged OUT if possible.
// Loads each path in hidden iframes at phone and desktop widths and reports, per page:
//   horizontal overflow (and the widest offenders), broken images, lazy-loaded images above the fold,
//   whether the mobile menu toggle shows, and text whose colour contrast fails WCAG AA.
// Edit PATHS first (crawl.json "pages" keys). Returns a plain-text report.

const PATHS = ['/'];
const WIDTHS = [375, 1280];

const lum = (rgb) => {
  const [r, g, b] = rgb.map((v) => {
    v /= 255;
    return v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4;
  });
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
};
const parse = (c) => (c.match(/[\d.]+/g) || []).map(Number);
const ratio = (a, b) => {
  const [l1, l2] = [lum(a), lum(b)].sort((x, y) => y - x);
  return (l1 + 0.05) / (l2 + 0.05);
};

function bgOf(el, win) {
  for (let n = el; n && n.nodeType === 1; n = n.parentElement) {
    const cs = win.getComputedStyle(n);
    if (cs.backgroundImage && cs.backgroundImage !== 'none') return null; // image/gradient: can't judge
    const c = parse(cs.backgroundColor);
    if (c.length >= 3 && (c[3] === undefined || c[3] > 0.9)) return c.slice(0, 3);
  }
  return [255, 255, 255];
}

function contrast(doc, win) {
  const bad = new Map();
  let min = { r: 99 };
  doc.querySelectorAll('body *').forEach((el) => {
    const own = [...el.childNodes].some((n) => n.nodeType === 3 && n.textContent.trim().length > 1);
    if (!own) return;
    const cs = win.getComputedStyle(el);
    if (cs.visibility === 'hidden' || cs.display === 'none' || +cs.opacity === 0) return;
    if (el.closest('.screen-reader-text, .sr-only, [aria-hidden="true"]')) return;
    const fg = parse(cs.color);
    const bg = bgOf(el, win);
    if (!bg || fg.length < 3) return;
    const size = parseFloat(cs.fontSize);
    const large = size >= 24 || (size >= 18.66 && +cs.fontWeight >= 700);
    const r = ratio(fg.slice(0, 3), bg);
    if (r < min.r) min = { r, text: el.textContent.trim().slice(0, 30) };
    if (r < (large ? 3 : 4.5)) {
      const key = `${cs.color} on rgb(${bg.join(',')})`;
      if (!bad.has(key)) bad.set(key, { r: r.toFixed(2), need: large ? 3 : 4.5, text: el.textContent.trim().slice(0, 40), cls: el.className && String(el.className).split(' ')[0] });
    }
  });
  const lines = [...bad.entries()].map(([k, v]) => `FAIL ${v.r}:1 (needs ${v.need}) ${k} "${v.text}" .${v.cls}`);
  return [`lowest ${min.r.toFixed(2)}:1 "${min.text || ''}"`, ...lines];
}

const out = [];
for (const w of WIDTHS) {
  for (const p of PATHS) {
    const f = document.createElement('iframe');
    f.style.cssText = `position:absolute;left:-10000px;top:0;width:${w}px;height:900px;border:0`;
    f.src = p + (p.includes('?') ? '&' : '?') + 'bc=' + Math.random();
    document.body.appendChild(f);
    await new Promise((r) => (f.onload = r));
    await new Promise((r) => setTimeout(r, 700));
    const d = f.contentDocument;
    const win = f.contentWindow;
    const fold = [...d.querySelectorAll('img')].filter((i) => i.getBoundingClientRect().top < 900 && i.getBoundingClientRect().width > 50);
    const lazyFold = fold.filter((i) => i.loading === 'lazy' || i.classList.contains('bricks-lazy-hidden')).map((i) => (i.dataset.src || i.src).split('/').pop());
    win.scrollTo(0, d.body.scrollHeight);
    await new Promise((r) => setTimeout(r, 900));
    const sw = d.documentElement.scrollWidth;
    const wide = sw > w ? [...d.querySelectorAll('body *')].filter((e) => {
      const r = e.getBoundingClientRect();
      return r.right > w + 1 && r.width > 0 && win.getComputedStyle(e).position !== 'fixed';
    }).slice(0, 4).map((e) => e.tagName.toLowerCase() + (e.className ? '.' + String(e.className).trim().split(/\s+/).join('.') : '')) : [];
    const broken = [...d.querySelectorAll('img')].filter((i) => i.complete && i.naturalWidth === 0 && !i.src.startsWith('data:')).map((i) => i.currentSrc || i.src);
    const toggles = [...d.querySelectorAll('.bricks-mobile-menu-toggle, .brxe-nav-nested > .brxe-toggle, .brxe-nav-nested .brx-toggle-div')];
    const toggleShown = toggles.some((t) => t.getBoundingClientRect().width > 0 && win.getComputedStyle(t).display !== 'none');
    const line = [`${w}px ${p}`];
    if (sw > w) line.push(`OVERFLOW scrollWidth=${sw}: ${wide.join(', ')}`);
    if (broken.length) line.push(`BROKEN IMG ${broken.join(', ')}`);
    if (lazyFold.length) line.push(`LAZY ABOVE FOLD ${lazyFold.join(', ')}`);
    line.push(toggles.length ? `menu toggle ${toggleShown ? 'shown' : 'hidden'}` : 'no mobile menu toggle found');
    if (w === WIDTHS[0]) {
      const c = contrast(d, win);
      line.push(`contrast ${c.join('\n    ')}`);
    }
    out.push(line.join(' | '));
    f.remove();
  }
}
out.join('\n');
