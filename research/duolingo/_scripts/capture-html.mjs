// Save the served HTML of a Pixlpin page (the embedded payload holds every flow + screen id).
// Usage: node capture-html.mjs <url> <out.html>
import { mkdir, writeFile } from "node:fs/promises";

const [url, out] = process.argv.slice(2);
if (!url || !out) {
  console.error("usage: node capture-html.mjs <url> <out.html>");
  process.exit(1);
}
const res = await fetch(url, { headers: { "user-agent": "Mozilla/5.0" } });
const html = await res.text();
await mkdir(out.replace(/[\\/][^\\/]+$/, ""), { recursive: true });
await writeFile(out, html);
console.log(JSON.stringify({ url, status: res.status, bytes: html.length, out }, null, 2));
