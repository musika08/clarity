// Run with: node --test tests/frontend
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { amdLine, statusLine, MODEL_LABELS } from '../../src/view.ts';

test('amdLine for driver, folder and missing files', () => {
  assert.equal(amdLine({ found: true, version: '2.4.0.4370', source: 'auto', message: '' }),
    'AMD FSR 4 files: found (driver 2.4.0.4370)');
  assert.equal(amdLine({ found: true, version: '2.4.0.4370', source: 'folder', message: '' }),
    'AMD FSR 4 files: found (2.4.0.4370)');
  assert.equal(amdLine({ found: false, version: '', source: 'auto', message: 'x' }),
    'AMD FSR 4 files: not found, pick folder');
});

test('statusLine for each state', () => {
  assert.equal(statusLine({ status: 'not_installed', model: 'lite', frame_gen: true }), 'Not installed');
  assert.equal(statusLine({ status: 'needs_reinstall', model: 'lite', frame_gen: true }), 'Needs reinstall');
  assert.equal(statusLine({ status: 'installed', model: 'lite', frame_gen: true }), 'Lite, frame gen on');
  assert.equal(statusLine({ status: 'installed', model: 'standard', frame_gen: false }), 'Standard, frame gen off');
});

test('model labels', () => {
  assert.deepEqual(MODEL_LABELS, { lite: 'Lite', standard: 'Standard', auto: 'Auto' });
});

import { anticheatLine, ONLINE_NOTE } from '../../src/view.ts';

test('anti-cheat warning text', () => {
  assert.equal(anticheatLine('Easy Anti-Cheat'),
    'This game uses Easy Anti-Cheat. OptiScaler can get your account banned in online play. Only install it if you play this game offline.');
  assert.equal(anticheatLine(''), '');
  assert.equal(ONLINE_NOTE, "Don't use OptiScaler in online games: anti-cheat can ban accounts that use it, even when Clarity shows no warning.");
});

import { SUPPORT_URL, SUPPORT_LABEL } from '../../src/view.ts';

test('support link', () => {
  assert.equal(SUPPORT_URL, 'https://ko-fi.com/musika');
  assert.equal(SUPPORT_LABEL, 'Support Musika on Ko-fi');
});


import { modelOptions } from '../../src/view.ts';

test('amdLine says Standard only without the Vulkan file', () => {
  assert.equal(amdLine({ found: true, version: '2.4.0.4541', source: 'auto', message: '', lite: false, note: '' }),
    'AMD FSR 4 files: found (driver 2.4.0.4541), Standard model only');
  assert.equal(amdLine({ found: true, version: '2.4.0.4541', source: 'auto', message: '', lite: true, note: '' }),
    'AMD FSR 4 files: found (driver 2.4.0.4541)');
});

test('modelOptions keeps only allowed models, in order', () => {
  assert.deepEqual(modelOptions(['standard']).map((o) => o.data), ['standard']);
  assert.deepEqual(modelOptions(['lite', 'standard', 'auto']).map((o) => o.label), ['Lite', 'Standard', 'Auto']);
});
