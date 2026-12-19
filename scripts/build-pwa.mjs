import { createHash } from "node:crypto";
import { readFile, stat, writeFile } from "node:fs/promises";
const dist = new URL("../apps/web/dist/", import.meta.url);
const html = await readFile(new URL("index.html", dist), "utf8");
const version = createHash("sha256").update(html).digest("hex").slice(0, 16);
const shell = `/assets/app-shell-${version}.html`;
await writeFile(new URL(shell.slice(1), dist), html);
// Follow Vite's static imports only. A new role, optional renderer or font
// must not silently become a download for every sign-in and every update.
const manifest = JSON.parse(
  await readFile(new URL(".vite/manifest.json", dist), "utf8"),
);
const assets = new Set([shell]);
function includeEntry(key) {
  const { file, css = [], imports = [] } = manifest[key];
  if (assets.has(`/${file}`)) return;
  for (const path of [file, ...css]) {
    if (!/^assets\/[\w.-]+\.(js|css)$/.test(path))
      throw new Error(`Unexpected public shell asset: ${path}`);
    assets.add(`/${path}`);
  }
  imports.forEach(includeEntry);
}
includeEntry("index.html");
let bytes = 0;
for (const path of assets)
  bytes += (await stat(new URL(path.slice(1), dist))).size;
console.log(`Public shell: ${assets.size} files, ${bytes} bytes`);
if (bytes > 320_000)
  throw new Error("Public shell exceeds 320 kB before compression.");
const source = `const CACHE=${JSON.stringify(`math-public-${version}`)};
const ASSETS=${JSON.stringify([...assets])};
const SHELL=${JSON.stringify(shell)};
self.addEventListener('install',event=>event.waitUntil(caches.open(CACHE).then(cache=>cache.addAll(ASSETS))));
self.addEventListener('message',event=>{if(event.data==='ACTIVATE_UPDATE')self.skipWaiting();});
self.addEventListener('activate',event=>event.waitUntil(caches.keys().then(keys=>Promise.all(keys.filter(key=>key.startsWith('math-public-')&&key!==CACHE).map(key=>caches.delete(key)))).then(()=>self.clients.claim())));
self.addEventListener('fetch',event=>{
 const url=new URL(event.request.url);
 if(event.request.method!=='GET'||url.origin!==self.location.origin)return;
 if(!url.search&&ASSETS.includes(url.pathname)){event.respondWith(caches.open(CACHE).then(cache=>cache.match(event.request)).then(cached=>cached||fetch(event.request)));return;}
 if(event.request.mode==='navigate'&&url.pathname==='/'){event.respondWith(fetch(event.request).catch(()=>caches.open(CACHE).then(cache=>cache.match(SHELL))));}
});
`;
await writeFile(new URL("sw.js", dist), source);
