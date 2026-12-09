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

  /* One code path for both the wizard and the detail-page upload button.
   * - all hashes are persisted before the first request (refresh cannot lie)
   * - each file settles on its own: success removes its hash, failure keeps it
   * - inflight map prevents a double click from submitting the same bytes twice
   * - storage failures are surfaced, never swallowed
   */
  function runUploads(opts) {
    var o = opts || {};
    var store = o.store;
    var no = o.requestNo;
    var post = o.post;
    var inflight = o.inflight || {};
    var items = (o.items || []).slice();

    var pending = loadPending(store, no).list;
    items.forEach(function (it) { pending = addPending(pending, it.meta); });
    var status = savePending(store, no, pending);
    var storageStatus = status;

    var chain = Promise.resolve();
    items.forEach(function (it) {
      chain = chain.then(function () {
        var sha = shaOf(it.meta);
        if (sha && inflight[sha]) return null;
        if (sha) inflight[sha] = true;
        return Promise.resolve()
          .then(function () { return post(it.meta, it.file); })
          .then(function () {
            var cur = loadPending(store, no);
            var list = removePending(cur.list, it.meta);
            status = savePending(store, no, list);
            if (status !== "ok") storageStatus = status;
          })
          .catch(function () {
            var cur = loadPending(store, no);
            var list = addPending(cur.list, it.meta);
            status = savePending(store, no, list);
            if (status !== "ok") storageStatus = status;
          })
          .then(function () { if (sha) delete inflight[sha]; });
      });
    });

    return chain.then(function () {
      var cur = loadPending(store, no);
      var finalStatus = storageStatus !== "ok" ? storageStatus : cur.status;
      return { pending: cur.list, status: finalStatus };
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
