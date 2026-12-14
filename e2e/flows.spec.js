const { test, expect } = require('@playwright/test');

test('a ranking bar shows its parcel count and largest parcel', async ({ page }) => {
  await page.goto('/');
  await page.locator('#chart .row').first().click();
  await expect(page.locator('#tip')).toHaveCSS('opacity', '1');
  await expect(page.locator('#tip')).toContainText('901.6 acres across 581 parcels');
  await expect(page.locator('#tip')).toContainText('Largest: 475 W Meadow Rd');
});

test('Methods & data opens, closes with Escape and returns focus', async ({ page }) => {
  await page.goto('/');
  const open = page.locator('header .mopen');
  await open.click();
  await expect(page.locator('#methods')).toBeVisible();
  await expect(page.locator('.mclose')).toBeFocused();
  await page.keyboard.press('Escape');
  await expect(page.locator('#methods')).toBeHidden();
  await expect(open).toBeFocused();
});

test('#methods in the URL opens the dialog', async ({ page }) => {
  await page.goto('/#methods');
  await expect(page.locator('#methods')).toBeVisible();
});

test('the script listings load from scripts/', async ({ page }) => {
  await page.goto('/#methods');
  await page.locator('summary', { hasText: 'reproduce.py' }).first().click();
  await expect(page.locator('#repro')).toContainText('MERC_SQM_TO_ACRES');
  for (const id of ['#test', '#posm', '#tposm']) await expect(page.locator(id)).toContainText('import');
});

test('a footnote opens its note and jumps to the list', async ({ page }) => {
  await page.goto('/');
  await page.locator('#ref-area-1').click();  // in the header: no scroll needed
  const pop = page.locator('.fnpop');
  await expect(pop).toContainText('Note 1');
  await expect(pop).toContainText('13.61 sq mi');
  await pop.getByRole('button', { name: 'See all notes ↓' }).click();
  await expect(pop).toHaveCount(0);
  await expect(page.locator('#note-area')).toBeInViewport();
});

test('a footnote inside the dialog keeps it open @desktop', async ({ page }) => {
  await page.goto('/#methods');
  await page.locator('#ref-secant-1').click();  // scrolls into view first: the popup must survive that
  await expect(page.locator('.fnpop')).toContainText('sec(42.643°)');
  await expect(page.locator('#methods')).toBeVisible();
});

test('phone tables label each cell with its column', async ({ page }) => {
  await page.goto('/');
  await expect(page.locator('#m-check td').first()).toHaveAttribute('data-l', 'Owner');
});

test('scrolling the page closes a footnote popup', async ({ page }) => {
  await page.goto('/');
  await page.locator('#ref-area-1').click();
  await expect(page.locator('.fnpop')).toHaveCount(1);
  await page.waitForTimeout(500);
  await page.mouse.wheel(0, 400);
  await expect(page.locator('.fnpop')).toHaveCount(0);
});

test('the sidebar lists every section and marks the one on screen @desktop', async ({ page }) => {
  await page.setViewportSize({ width: 1280, height: 800 });
  await page.goto('/');
  const toc = page.locator('#toc');
  await expect(toc.locator('a')).toHaveCount(8);
  await expect(page.locator('#toc-toggle')).toBeHidden();
  await expect(toc.locator('a[aria-current="true"]')).toHaveText('Overview');
  await toc.getByRole('link', { name: 'Parking' }).click();
  await expect(toc.locator('a[aria-current="true"]')).toHaveText('Parking');
  const box = await toc.boundingBox();
  expect(box.y).toBeLessThan(40);   // still in view: it sticks
});

test('on a phone, a Sections button opens the list and picking one closes it', async ({ page, isMobile }) => {
  test.skip(!isMobile, 'phone layout');
  await page.goto('/');
  const toggle = page.locator('#toc-toggle');
  await expect(page.locator('#toc-list')).toBeHidden();
  await toggle.click();
  await expect(toggle).toHaveAttribute('aria-expanded', 'true');
  await page.locator('#toc-list').getByRole('link', { name: 'Parking' }).click();
  await expect(page.locator('#toc-list')).toBeHidden();
  await expect(page.locator('#toc-now')).toHaveText('Parking');
  await expect(toggle).toBeInViewport();
});
