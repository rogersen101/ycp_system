/* YCP offline operation queue.
 * Stores small JSON operations in IndexedDB; never stores evidence files or passwords.
 * Supported operation types are deliberately allowlisted.
 */
(() => {
  "use strict";

  const DB_NAME = "ycp-offline-sync";
  const DB_VERSION = 1;
  const STORE_NAME = "operations";
  const API_OPERATIONS = "/sync/api/operations/";
  const API_PROCESS = "/sync/api/process/";
  const SUPPORTED_TYPES = new Set([
    "learning.complete_enrolment",
    "projects.update_assigned_task_status"
  ]);
  let syncInProgress = false;

  function openDatabase() {
    return new Promise((resolve, reject) => {
      const request = indexedDB.open(DB_NAME, DB_VERSION);
      request.onupgradeneeded = () => {
        const db = request.result;
        if (!db.objectStoreNames.contains(STORE_NAME)) {
          const store = db.createObjectStore(STORE_NAME, { keyPath: "operation_id" });
          store.createIndex("local_status", "local_status", { unique: false });
          store.createIndex("created_at", "created_at", { unique: false });
        }
      };
      request.onsuccess = () => resolve(request.result);
      request.onerror = () => reject(request.error);
    });
  }

  async function withStore(mode, callback) {
    const db = await openDatabase();
    return new Promise((resolve, reject) => {
      const transaction = db.transaction(STORE_NAME, mode);
      const store = transaction.objectStore(STORE_NAME);
      let result;
      try {
        result = callback(store);
      } catch (error) {
        db.close();
        reject(error);
        return;
      }
      transaction.oncomplete = () => {
        db.close();
        resolve(result);
      };
      transaction.onerror = () => {
        db.close();
        reject(transaction.error);
      };
      transaction.onabort = () => {
        db.close();
        reject(transaction.error || new Error("Local queue transaction aborted."));
      };
    });
  }

  async function putOperation(operation) {
    return withStore("readwrite", (store) => store.put(operation));
  }

  async function getAllOperations() {
    const db = await openDatabase();
    return new Promise((resolve, reject) => {
      const request = db.transaction(STORE_NAME, "readonly")
        .objectStore(STORE_NAME).getAll();
      request.onsuccess = () => {
        db.close();
        resolve(request.result.sort((a, b) => a.created_at.localeCompare(b.created_at)));
      };
      request.onerror = () => {
        db.close();
        reject(request.error);
      };
    });
  }

  function csrfToken() {
    const formToken = document.querySelector("#ycpCsrfForm input[name=csrfmiddlewaretoken]");
    if (formToken) return formToken.value;
    const match = document.cookie.match(/(?:^|; )csrftoken=([^;]+)/);
    return match ? decodeURIComponent(match[1]) : "";
  }

  async function apiPost(url, body) {
    const token = csrfToken();
    if (!token) throw new Error("Security token unavailable. Refresh the page while online, then try again.");
    const response = await fetch(url, {
      method: "POST",
      credentials: "same-origin",
      headers: {
        "Content-Type": "application/json",
        "X-CSRFToken": token,
        "Accept": "application/json"
      },
      body: body ? JSON.stringify(body) : "{}"
    });
    const data = await response.json().catch(() => ({}));
    if (!response.ok) {
      const error = new Error(data.detail || data.error || `Server returned HTTP ${response.status}.`);
      error.status = response.status;
      throw error;
    }
    return data;
  }

  async function syncQueue() {
    if (syncInProgress || !navigator.onLine) return;
    syncInProgress = true;
    try {
      const queue = await getAllOperations();
      for (const operation of queue) {
        if (operation.local_status === "synced" ||
            operation.local_status === "needs_attention") continue;

        operation.local_status = "sending";
        operation.last_error = "";
        await putOperation(operation);

        try {
          const registered = await apiPost(API_OPERATIONS, {
            operation_id: operation.operation_id,
            operation_type: operation.operation_type,
            payload: operation.payload
          });

          // Ask the server to process its pending operations for this signed-in user.
          await apiPost(API_PROCESS, {});
          const detailResponse = await fetch(
            `${API_OPERATIONS}${encodeURIComponent(operation.operation_id)}/`,
            { credentials: "same-origin", headers: { "Accept": "application/json" } }
          );

          if (!detailResponse.ok) {
            throw new Error("Operation was accepted but its final status could not be read.");
          }

          const detail = await detailResponse.json();
          operation.server_status = detail.status || registered.status || "pending";
          if (operation.server_status === "synced") {
            operation.local_status = "synced";
            operation.last_error = "";
          } else if (operation.server_status === "conflict" ||
                     operation.server_status === "failed") {
            operation.local_status = "needs_attention";
            operation.last_error = detail.error_message || `Server status: ${operation.server_status}`;
          } else {
            operation.local_status = "queued";
          }
          await putOperation(operation);
        } catch (error) {
          // Do not discard data on connectivity errors. 4xx responses need user attention.
          if (error.status && error.status >= 400 && error.status < 500) {
            operation.local_status = "needs_attention";
          } else {
            operation.local_status = "queued";
          }
          operation.last_error = error.message;
          await putOperation(operation);
          if (!navigator.onLine) break;
        }
      }
      window.dispatchEvent(new CustomEvent("ycp:sync-updated"));
    } catch (error) {
      console.error("YCP offline synchronisation error:", error);
    } finally {
      syncInProgress = false;
    }
  }

  async function enqueue(operationType, payload) {
    if (!SUPPORTED_TYPES.has(operationType)) {
      throw new Error(`Unsupported offline operation: ${operationType}`);
    }
    if (!payload || typeof payload !== "object" || Array.isArray(payload)) {
      throw new Error("The offline operation payload must be a JSON object.");
    }
    const operation = {
      operation_id: crypto.randomUUID(),
      operation_type: operationType,
      payload,
      local_status: "queued",
      server_status: "not_submitted",
      last_error: "",
      created_at: new Date().toISOString()
    };
    await putOperation(operation);
    window.dispatchEvent(new CustomEvent("ycp:sync-updated"));
    if (navigator.onLine) syncQueue();
    return operation.operation_id;
  }

  window.YCPOfflineQueue = Object.freeze({
    enqueue,
    sync: syncQueue,
    list: getAllOperations
  });

  window.addEventListener("online", syncQueue);
  window.addEventListener("load", () => {
    if (navigator.onLine) syncQueue();
  });
})();
