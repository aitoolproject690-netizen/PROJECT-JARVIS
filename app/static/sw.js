const CACHE="jarvis-shell-v1";
const ASSETS=["/","/static/style.css","/static/app.js","/static/manifest.webmanifest"];
self.addEventListener("install",event=>event.waitUntil(caches.open(CACHE).then(c=>c.addAll(ASSETS))));
self.addEventListener("activate",event=>event.waitUntil(caches.keys().then(keys=>Promise.all(keys.filter(k=>k!==CACHE).map(k=>caches.delete(k))))));
self.addEventListener("fetch",event=>{const u=new URL(event.request.url);if(event.request.method!=="GET"||u.pathname.startsWith("/ledger")||u.pathname.startsWith("/memory")||u.pathname.startsWith("/assistant"))return;event.respondWith(fetch(event.request).catch(()=>caches.match(event.request)));});
