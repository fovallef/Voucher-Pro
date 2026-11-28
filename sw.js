// VoucherPro — Service Worker RETIRADO (v6.2).
// El SW de v5.85-v5.89 no funcionaba en iOS PWA y se reemplazó por el banner de versión (v5.90).
// Este archivo queda como "kill switch": si algún dispositivo aún tiene registrado el SW viejo,
// al buscar actualización recibe este script, borra sus cachés y se desregistra solo.
self.addEventListener('install', function () { self.skipWaiting(); });
self.addEventListener('activate', function (e) {
  e.waitUntil(
    caches.keys()
      .then(function (ks) { return Promise.all(ks.map(function (k) { return caches.delete(k); })); })
      .then(function () { return self.registration.unregister(); })
  );
});
