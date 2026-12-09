/* Pending-attachment bookkeeping for the customer portal (content-addressed).
 *
 * Identity is the SHA-256 of the file bytes. Names and sizes are display-only:
 * two files with the same name and size but different bytes are different
 * attachments, and identical bytes are the same attachment.
 *
 * Server file rows are the only truth for "uploaded". The browser only keeps
 * the hashes of files that have NOT been accepted yet, per request.
 */
(function (root, factory) {
  if (typeof module === "object" && module.exports) module.exports = factory();
  else root.GEIUploadState = factory();
})(typeof globalThis !== "undefined" ? globalThis : this, function () {
  "use strict";

  function shaOf(x) {
    if (!x) return "";
    var v = x.sha256 != null ? x.sha256 : x.content_hash;
    return v == null ? "" : String(v).toLowerCase();
  }

  function nameOf(x) {
    if (!x) return "";
    return String(x.name != null ? x.name : (x.original_name != null ? x.original_name : ""));
  }

  function sizeOf(x) {
    if (!x) return 0;
    var v = x.size != null ? x.size : x.size_bytes;
    return Number(v || 0);
  }

  function keyOf(x) { return shaOf(x); }

  function entry(item) {
    return { name: nameOf(item), size: sizeOf(item), sha256: shaOf(item) };
  }

  function addPending(list, item) {
    var sha = shaOf(item);
    var out = (list || []).slice();
    if (!sha) return out; // no identity: never guess
    if (!out.some(function (x) { return shaOf(x) === sha; })) out.push(entry(item));
    return out;
  }

  function removePending(list, item) {
    var sha = shaOf(item);
    if (!sha) return (list || []).slice();
    return (list || []).filter(function (x) { return shaOf(x) !== sha; });
  }

  /* Match pending hashes against server hashes. Entries without a hash cannot
   * be proven uploaded, so they stay (and are reported as unknown). */
  function mergeWithServer(pending, serverFiles) {
    var server = {};
    (serverFiles || []).forEach(function (f) { var s = shaOf(f); if (s) server[s] = true; });
    var remaining = [];
    var uploaded = [];
    (pending || []).forEach(function (p) {
      var s = shaOf(p);
      if (s && server[s]) uploaded.push(p);
      else remaining.push(p);
    });
    return { remaining: remaining, uploaded: uploaded };
  }

  function unknownCount(pending) {
    return (pending || []).filter(function (p) { return !shaOf(p); }).length;
  }

  function summarize(pending, serverFiles, storageStatus) {
    var m = mergeWithServer(pending, serverFiles);
    var serverCount = (serverFiles || []).length;
    var complete = !!storageStatus && storageStatus === "ok" &&
      m.remaining.length === 0 && serverCount > 0;
    return {
      serverCount: serverCount,
      remaining: m.remaining,
      remainingCount: m.remaining.length,
      unknown: unknownCount(m.remaining),
      storageStatus: storageStatus || "unavailable",
      complete: complete,
    };
  }

  /* Persistence is explicit about failure: callers must not show "all uploaded"
   * when the browser cannot store or read the pending list. */
  function loadPending(store, no) {
    if (!store) return { list: [], status: "unavailable" };
    var raw;
    try { raw = store.getItem("gei_cs_pending:" + no); }
    catch (e) { return { list: [], status: "unavailable" }; }
    if (!raw) return { list: [], status: "ok" };
    try {
      var parsed = JSON.parse(raw);
      if (!Array.isArray(parsed)) return { list: [], status: "corrupt" };
      return { list: parsed, status: "ok" };
    } catch (e) {
      return { list: [], status: "corrupt" };
    }
  }

  function savePending(store, no, list) {
    if (!store) return "unavailable";
    try {
      if (list && list.length) store.setItem("gei_cs_pending:" + no, JSON.stringify(list));
      else store.removeItem("gei_cs_pending:" + no);
      return "ok";
    } catch (e) {
      return "unavailable";
    }
  }

  function sameHashes(list, expected) {
    var a = (list || []).map(shaOf).filter(Boolean).sort();
    var b = (expected || []).map(shaOf).filter(Boolean).sort();
    if (a.length !== b.length) return false;
    for (var i = 0; i < a.length; i += 1) if (a[i] !== b[i]) return false;
    return true;
  }

  /* Persist and prove it: write, read back, compare hashes. A successful
   * setItem() alone is not enough. */
  function persist(store, no, list) {
    var status = savePending(store, no, list);
    if (status !== "ok") return { status: status, list: list };
    var read = loadPending(store, no);
    if (read.status !== "ok") return { status: read.status, list: list };
    if (!sameHashes(read.list, list)) return { status: "mismatch", list: list };
    return { status: "ok", list: read.list };
  }

  /* One code path for the wizard, the detail-page button and retries.
   *
   * Storage is a precondition, not a best effort:
   * - all hashes are persisted AND read back before the first request
   * - if that proof fails, no upload is attempted at all
   * - each file settles on its own; if a later list update cannot be proven,
   *   uploads stop and the state stays "cannot confirm"
   * - inflight keys are request-scoped so two requests can upload the same bytes
   */
  function runUploads(opts) {
    var o = opts || {};
    var store = o.store;
    var no = String(o.requestNo || "");
    var post = o.post;
    var inflight = o.inflight || {};
    var items = (o.items || []).slice();

    var pending = loadPending(store, no).list;
    items.forEach(function (it) { pending = addPending(pending, it.meta); });

    var proof = persist(store, no, pending);
    if (proof.status !== "ok") {
      return Promise.resolve({ pending: pending, status: proof.status, aborted: true, posted: 0 });
    }

    var storageStatus = "ok";
    var posted = 0;
    var stopped = false;

    function settle(it, ok) {
      var cur = loadPending(store, no);
      var list = ok ? removePending(cur.list, it.meta) : addPending(cur.list, it.meta);
      var res = persist(store, no, list);
      if (res.status !== "ok") {
        storageStatus = res.status;
        stopped = true;
      }
    }

    var chain = Promise.resolve();
    items.forEach(function (it) {
      chain = chain.then(function () {
        if (stopped) return null;
        var sha = shaOf(it.meta);
        var key = no + "|" + sha;
        if (sha && inflight[key]) return null;
        if (sha) inflight[key] = true;
        posted += 1;
        return Promise.resolve()
          .then(function () { return post(it.meta, it.file); })
          .then(function () { settle(it, true); })
          .catch(function () { settle(it, false); })
          .then(function () { if (sha) delete inflight[key]; });
      });
    });

    return chain.then(function () {
      var cur = loadPending(store, no);
      var finalStatus = storageStatus !== "ok" ? storageStatus : cur.status;
      return {
        pending: finalStatus === "ok" ? cur.list : pending,
        status: finalStatus,
        aborted: false,
        posted: posted,
      };
    });
  }

  return {
    shaOf: shaOf,
    keyOf: keyOf,
    entry: entry,
    addPending: addPending,
    removePending: removePending,
    mergeWithServer: mergeWithServer,
    unknownCount: unknownCount,
    summarize: summarize,
    loadPending: loadPending,
    savePending: savePending,
    runUploads: runUploads,
  };
});
