"use strict";
/* Storage precondition, request-scoped inflight, and mid-flight failure tests. */
const test = require("node:test");
const assert = require("node:assert/strict");
const path = require("node:path");
const US = require(path.join(__dirname, "..", "..", "web", "portal", "upload_state.js"));

const NO = "GEI-A";
const NO2 = "GEI-B";
const A = "a".repeat(64);
const B = "b".repeat(64);
const C = "c".repeat(64);
const meta = (name, size, sha) => ({ name, size, sha256: sha });
const srv = (name, size, sha) => ({ original_name: name, size_bytes: size, sha256: sha });

function store(opts = {}) {
  const data = new Map();
  let sets = 0;
  return {
    sets: () => sets,
    getItem(k) {
      if (opts.readNull) return null;
      return data.has(k) ? data.get(k) : null;
    },
    setItem(k, v) {
      sets += 1;
      if (opts.failAll || (opts.failAfter && sets > opts.failAfter)) throw new Error("quota");
      data.set(k, v);
    },
    removeItem(k) { data.delete(k); },
  };
}

test("initial pending write failure aborts before any upload request", async () => {
  let posted = 0;
  const r = await US.runUploads({
    requestNo: NO, store: store({ failAll: true }), post: () => { posted += 1; return Promise.resolve({}); },
    items: [{ meta: meta("a", 1, A) }, { meta: meta("b", 2, B) }],
  });
  assert.equal(posted, 0);
  assert.equal(r.aborted, true);
  assert.notEqual(r.status, "ok");
});

test("initial write succeeds but read-back verification fails: abort", async () => {
  let posted = 0;
  const r = await US.runUploads({
    requestNo: NO, store: store({ readNull: true }), post: () => { posted += 1; return Promise.resolve({}); },
    items: [{ meta: meta("a", 1, A) }],
  });
  assert.equal(posted, 0);
  assert.equal(r.aborted, true);
  assert.equal(r.status, "mismatch");
});

test("two files: first succeeds, second fails, only the failed hash stays", async () => {
  const st = store();
  const r = await US.runUploads({
    requestNo: NO, store: st,
    post: (m) => (m.sha256 === B ? Promise.reject(new Error("boom")) : Promise.resolve({})),
    items: [{ meta: meta("a", 1, A) }, { meta: meta("b", 2, B) }],
  });
  assert.equal(r.posted, 2);
  assert.deepEqual(r.pending.map((x) => x.sha256), [B]);
  assert.equal(US.summarize(r.pending, [srv("a", 1, A)], r.status).complete, false);
});

test("pending update failure mid-flight stops uploads and cannot complete", async () => {
  const st = store({ failAfter: 1 }); // initial write ok, next write fails
  let posted = 0;
  const r = await US.runUploads({
    requestNo: NO, store: st,
    post: () => { posted += 1; return Promise.resolve({}); },
    items: [{ meta: meta("a", 1, A) }, { meta: meta("b", 2, B) }, { meta: meta("c", 3, C) }],
  });
  assert.equal(posted, 1); // remaining uploads stopped
  assert.notEqual(r.status, "ok");
  assert.equal(US.summarize(r.pending, [srv("a", 1, A)], r.status).complete, false);
});

test("refresh with an unconfirmable state never reads as complete", () => {
  assert.equal(US.summarize([], [srv("a", 1, A)], "unavailable").complete, false);
  assert.equal(US.summarize([], [srv("a", 1, A)], "corrupt").complete, false);
});

test("same request + same SHA: concurrent clicks post once", async () => {
  const inflight = {};
  let posted = 0;
  const post = () => new Promise((res) => setTimeout(() => { posted += 1; res({}); }, 15));
  const cfg = { requestNo: NO, store: store(), inflight, post, items: [{ meta: meta("a", 1, A) }] };
  await Promise.all([US.runUploads(cfg), US.runUploads(cfg)]);
  assert.equal(posted, 1);
});

test("different requests may upload the same bytes independently", async () => {
  const inflight = {};
  let posted = 0;
  const post = () => new Promise((res) => setTimeout(() => { posted += 1; res({}); }, 10));
  await Promise.all([
    US.runUploads({ requestNo: NO, store: store(), inflight, post, items: [{ meta: meta("a", 1, A) }] }),
    US.runUploads({ requestNo: NO2, store: store(), inflight, post, items: [{ meta: meta("a", 1, A) }] }),
  ]);
  assert.equal(posted, 2);
});

test("inflight markers are released after success and after failure", async () => {
  const inflight = {};
  await US.runUploads({ requestNo: NO, store: store(), inflight, post: () => Promise.resolve({}), items: [{ meta: meta("a", 1, A) }] });
  assert.deepEqual(Object.keys(inflight), []);
  await US.runUploads({
    requestNo: NO, store: store(), inflight,
    post: () => Promise.reject(new Error("x")), items: [{ meta: meta("b", 2, B) }],
  });
  assert.deepEqual(Object.keys(inflight), []);
});

test("one request's inflight marker does not block another request", async () => {
  const inflight = { [NO + "|" + A]: true };
  let posted = 0;
  const r = await US.runUploads({
    requestNo: NO2, store: store(), inflight,
    post: () => { posted += 1; return Promise.resolve({}); },
    items: [{ meta: meta("a", 1, A) }],
  });
  assert.equal(posted, 1);
  assert.equal(r.posted, 1);
});
