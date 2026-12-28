import test from 'node:test';
import assert from 'node:assert/strict';
import core from '../../news/news-core.js';

const { escapeAndBold, pickLang, renderPost } = core;

// The cards news.js parses out of the hub root, keyed by slug.
const CARDS = {
  'geography-quiz': {
    title: 'Geography Quiz',
    thumb: '/assets/game-geography-quiz-icon.png',
    play: 'https://geography-quiz.freax.games/',
  },
  'tschau-sepp': {
    title: 'Tschau Sepp',
    thumb: '/assets/game-tschau-sepp-icon.png',
    play: 'https://tschau-sepp.freax.games/',
  },
};

const POST = {
  id: '2026-12-12-geo-gleiche-orte',
  date: '2026-12-12',
  game: 'geography-quiz',
  title: { de: 'Buchs, Buchs oder Buchs?', en: 'Buchs, Buchs or Buchs?' },
  text: { de: 'Neuer Modus mit **Gleichnamigen**.', en: 'New mode with **same names**.' },
  images: ['news/img/2026-12-12-geo.webp', 'news/img/2026-12-12-geo-2.webp'],
  video: 'https://www.youtube.com/watch?v=dQw4w9WgXcQ',
  play: 'https://geography-quiz.freax.games/?go=same-places',
};

test('escapes_html_then_bold', () => {
  assert.equal(escapeAndBold('<script>x</script> **neu**'),
    '&lt;script&gt;x&lt;/script&gt; <strong>neu</strong>');
  assert.equal(escapeAndBold('<img src=x onerror="alert(1)">'),
    '&lt;img src=x onerror=&quot;alert(1)&quot;&gt;');
  assert.equal(escapeAndBold('**a'), '**a');
  assert.equal(escapeAndBold('a & b'), 'a &amp; b');
  assert.equal(escapeAndBold(''), '');
  assert.equal(escapeAndBold(undefined), '');
});

test('pickLang', () => {
  assert.equal(pickLang('de-CH', null), 'de');
  assert.equal(pickLang('en-US', null), 'en');
  assert.equal(pickLang('fr', null), 'en');
  assert.equal(pickLang('en-US', 'de'), 'de');
  assert.equal(pickLang('de', 'xx'), 'de');
  assert.equal(pickLang('de-CH', 'en'), 'en');
  assert.equal(pickLang(undefined, null), 'en');
});

test('renders_post_anchor_title_and_text', () => {
  const html = renderPost(POST, 'de', CARDS);
  assert.match(html, /<article [^>]*id="2026-12-12-geo-gleiche-orte"/);
  assert.match(html, /class="[^"]*news-post/);
  assert.ok(html.includes('Buchs, Buchs oder Buchs?'), 'German title');
  assert.ok(!html.includes('Buchs, Buchs or Buchs?'), 'no English title in the de render');
  assert.ok(html.includes('Neuer Modus mit <strong>Gleichnamigen</strong>.'), 'bold text');
  assert.ok(html.includes('Geography Quiz'), 'game title from the card');
  assert.match(html, /<img[^>]+src="\/assets\/game-geography-quiz-icon\.png"/, 'card thumbnail');
  assert.match(html, /datetime="2026-12-12"/);
});

test('renders_english_title_and_text', () => {
  const html = renderPost(POST, 'en', CARDS);
  assert.ok(html.includes('Buchs, Buchs or Buchs?'), 'English title');
  assert.ok(html.includes('New mode with <strong>same names</strong>.'));
  assert.ok(!html.includes('Buchs, Buchs oder Buchs?'), 'no German title in the en render');
});

test('escapes_post_text_and_title', () => {
  const html = renderPost({
    ...POST,
    title: { de: '<b>Titel</b>', en: '<b>Title</b>' },
    text: { de: '<script>alert(1)</script>', en: 'x' },
  }, 'de', CARDS);
  assert.ok(html.includes('&lt;script&gt;alert(1)&lt;/script&gt;'), 'script shown literally');
  assert.ok(!html.includes('<script>'), 'no live script tag');
  assert.ok(html.includes('&lt;b&gt;Titel&lt;/b&gt;'), 'title escaped too');
});

test('renders_images_for_the_lightbox', () => {
  const html = renderPost(POST, 'de', CARDS);
  const imgs = html.match(/<img[^>]+data-lightbox[^>]*>/g) || [];
  assert.equal(imgs.length, 2, 'one <img> per post image');
  assert.match(html, /src="\/news\/img\/2026-12-12-geo\.webp"/);
  assert.match(html, /data-full="\/news\/img\/2026-12-12-geo\.webp"/, 'lightbox.js opens data-full');
});

test('renders_video_as_link_never_an_iframe', () => {
  const html = renderPost(POST, 'de', CARDS);
  assert.ok(!html.includes('<iframe'), 'no embedded player');
  assert.ok(html.includes('https://i.ytimg.com/vi/dQw4w9WgXcQ/hqdefault.jpg'), 'YouTube thumbnail');
  assert.match(html, /href="https:\/\/www\.youtube\.com\/watch\?v=dQw4w9WgXcQ"/);
});

test('play_link_prefers_the_post_then_the_card', () => {
  assert.match(renderPost(POST, 'de', CARDS),
    /href="https:\/\/geography-quiz\.freax\.games\/\?go=same-places"/);
  const noPlay = { ...POST };
  delete noPlay.play;
  assert.match(renderPost(noPlay, 'de', CARDS),
    /class="[^"]*news-post__play[^"]*"[^>]*href="https:\/\/geography-quiz\.freax\.games\/"/);
});

