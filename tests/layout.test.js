const test = require('node:test');
const assert = require('node:assert/strict');
const { tipLeft, popPosition } = require('../layout.js');

test('tooltip sits 70px past the bar', () => {
  assert.equal(tipLeft(300, 100, 1000), 270);
});

test('tooltip pulls back from the right edge, never past the left', () => {
  assert.equal(tipLeft(950, 0, 1000), 736);
  assert.equal(tipLeft(200, 0, 100), 0);
});

test('popup centers under the reference', () => {
  assert.deepEqual(popPosition({ left: 500, top: 100, bottom: 120 }, 200, 100, 1000, 800), { x: 400, y: 128 });
});

test('popup stays 12px inside the viewport sideways', () => {
  assert.equal(popPosition({ left: 5, top: 100, bottom: 120 }, 200, 100, 1000, 800).x, 12);
  assert.equal(popPosition({ left: 990, top: 100, bottom: 120 }, 200, 100, 1000, 800).x, 788);
});

test('popup flips above when there is no room below', () => {
  assert.equal(popPosition({ left: 500, top: 700, bottom: 720 }, 200, 100, 1000, 800).y, 592);
  assert.equal(popPosition({ left: 500, top: 50, bottom: 760 }, 200, 100, 1000, 800).y, 8);
});

test('the current section is the last one past the line', () => {
  const { currentSection } = require('../layout.js');
  assert.equal(currentSection([-900, -200, 150, 800], 300), 2);
  assert.equal(currentSection([300, 900], 300), 0);
  assert.equal(currentSection([500, 900], 300), 0);   // nothing past yet: Overview
});
