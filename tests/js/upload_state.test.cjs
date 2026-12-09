const test = require("node:test");
const assert = require("node:assert/strict");
const S = require("../../web/portal/upload_state.js");

const a = { name: "a.txt", size: 10 };
const b = { name: "b.txt", size: 20 };
const sa = { original_name: "a.txt", size_bytes: 10, id: 1 };
const sb = { original_name: "b.txt", size_bytes: 20, id: 2 };

test("two attachments both succeed", () => {
  let pending = S.addPending([], a);
  pending = S.addPending(pending, b);
  pending = S.removePending(pending, a);
  pending = S.removePending(pending, b);
  assert.deepEqual(S.summarize(pending, [sa, sb]), {
    serverCount: 2, remaining: [], remainingCount: 0, complete: true,
  });
});

test("two attachments both fail: nothing is shown as complete", () => {
  let pending = S.addPending(S.addPending([], a), b);
  const s = S.summarize(pending, []);
  assert.equal(s.complete, false);
  assert.equal(s.remainingCount, 2);
});

test("retry: one succeeds, one fails again", () => {
  let pending = S.addPending(S.addPending([], a), b);
  pending = S.removePending(pending, a);           // a succeeded
  const s = S.summarize(pending, [sa]);            // server has a only
  assert.equal(s.complete, false);
  assert.deepEqual(s.remaining.map((x) => x.name), ["b.txt"]);
});

test("retry the remaining failure and then everything is complete", () => {
  let pending = S.addPending([], b);
  pending = S.removePending(pending, b);
  const s = S.summarize(pending, [sa, sb]);
  assert.equal(s.complete, true);
  assert.equal(s.serverCount, 2);
});

test("after refresh server files stay truth and pending still prompts", () => {
  const pending = S.addPending([], b);             // browser kept only b
  const s = S.summarize(pending, [sa]);            // server only has a
  assert.equal(s.complete, false);
  assert.deepEqual(s.remaining.map((x) => x.name), ["b.txt"]);
  assert.equal(s.serverCount, 1);
});

test("a pending entry matching a server row is treated as uploaded", () => {
  const pending = S.addPending([], a);
  const s = S.summarize(pending, [sa]);
  assert.equal(s.remainingCount, 0);
  assert.equal(s.complete, true);
});

test("adding the same file twice keeps a single pending entry", () => {
  const pending = S.addPending(S.addPending([], a), a);
  assert.equal(pending.length, 1);
});

test("keyOf understands both browser files and server rows", () => {
  assert.equal(S.keyOf(a), S.keyOf(sa));
  assert.equal(S.keyOf({ name: "x", size: 0 }), "x|0");
});
