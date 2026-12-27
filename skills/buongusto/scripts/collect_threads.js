// Collects the user's saved posts from https://www.threads.com/saved, in a browser where the user is already signed in.
// It only reads what the page has loaded: it makes no request of its own. Results pile up in window.__refs.
//
// Use (see references/sources.md):
//   1. run this file in the page once per page load; ready: false means the user has to sign in;
//   2. window.__known = new Set([...])   <- output of `taste.py known threads`
//   3. await window.__run(30000)         <- repeat until done is true
//   4. await window.__show('<id>')       <- brings a post back on screen, to look at its pictures before tagging
//   5. JSON.stringify(window.__export(0, 30)), then 30-60... -> JSON file -> `taste.py import --source threads`
//
// Picture addresses are left out on purpose: they are tied to the session and stop working after a while.
(() => {
  const here = () => location.pathname.replace(/\/$/, '') === '/saved';
  const POST = '[data-pressable-container="true"]';
  const LIMIT = 100;      // posts in one session
  const ENOUGH_KNOWN = 5; // the order of the page is not documented: one known post is not proof that the rest is old
  window.__refs = window.__refs || {};
  window.__known = window.__known || new Set();
  const met = new Set(); // known posts seen in this session
  let stale = 0, still = 0; // steps in a row without new posts, and without moving

  const wait = ms => new Promise(r => setTimeout(r, ms));
  const idOf = a => (a.getAttribute('href') || '').match(/^\/@([^/]+)\/post\/([^/?]+)/);
  const outer = () => [...document.querySelectorAll(POST)].filter(c => !c.parentElement.closest(POST)); // not the quoted ones
  const linkOf = c => {
    const time = c.querySelector('time');
    return (time && time.closest('a[href*="/post/"]')) || c.querySelector('a[href*="/post/"]');
  };

  // The words of the post itself: no author, date, topic, counters, buttons, nor the text of a quoted post.
  const textOf = c => {
    const spans = [...c.querySelectorAll('span[dir="auto"]')].filter(s =>
      s.closest(POST) === c && !s.closest('a, [role="button"], button') && !s.querySelector('time') &&
      !(s.parentElement.closest('span[dir="auto"]') && c.contains(s.parentElement.closest('span[dir="auto"]'))));
    return spans.map(s => {
      const copy = s.cloneNode(true);
      copy.querySelectorAll('[role="button"], button').forEach(b => b.remove());
      copy.querySelectorAll('br').forEach(b => b.replaceWith('\n'));
      return copy.textContent.trim().replace(/\s+\d+\/\d+$/, ''); // the "1/2" of a series of posts
    }).filter(t => t && !/^[\d.,/\sKM]+$/.test(t)).join('\n');
  };

  // Outside links, without the redirect and the tracking that Threads adds.
  const linksOf = c => [...new Set([...c.querySelectorAll('a[href^="http"]')].map(a => {
    try {
      let u = new URL(a.href);
      if (/^l\.(threads|instagram)\.com$/.test(u.hostname)) u = new URL(u.searchParams.get('u'));
      if (/(^|\.)(threads|instagram)\.(com|net)$/.test(u.hostname) || !/^https?:$/.test(u.protocol)) return null;
      for (const k of [...u.searchParams.keys()]) if (/^(utm_.*|fbclid|igshid?|xmt|slof|si)$/.test(k)) u.searchParams.delete(k);
      return u.href; // the rest of the address counts: a YouTube video is only its ?v=
    } catch (e) { return null; }
  }).filter(Boolean))];

  window.__collect = () => {
    let added = 0;
    for (const c of here() ? outer() : []) { // sent elsewhere, the posts on screen are not the saved ones
      const a = linkOf(c), m = a && idOf(a);
      if (!m) continue;
      const [, handle, id] = m;
      if (window.__known.has(id)) { met.add(id); continue; }
      const total = Object.keys(window.__refs).length;
      if (window.__refs[id] || total >= LIMIT) continue;
      const time = c.querySelector('time');
      window.__refs[id] = {
        id, handle, order: total, text: textOf(c), links: linksOf(c),
        created: time ? (time.getAttribute('datetime') || '').slice(0, 10) : '',
        video: !!c.querySelector('video'),
        pictures: [...c.querySelectorAll('img')].filter(i => i.closest(POST) === c && i.getBoundingClientRect().width > 150).length,
      };
      added++;
    }
    return { total: Object.keys(window.__refs).length, added, hitKnown: met.size };
  };

  // One step: scroll almost a screen, then wait 1.8-3 s, the pace of a person reading.
  window.__step = async () => {
    window.scrollBy(0, window.innerHeight * 0.85);
    await wait(1800 + Math.random() * 1200);
    return window.__collect();
  };

  // Several steps within ms milliseconds (browser tools often stop a script after 45 s).
  window.__run = async (ms = 30000) => {
    const t0 = Date.now();
    let last = window.__collect(), steps = 0;
    const why = () => !here() ? 'left the page' : last.total >= LIMIT ? 'limit'
      : last.hitKnown >= ENOUGH_KNOWN ? 'known' : still >= 5 || stale >= 15 ? 'end of the page' : '';
    while (!why() && Date.now() - t0 < ms) {
      const before = last.total + last.hitKnown, y = window.scrollY;
      last = await window.__step(); steps++;
      stale = last.total + last.hitKnown === before ? stale + 1 : 0;
      still = stale && window.scrollY === y ? still + 1 : 0; // a slow page gets more time
    }
    return { ...last, steps, done: !!why(), why: why() };
  };

  // The page forgets posts far from the screen: look further down first, then again from the top.
  window.__show = async (id, ms = 30000) => {
    const t0 = Date.now();
    const find = () => outer().find(c => { const a = linkOf(c), m = a && idOf(a); return m && m[2] === id; });
    let post = find(), again = false;
    while (!post && Date.now() - t0 < ms) {
      const y = window.scrollY;
      window.scrollBy(0, window.innerHeight * 0.85);
      await wait(900);
      if (window.scrollY === y) {
        if (again) break;
        again = true; window.scrollTo(0, 0); await wait(900);
      }
      post = find();
    }
    if (!post) return false;
    post.scrollIntoView({ block: 'start' });
    window.scrollBy(0, -80); // the page has a bar on top
    await wait(1200);
    return true;
  };

  // Ready for `taste.py import`. Add the tags to each post before importing.
  window.__export = (from, to) => Object.values(window.__refs)
    .sort((a, b) => a.order - b.order).slice(from, to)
    .map(r => ({
      id: r.id, url: `https://www.threads.com/@${r.handle}/post/${r.id}`, author: r.handle, handle: '@' + r.handle,
      text: r.text.slice(0, 700), created: r.created, video: r.video, pictures: r.pictures, links: r.links.slice(0, 4),
    }));

  return { ready: here(), total: Object.keys(window.__refs).length, known: window.__known.size };
})()