test('renders_post_for_unknown_game', () => {
  const bare = {
    id: '2026-11-01-hub-start',
    date: '2026-11-01',
    game: 'hub',
    title: { de: 'Neu hier', en: 'New here' },
    text: { de: 'Hallo.', en: 'Hello.' },
  };
  const html = renderPost(bare, 'en', CARDS);
  assert.match(html, /id="2026-11-01-hub-start"/);
  assert.ok(html.includes('Hello.'));
  assert.ok(!html.includes('<img'), 'no thumbnail and no images');
  assert.ok(!html.includes('ytimg'), 'no video block');
  assert.match(html, /href="https:\/\/freax\.games\/"/, 'play falls back to the hub');
});

// --- Task 3: seen state and the hub strip ---

const { readSeen, markSeen, hasSeenStore, unseenGames, renderTeaser } = core;

function fakeStorage(initial) {
  const data = Object.assign({}, initial);
  return {
    data,
    getItem: (k) => (k in data ? data[k] : null),
    setItem: (k, v) => { data[k] = String(v); },
  };
}

const THROWING = {
  getItem() { throw new Error('denied'); },
  setItem() { throw new Error('denied'); },
};

const TODAY = '2026-12-12';
// 10, 20 and 40 days before TODAY.
const AGED = [
  { id: 'a', date: '2026-12-02', game: 'tschau-sepp' },
  { id: 'b', date: '2026-11-22', game: 'geography-quiz' },
  { id: 'c', date: '2026-11-02', game: 'neon-pong' },
];

test('unseen_games_windows_are_30_days_stored_and_14_days_on_first_visit', () => {
  assert.deepEqual([...unseenGames(AGED, [], TODAY, true)].sort(),
    ['geography-quiz', 'tschau-sepp']);
  assert.deepEqual([...unseenGames(AGED, [], TODAY, false)], ['tschau-sepp']);
});

test('unseen_games_skips_seen_ids', () => {
  assert.deepEqual([...unseenGames(AGED, ['a'], TODAY, true)], ['geography-quiz']);
  assert.deepEqual([...unseenGames(AGED, ['a', 'b', 'c'], TODAY, true)], []);
});

test('unseen_games_never_returns_hub', () => {
  const posts = [{ id: 'h', date: TODAY, game: 'hub' }, { id: 'a', date: TODAY }];
  assert.deepEqual([...unseenGames(posts, [], TODAY, true)], []);
  assert.deepEqual([...unseenGames([], [], TODAY, true)], []);
  assert.deepEqual([...unseenGames(null, null, TODAY, true)], []);
});

test('seen_store_round_trip', () => {
  const store = fakeStorage();
  assert.deepEqual(readSeen(store), []);
  assert.equal(hasSeenStore(store), false);
  markSeen(store, ['a', 'b']);
  assert.deepEqual(readSeen(store).sort(), ['a', 'b']);
  assert.equal(hasSeenStore(store), true);
  markSeen(store, ['b', 'c']);
  assert.deepEqual(readSeen(store).sort(), ['a', 'b', 'c'], 'ids are merged, not replaced');
  markSeen(store, []);
  assert.deepEqual(readSeen(store).sort(), ['a', 'b', 'c']);
});

test('seen_store_survives_throwing_storage', () => {
  assert.deepEqual(readSeen(THROWING), []);
  assert.equal(hasSeenStore(THROWING), false);
  assert.doesNotThrow(() => markSeen(THROWING, ['a']));
  assert.deepEqual(readSeen(null), []);
  assert.doesNotThrow(() => markSeen(null, ['a']));
  assert.deepEqual(readSeen(fakeStorage({ 'gg-news-seen': 'not json' })), []);
  assert.deepEqual(readSeen(fakeStorage({ 'gg-news-seen': '{"a":1}' })), [],
    'a non-array value is ignored');
});

test('renders_teaser_for_the_hub_strip', () => {
  const html = renderTeaser(POST, 'de', CARDS);
  assert.match(html, /data-news-id="2026-12-12-geo-gleiche-orte"/);
  assert.match(html, /data-news-game="geography-quiz"/);
  assert.match(html, /href="\/news\/#2026-12-12-geo-gleiche-orte"/, 'title links to the post');
  assert.ok(html.includes('Buchs, Buchs oder Buchs?'));
  assert.ok(html.includes('Neuer Modus mit <strong>Gleichnamigen</strong>.'));
  assert.ok(html.includes('Geography Quiz'));
  assert.ok(!html.includes('<iframe'));
  assert.match(html, /class="[^"]*news-teaser__play[^"]*"[^>]*href="https:\/\/geography-quiz\.freax\.games\/\?go=same-places"/);

  const bare = { id: '2026-11-01-hub', date: '2026-11-01', game: 'hub',
                 title: { de: 'Hub', en: 'Hub' }, text: { de: 'Da.', en: 'There.' } };
  const plain = renderTeaser(bare, 'en', CARDS);
  assert.match(plain, /data-news-game="hub"/);
  assert.ok(plain.includes('There.'));
  assert.match(plain, /href="https:\/\/freax\.games\/"/);
});

test('beta_post_shows_the_beta_badge', () => {
  const { renderTeaser } = core;
  const beta = Object.assign({}, POST, { beta: true });
  const html = renderPost(beta, 'de', CARDS);
  assert.match(html, /class="badge badge--beta"/);
  assert.ok(html.includes('🧪 Beta'));
  assert.ok(!renderPost(POST, 'de', CARDS).includes('badge--beta'),
    'a normal post has no beta badge');
  assert.match(renderTeaser(beta, 'de', CARDS), /class="badge badge--beta"/);
  assert.ok(!renderTeaser(POST, 'de', CARDS).includes('badge--beta'));
});
