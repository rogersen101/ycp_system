(() => {
  const status = document.getElementById("ycpConnectionStatus");
  const notice = document.getElementById("ycpOfflineNotice");
  const installButton = document.getElementById("ycpInstallButton");
  let installPrompt = null;

  function updateConnection() {
    const online = navigator.onLine;
    if (status) {
      status.innerHTML = online
        ? '<i class="bi bi-wifi me-1"></i>Online'
        : '<i class="bi bi-wifi-off me-1"></i>Offline';
    }
    if (notice) notice.hidden = online;
  }

  window.addEventListener("online", updateConnection);
  window.addEventListener("offline", updateConnection);
  updateConnection();

  window.addEventListener("beforeinstallprompt", (event) => {
    event.preventDefault();
    installPrompt = event;
    if (installButton) installButton.hidden = false;
  });

  if (installButton) {
    installButton.addEventListener("click", async () => {
      if (!installPrompt) return;
      installPrompt.prompt();
      await installPrompt.userChoice;
      installPrompt = null;
      installButton.hidden = true;
    });
  }

  window.addEventListener("appinstalled", () => {
    if (installButton) installButton.hidden = true;
    installPrompt = null;
  });

  if ("serviceWorker" in navigator && window.location.protocol === "https:") {
    window.addEventListener("load", () => {
      navigator.serviceWorker.register("/service-worker.js", { scope: "/" })
        .catch((error) => console.error("YCP service worker registration failed:", error));
    });
  } else if ("serviceWorker" in navigator && ["localhost", "127.0.0.1"].includes(window.location.hostname)) {
    window.addEventListener("load", () => {
      navigator.serviceWorker.register("/service-worker.js", { scope: "/" })
        .catch((error) => console.error("YCP service worker registration failed:", error));
    });
  }
})();
