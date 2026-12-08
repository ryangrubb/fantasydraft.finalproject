// Usage: NODE_PATH=$(npm root -g) node tests/e2e/smoke.js <built-html-path>
// BK_SMOKE_YEAR chooses the season for later checks (default 2099).
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { chromium } = require('playwright');

const htmlPath = process.argv[2];
if (!htmlPath) {
  console.error('usage: node tests/e2e/smoke.js <html-path>');
  process.exit(2);
}
const abs = path.resolve(htmlPath);
const year = Number(process.env.BK_SMOKE_YEAR || 2099);

(async () => {
  assert.ok(fs.existsSync(abs), `built game not found: ${abs}`);
  const browser = await chromium.launch();
  try {
    const page = await browser.newPage();
    const errors = [];
    page.on('pageerror', (e) => errors.push(String(e)));
    await page.goto('file://' + abs);
    await page.locator('#passages h1').waitFor();
    assert.equal((await page.locator('#passages h1').innerText()).toUpperCase(), 'BALL KNOWLEDGE');
    assert.deepEqual(errors, []);
    console.log(`smoke ok (${path.basename(abs)}, season ${year})`);
  } finally {
    await browser.close();
  }
})().catch((e) => {
  console.error('smoke FAILED:', e.message);
  process.exit(1);
});
