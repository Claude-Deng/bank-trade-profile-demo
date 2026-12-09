/* Pending-attachment bookkeeping for the customer portal.
 *
 * Server file rows are the only truth for "uploaded". The browser stores just
 * the names/sizes of files that have NOT been accepted yet, per request, so a
 * refresh cannot pretend an unfinished upload succeeded.
 */
(function (root, factory) {
  if (typeof module === "object" && module.exports) module.exports = factory();
  else root.GEIUploadState = factory();
})(typeof globalThis !== "undefined" ? globalThis : this, function () {
  "use strict";

  function keyOf(fileLike) {
    if (!fileLike) return "|0";
    var name = fileLike.name != null ? fileLike.name : (fileLike.original_name != null ? fileLike.original_name : "");
    var size = fileLike.size != null ? fileLike.size : (fileLike.size_bytes != null ? fileLike.size_bytes : 0);
    return String(name) + "|" + Number(size);
  }

  function addPending(list, fileLike) {
    var key = keyOf(fileLike);
    var out = (list || []).slice();
    if (!out.some(function (x) { return keyOf(x) === key; })) {
      out.push({ name: String(fileLike.name || ""), size: Number(fileLike.size || 0) });
    }
    return out;
  }

  function removePending(list, fileLike) {
    var key = keyOf(fileLike);
    return (list || []).filter(function (x) { return keyOf(x) !== key; });
  }

  /* Reconcile browser pending entries with server rows.
   * A pending entry whose name+size matches a server row is treated as uploaded
   * (and dropped); everything else stays pending. */
  function mergeWithServer(pending, serverFiles) {
    var serverKeys = {};
    (serverFiles || []).forEach(function (f) { serverKeys[keyOf(f)] = true; });
    var remaining = [];
    var uploaded = [];
    (pending || []).forEach(function (p) {
      if (serverKeys[keyOf(p)]) uploaded.push(p);
      else remaining.push(p);
    });
    return { remaining: remaining, uploaded: uploaded };
  }

  function isComplete(pending, serverFiles) {
    return mergeWithServer(pending, serverFiles).remaining.length === 0;
  }

  function summarize(pending, serverFiles) {
    var m = mergeWithServer(pending, serverFiles);
    return {
      serverCount: (serverFiles || []).length,
      remaining: m.remaining,
      remainingCount: m.remaining.length,
      complete: m.remaining.length === 0 && (serverFiles || []).length > 0,
    };
  }

  return {
    keyOf: keyOf,
    addPending: addPending,
    removePending: removePending,
    mergeWithServer: mergeWithServer,
    isComplete: isComplete,
    summarize: summarize,
  };
});
