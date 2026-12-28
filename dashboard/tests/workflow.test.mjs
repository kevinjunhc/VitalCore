import assert from 'node:assert/strict';
import test from 'node:test';
import { actionsOf, isPending, lastAlertMinute, onsetOf, statusOf, toCsv, waiting } from '../lib/workflow.ts';

const key = { scenario: 'e', scheme: 'V2', pid: 1, onset: 10 };
const act = (o) => ({ id: 1, ...key, t: 15, score: 50, kind: 'atendida', ...o });

test('inicio del episodio y última alerta', () => {
  assert.equal(onsetOf([0, 1, 1, 0, 2, 2], 5), 4);
  assert.equal(onsetOf([1, 1], 1), 0);
  assert.equal(lastAlertMinute([[3, 6], [9, 12]], 10), 10);
  assert.equal(lastAlertMinute([[3, 6]], 8), 5);
  assert.equal(lastAlertMinute([[3, 6]], 2), -1);
});

test('una acción solo vale desde su minuto y para su episodio', () => {
  const log = [act()];
  assert.equal(actionsOf(log, key, 14).length, 0);
  assert.equal(actionsOf(log, key, 15).length, 1);
  for (const o of [{ onset: 40 }, { pid: 2 }, { scheme: 'R1' }, { scenario: 'x' }]) {
    assert.equal(actionsOf(log, { ...key, ...o }, 99).length, 0);
  }
});

test('estados: nueva, atendida, escalada, empeoró y reabierta', () => {
  assert.equal(statusOf([], 50), 'nueva');
  assert.equal(statusOf([act()], 50), 'atendida');
  assert.equal(statusOf([act()], 40), 'atendida');
  assert.equal(statusOf([act()], 65), 'empeoro');
  assert.ok(isPending('empeoro') && !isPending('escalada'));
  assert.equal(statusOf([act(), act({ id: 2, kind: 'escalada' })], 50), 'escalada');
  assert.equal(statusOf([act(), act({ id: 2, kind: 'reabierta' })], 50), 'nueva');
});

test('espera: desde el inicio, desde la reapertura o desde que empeoró', () => {
  const score = Array(40).fill(50);
  assert.equal(waiting([], score, 10, 22), 12);
  assert.equal(waiting([act()], score, 10, 22), 0);
  assert.equal(waiting([act({ kind: 'reabierta' })], score, 10, 22), 7);
  score.fill(65, 20);
  assert.equal(waiting([act()], score, 10, 22), 2);
});

test('csv con comillas escapadas', () => {
  const csv = toCsv([act({ to: 'a "b"' })], (t) => `m${t}`, (p) => `Cama ${p}`);
  assert.match(csv, /"Cama 1","m10","m15","5","atendida","a ""b"""/);
});
