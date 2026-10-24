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
