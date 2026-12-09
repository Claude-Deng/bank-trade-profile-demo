"use strict";
/* Attachment state: content-addressed identity + storage-failure safety.
 * Run with: node --test tests/js/upload_state.test.cjs
 */
const test = require("node:test");
const assert = require("node:assert/strict");
const path = require("node:path");

const US = require(path.join(__dirname, "..", "..", "web", "portal", "upload_state.js"));

function meta(name, size, sha) { return { name, size, sha256: sha }; }
function server(name, size, sha) { return { original_name: name, size_bytes: size, sha256: sha }; }

function fakeStore(opts) {
  opts = opts || {};
  const data = new Map();
  return {
    failSet: !!opts.failSet,
    raw: opts.raw || null,
    getItem(k) {
      if (this.raw !== null && k.indexOf("gei_cs_pending:") === 0) return this.raw;
      return data.has(k) ? data.get(k) : null;
    },
    setItem(k, v) {
      if (this.failSet) throw new Error("QuotaExceededError");
      data.set(k, v);
    },
    removeItem(k) { data.delete(k); },
    dump() { return Object.fromEntries(data); },
  };
}

const NO = "GEI-TEST-0001";
const A = "a".repeat(64);
const B = "b".repeat(64);
const C = "c".repeat(64);

test("same name and size but different SHA-256 are different attachments", () => {
  let list = [];
  list = US.addPending(list, meta("report.pdf", 100, A));
  list = US.addPending(list, meta("report.pdf", 100, B));
  assert.equal(list.length, 2);
  assert.deepEqual(list.map((x) => x.sha256).sort(), [A, B]);
});

test("identical content is one attachment even with a different filename", () => {
  let list = [];
  list = US.addPending(list, meta("a.pdf", 100, A));
  list = US.addPending(list, meta("copy.pdf", 100, A));
  assert.equal(list.length, 1);
  const merged = US.mergeWithServer(list, [server("a.pdf", 100, A)]);
  assert.equal(merged.remaining.length, 0);
});

test("one success and one failure keeps only the failed file pending", () => {
  let pending = [meta("ok.pdf", 10, A), meta("bad.pdf", 20, B)];
  pending = US.removePending(pending, meta("ok.pdf", 10, A));
  const sum = US.summarize(pending, [server("ok.pdf", 10, A)], "ok");
  assert.equal(sum.remainingCount, 1);
  assert.equal(sum.remaining[0].sha256, B);
  assert.equal(sum.complete, false);
});

test("retrying the failed file succeeds and completes", () => {
  let pending = [meta("bad.pdf", 20, B)];
  pending = US.removePending(pending, meta("bad.pdf", 20, B));
  const sum = US.summarize(pending, [server("ok.pdf", 10, A), server("bad.pdf", 20, B)], "ok");
  assert.equal(sum.complete, true);
});

test("refresh restores the pending hashes from the store", () => {
  const store = fakeStore();
  US.savePending(store, NO, [meta("x.pdf", 5, C)]);
  const read = US.loadPending(store, NO);
  assert.equal(read.status, "ok");
  assert.equal(read.list[0].sha256, C);
});

test("storage write failure yields unavailable and never 'complete'", () => {
  const store = fakeStore({ failSet: true });
  const status = US.savePending(store, NO, [meta("x.pdf", 5, C)]);
  assert.equal(status, "unavailable");
  const sum = US.summarize([], [server("x.pdf", 5, C)], status);
  assert.equal(sum.complete, false);
});

test("corrupt stored data is reported, not treated as empty success", () => {
  const store = fakeStore({ raw: "{not-json" });
  const read = US.loadPending(store, NO);
  assert.equal(read.status, "corrupt");
  assert.equal(US.summarize(read.list, [server("x.pdf", 5, C)], read.status).complete, false);
});

test("pending entries without a fingerprint never count as uploaded", () => {
  const legacy = [{ name: "x.pdf", size: 5 }];
  const merged = US.mergeWithServer(legacy, [server("x.pdf", 5, C)]);
  assert.equal(merged.remaining.length, 1);
  assert.equal(US.unknownCount(merged.remaining), 1);
  assert.equal(US.summarize(legacy, [server("x.pdf", 5, C)], "ok").complete, false);
});

test("a server file with a different hash does not clear another pending file", () => {
  const list = US.mergeWithServer([meta("x.pdf", 5, B)], [server("x.pdf", 5, A)]);
  assert.equal(list.remaining.length, 1);
  assert.equal(list.remaining[0].sha256, B);
});

test("runUploads: partial failure keeps the failed hash, retry completes", async () => {
  const store = fakeStore();
  const calls = [];
  const post = (m) => {
    calls.push(m.sha256);
    return m.sha256 === B ? Promise.reject(new Error("boom")) : Promise.resolve({});
  };
  let r = await US.runUploads({
    requestNo: NO, store, post,
    items: [{ meta: meta("ok.pdf", 10, A) }, { meta: meta("bad.pdf", 20, B) }],
  });
  assert.equal(calls.length, 2);
  assert.deepEqual(r.pending.map((x) => x.sha256), [B]);
  assert.equal(US.summarize(r.pending, [server("ok.pdf", 10, A)], r.status).complete, false);

  r = await US.runUploads({ requestNo: NO, store, post: () => Promise.resolve({}), items: [{ meta: meta("bad.pdf", 20, B) }] });
  assert.equal(r.pending.length, 0);
  assert.equal(US.summarize(r.pending, [server("ok.pdf", 10, A), server("bad.pdf", 20, B)], r.status).complete, true);
});

test("runUploads: one File is posted per request (no multi-file parameter)", async () => {
  const store = fakeStore();
  const sizes = [];
  const post = (m, file) => { sizes.push(file && file.size); return Promise.resolve({}); };
  await US.runUploads({
    requestNo: NO, store, post,
    items: [{ meta: meta("a", 1, A), file: { size: 1 } }, { meta: meta("b", 2, B), file: { size: 2 } }],
  });
  assert.deepEqual(sizes, [1, 2]);
});

test("runUploads: a duplicate click does not submit the same bytes twice", async () => {
  const store = fakeStore();
  const inflight = {};
  let n = 0;
  const post = () => new Promise((resolve) => setTimeout(() => { n += 1; resolve({}); }, 10));
  const cfg = { requestNo: NO, store, inflight, post, items: [{ meta: meta("a", 1, A) }] };
  await Promise.all([US.runUploads(cfg), US.runUploads(cfg)]);
  assert.equal(n, 1);
});

test("runUploads: storage failure cannot produce a completed state", async () => {
  const store = fakeStore({ failSet: true });
  const r = await US.runUploads({ requestNo: NO, store, post: () => Promise.resolve({}), items: [{ meta: meta("a", 1, A) }] });
  assert.equal(r.status, "unavailable");
  assert.equal(US.summarize([], [server("a", 1, A)], r.status).complete, false);
});
