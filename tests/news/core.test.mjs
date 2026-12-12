import test from 'node:test';
import assert from 'node:assert/strict';
import core from '../../news/news-core.js';

const { escapeAndBold, pickLang } = core;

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
