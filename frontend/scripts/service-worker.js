/* Built with an explicit immutable static-shell list. No runtime media/API cache. */
const SHELL = __SHELL__;
const CACHE = "privacyshield-shell-" + __VERSION__;
self.addEventListener("install", (event) => {
  event.waitUntil(
    caches
      .open(CACHE)
      .then((cache) =>
        cache.addAll(SHELL.map((url) => new Request(url, { cache: "reload" }))),
      ),
  );
});
self.addEventListener("activate", (event) => {
  event.waitUntil(
    (async () => {
      for (const name of await caches.keys())
        if (name.startsWith("privacyshield-shell-") && name !== CACHE)
          await caches.delete(name);
      await self.clients.claim();
    })(),
  );
});
self.addEventListener("fetch", (event) => {
  const request = event.request,
    url = new URL(request.url);
  if (
    url.origin !== self.location.origin ||
    request.method !== "GET" ||
    url.pathname.startsWith("/api/") ||
    request.headers.has("Range") ||
    request.destination === "video" ||
    request.destination === "audio"
  )
    return;
  if (request.mode === "navigate") {
    event.respondWith(
      fetch(request, { cache: "no-store" }).catch(
        async () =>
          (await (await caches.open(CACHE)).match("/index.html")) ??
          Response.error(),
      ),
    );
    return;
  }
  if (SHELL.includes(url.pathname))
    event.respondWith(
      (async () =>
        (await (await caches.open(CACHE)).match(url.pathname)) ??
        fetch(request))(),
    );
});
// New workers wait by default. An explicit update asks every app window whether
// work is active; a missing answer is treated as busy. Activation never posts a
// reload to an actively uploading/recording/editing window.
self.addEventListener("message", (event) => {
  if (event.data?.type !== "ACTIVATE_WHEN_IDLE") return;
  event.waitUntil(
    (async () => {
      const clients = await self.clients.matchAll({
        type: "window",
        includeUncontrolled: true,
      });
      const busy = await Promise.all(
        clients.map(
          (client) =>
            new Promise((resolve) => {
              const channel = new MessageChannel(),
                timer = setTimeout(() => resolve(true), 2000);
              channel.port1.onmessage = (reply) => {
                clearTimeout(timer);
                channel.port1.close();
                resolve(reply.data?.busy !== false);
              };
              client.postMessage({ type: "WORK_STATUS" }, [channel.port2]);
            }),
        ),
      );
      if (busy.every((value) => value === false)) await self.skipWaiting();
    })(),
  );
});
