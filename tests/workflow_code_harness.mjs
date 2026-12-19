import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const workflow = JSON.parse(
  fs.readFileSync(path.join(root, 'workflows', 'porto-open-data-datasets.json'), 'utf8')
);
const node = workflow.nodes.find((item) => item.name === 'Filter new datasets and build digest');
assert.ok(node, 'workflow must contain the Code node');
const code = node.parameters.jsCode;
const rows = JSON.parse(fs.readFileSync(path.join(root, 'examples', 'real-run.json'), 'utf8'));

const settings = {
  query: '',
  maxResults: 10,
  organization: '',
  slackWebhookUrl: 'https://hooks.slack.com/services/REPLACE/WITH/YOUR/WEBHOOK',
};

function runCode(input, staticData, config = settings) {
  const $input = { all: () => input.map((json) => ({ json })) };
  const $getWorkflowStaticData = (scope) => {
    assert.equal(scope, 'global');
    return staticData;
  };
  const $ = (name) => {
    assert.equal(name, 'Set search settings');
    return { first: () => ({ json: config }) };
  };
  const fn = new Function('$input', '$getWorkflowStaticData', '$', code);
  return fn($input, $getWorkflowStaticData, $);
}

const first = rows[0];
const state = {};
let out = runCode(rows, state);
assert.equal(out.length, 1);
assert.equal(out[0].json.count, 5);
assert.equal(out[0].json.subject, 'Porto open data alert: 5 new datasets');
assert.equal(out[0].json.query, '');
assert.equal(out[0].json.organization, '');
assert.equal(out[0].json.slackWebhookUrl, settings.slackWebhookUrl);
assert.equal(out[0].json.datasets[0].dataset_id, first.id);
assert.equal(out[0].json.datasets[0].name, 'condicionamentos-nao-programados');
assert.equal(out[0].json.datasets[0].title, 'Condicionamentos não programados');
assert.equal(out[0].json.datasets[0].publisher, 'Município do Porto');
assert.equal(out[0].json.datasets[0].publisher_slug, 'municipio-do-porto');
assert.equal(out[0].json.datasets[0].tag, 'Condicionamentos');
assert.equal(out[0].json.datasets[0].resource_name, 'Condicionamento não programados');
assert.ok(out[0].json.datasets[0].resource_url.startsWith('https://dadosabertos.cm-porto.pt/dataset/'));
assert.equal(
  out[0].json.datasets[0].dataset_url,
  'https://dadosabertos.cm-porto.pt/dataset/condicionamentos-nao-programados'
);
assert.ok(out[0].json.datasets[0].description.includes('Câmara Municipal do Porto'));
assert.equal(out[0].json.datasets[0].dataset_type, 'dataset');
assert.equal(out[0].json.datasets[0].source, 'Porto Open Data');
assert.ok(out[0].json.datasets[0].scraped_at.startsWith('2026-12-18'));
assert.ok(out[0].json.digest.includes('Porto open data datasets: 5 new datasets'));
assert.ok(out[0].json.digest.includes('1. Condicionamentos não programados\nMunicípio do Porto | tag: Condicionamentos'));
assert.ok(out[0].json.digest.includes('\nResource: Condicionamento não programados (https://dadosabertos.cm-porto.pt/'));
assert.ok(out[0].json.digest.includes('\nhttps://dadosabertos.cm-porto.pt/dataset/condicionamentos-nao-programados'));
assert.ok(out[0].json.digest.includes('Powered by https://apify.com/benthepythondev/porto-open-data-scraper'));
assert.ok(state.portoOpenDataSeen[first.id]);

// Second run with the same rows returns no items, so downstream nodes are skipped.
assert.deepEqual(runCode(rows, state), []);

// Publisher filter matches organization_title or organization_name case-insensitively.
out = runCode(rows, {}, { ...settings, organization: 'stcp' });
assert.equal(out.length, 1);
assert.equal(out[0].json.count, 1);
assert.equal(out[0].json.datasets[0].title, 'Horários, paragens e rotas da STCP');
assert.ok(out[0].json.datasets[0].publisher.startsWith('STCP'));

out = runCode(rows, {}, { ...settings, organization: 'municipio-do-porto' });
assert.equal(out.length, 1);
assert.equal(out[0].json.count, 4);

// The Actor's empty-result marker, malformed rows and wrapped arrays are handled.
assert.deepEqual(runCode([{ status: 'no_results' }], {}), []);
assert.deepEqual(runCode([], {}), []);
assert.deepEqual(runCode([{ error: { type: 'run-failed' } }], {}), []);
out = runCode([[{ ...first, id: 'wrapped-id' }]], {});
assert.equal(out.length, 1);
assert.equal(out[0].json.count, 1);
out = runCode([first, first], {});
assert.equal(out[0].json.count, 1);

// Missing publisher, title and urls fall back cleanly.
out = runCode([{ id: 'fallback-id', name: 'fallback-name' }], {});
assert.equal(out[0].json.datasets[0].publisher, 'Unknown organization');
assert.equal(out[0].json.datasets[0].title, 'fallback-name');
assert.equal(out[0].json.datasets[0].dataset_url, 'https://dadosabertos.cm-porto.pt/dataset/fallback-name');

// Malformed http://https:// URLs are repaired.
out = runCode(
  [{ ...first, id: 'url-id', url: 'http://https://dadosabertos.cm-porto.pt/dataset/x', resources_url: 'http://https://example.pt/file.csv' }],
  {}
);
assert.equal(out[0].json.datasets[0].dataset_url, 'https://dadosabertos.cm-porto.pt/dataset/x');
assert.equal(out[0].json.datasets[0].resource_url, 'https://example.pt/file.csv');

// Seen IDs older than 30 days are pruned and may alert again.
const oldState = {
  portoOpenDataSeen: {
    [first.id]: Date.now() - 40 * 24 * 60 * 60 * 1000,
    stale: Date.now() - 40 * 24 * 60 * 60 * 1000,
  },
};
out = runCode([first], oldState);
assert.equal(out[0].json.count, 1);
assert.ok(!('stale' in oldState.portoOpenDataSeen));
assert.ok(oldState.portoOpenDataSeen[first.id] > Date.now() - 60 * 1000);

console.log('workflow code harness: all checks passed');
