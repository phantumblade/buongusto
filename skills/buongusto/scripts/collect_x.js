// Collects the user's X likes from https://x.com/i/history/likes, in a browser where the user is already signed in.
// It only reads what the page has loaded: it makes no request of its own. Results pile up in window.__refs.
//
// Use (see references/sources.md):
//   1. run this file in the page once per page load;
//   2. window.__known = new Set([...])   <- output of `taste.py known-x`
//   3. await window.__run(30000)         <- repeat until hitKnown > 0 or stale stays high
//   4. JSON.stringify(window.__export(0, 65)), then 65-130... -> JSON file -> `taste.py import-x`
(() => {
  window.__refs = window.__refs || {};
  window.__known = window.__known || new Set();

  window.__collect = () => {
    let added = 0, hitKnown = 0, order = Object.keys(window.__refs).length;
    for (const a of document.querySelectorAll('article')) {
      if (a.parentElement && a.parentElement.closest('article')) continue; // a post quoted inside another one
      const statusHrefs = [...a.querySelectorAll('a[href*="/status/"]')]
        .map(x => x.getAttribute('href'))
        .filter(h => /^\/[^/]+\/status\/\d+$/.test(h));
      if (!statusHrefs.length) continue;
      const [, handle, , id] = statusHrefs[0].split('/');
      if (window.__known.has(id)) { hitKnown++; continue; }
      if (window.__refs[id]) continue;
      const lines = a.innerText.split('\n');
      const textEl = a.querySelector('div[lang]');
      const photos = [...new Set([...a.querySelectorAll('img')].map(i => i.src)
        .filter(s => s.includes('pbs.twimg.com/media/')))];
      const video = a.querySelector('video');
      const links = [...new Set([...a.querySelectorAll('a[href^="http"]')].map(x => x.href)
        .filter(h => !/x\.com|twitter\.com/.test(new URL(h).hostname) || h.includes('t.co')))];
      const quoted = [...new Set(statusHrefs.slice(1).map(h => h.split('/')[3]))].filter(q => q !== id);
      window.__refs[id] = {
        id, handle, name: lines[0] || handle, text: textEl ? textEl.innerText : '', photos,
        poster: video ? (video.getAttribute('poster') || '') : '',
        links, quoted, truncated: /Mostra altro|Show more/.test(a.innerText),
        order: order++, seen: new Date().toISOString(),
      };
      added++;
    }
    return { total: Object.keys(window.__refs).length, added, hitKnown };
  };

  // One step: scroll almost a screen, then wait 1.8-3 s, the pace of a person reading.
  window.__step = async () => {
    window.scrollBy(0, window.innerHeight * 0.85);
    await new Promise(r => setTimeout(r, 1800 + Math.random() * 1200));
    return window.__collect();
  };

  // Several steps within ms milliseconds (browser tools often stop a script after 45 s).
  window.__run = async (ms = 30000) => {
    let last; const t0 = Date.now(); let stale = 0, steps = 0;
    while (Date.now() - t0 < ms) {
      const before = Object.keys(window.__refs).length;
      last = await window.__step(); steps++;
      stale = (last.total === before) ? stale + 1 : 0;
      if (stale >= 12 || last.hitKnown) break;
    }
    return { ...last, steps, stale };
  };

  // Compact export (media addresses are shortened; taste.py rebuilds them).
  window.__export = (from, to) => Object.values(window.__refs)
    .sort((a, b) => a.order - b.order).slice(from, to)
    .map(r => {
      const o = {
        id: r.id, handle: r.handle, name: r.name.slice(0, 40), text: r.text.slice(0, 700),
        photos: r.photos.slice(0, 4).map(p => p.replace(/&name=\w+/, '').replace('https://pbs.twimg.com/media/', '')),
        poster: r.poster.replace('https://pbs.twimg.com/', ''), links: r.links.slice(0, 4), quoted: r.quoted,
      };
      if (r.truncated) o.truncated = true;
      return o;
    });

  return { ready: true, total: Object.keys(window.__refs).length, known: window.__known.size };
})()
