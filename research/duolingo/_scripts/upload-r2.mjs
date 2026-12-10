// Upload research/duolingo to Cloudflare R2 with SigV4 (no AWS SDK, no LFS).
// Env: R2_ACCOUNT_ID, R2_ACCESS_KEY_ID, R2_SECRET_ACCESS_KEY, R2_BUCKET,
//      optional R2_ENDPOINT, R2_PREFIX (default "duolingo"), R2_PUBLIC_BASE_URL.
// Usage: node upload-r2.mjs [--dry-run] [--prefix duolingo]
import { readdir, stat, readFile } from "node:fs/promises";
import { createHash, createHmac } from "node:crypto";
import { dirname, join, relative, resolve, sep } from "node:path";
import { fileURLToPath } from "node:url";

const root = resolve(dirname(fileURLToPath(import.meta.url)), "..");
const args = process.argv.slice(2);
const dryRun = args.includes("--dry-run");
const prefixArg = args.indexOf("--prefix");
const prefix = (prefixArg > -1 ? args[prefixArg + 1] : process.env.R2_PREFIX || "duolingo").replace(/^\/+|\/+$/g, "");

const account = process.env.R2_ACCOUNT_ID;
const accessKey = process.env.R2_ACCESS_KEY_ID;
const secretKey = process.env.R2_SECRET_ACCESS_KEY;
const bucket = process.env.R2_BUCKET;
const host = process.env.R2_ENDPOINT
  ? new URL(process.env.R2_ENDPOINT).host
  : account
    ? `${account}.r2.cloudflarestorage.com`
    : null;

if (!dryRun && (!account || !accessKey || !secretKey || !bucket || !host)) {
  console.error("missing R2_ACCOUNT_ID / R2_ACCESS_KEY_ID / R2_SECRET_ACCESS_KEY / R2_BUCKET");
  process.exit(2);
}

const sha256 = (data) => createHash("sha256").update(data).digest("hex");
const hmac = (key, data) => createHmac("sha256", key).update(data).digest();
const encSegment = (s) => encodeURIComponent(s).replace(/[!'()*]/g, (c) => `%${c.charCodeAt(0).toString(16).toUpperCase()}`);

const walk = async (dir) => {
  const out = [];
  for (const entry of await readdir(dir, { withFileTypes: true })) {
    const full = join(dir, entry.name);
    if (entry.isDirectory()) out.push(...(await walk(full)));
    else if (/\.(webp|json|md|html|mjs|txt)$/i.test(entry.name)) out.push(full);
  }
  return out;
};

const put = async (file) => {
  const body = await readFile(file);
  const key = `${prefix}/${relative(root, file).split(sep).join("/")}`;
  if (dryRun) return { key, bytes: body.length, skipped: true };

  const now = new Date();
  const amzDate = now.toISOString().replace(/[:-]|\.\d{3}/g, "");
  const dateStamp = amzDate.slice(0, 8);
  const payloadHash = sha256(body);
  const canonicalUri = `/${bucket}/${key.split("/").map(encSegment).join("/")}`;
  const canonicalHeaders = `host:${host}\nx-amz-content-sha256:${payloadHash}\nx-amz-date:${amzDate}\n`;
  const signedHeaders = "host;x-amz-content-sha256;x-amz-date";
  const canonicalRequest = `PUT\n${canonicalUri}\n\n${canonicalHeaders}\n${signedHeaders}\n${payloadHash}`;
  const scope = `${dateStamp}/auto/s3/aws4_request`;
  const stringToSign = `AWS4-HMAC-SHA256\n${amzDate}\n${scope}\n${sha256(canonicalRequest)}`;
  const kDate = hmac(`AWS4${secretKey}`, dateStamp);
  const kRegion = hmac(kDate, "auto");
  const kService = hmac(kRegion, "s3");
  const kSigning = hmac(kService, "aws4_request");
  const signature = createHmac("sha256", kSigning).update(stringToSign).digest("hex");

  const res = await fetch(`https://${host}${canonicalUri}`, {
    method: "PUT",
    headers: {
      Authorization: `AWS4-HMAC-SHA256 Credential=${accessKey}/${scope}, SignedHeaders=${signedHeaders}, Signature=${signature}`,
      "x-amz-content-sha256": payloadHash,
      "x-amz-date": amzDate,
      "content-type": contentType(file),
    },
    body,
  });
  if (!res.ok) throw new Error(`${res.status} ${key}: ${(await res.text()).slice(0, 200)}`);
  return { key, bytes: body.length };
};

const contentType = (file) => {
  if (file.endsWith(".webp")) return "image/webp";
  if (file.endsWith(".html")) return "text/html; charset=utf-8";
  if (file.endsWith(".json")) return "application/json";
  if (file.endsWith(".md")) return "text/markdown; charset=utf-8";
  return "text/plain; charset=utf-8";
};

const files = (await walk(root)).filter((f) => !/\.log$|\.b64$/i.test(f));
const report = { ok: 0, failed: [], bytes: 0 };

const queue = [...files];
const worker = async () => {
  while (queue.length) {
    const file = queue.shift();
    try {
      const r = await put(file);
      report.ok += 1;
      report.bytes += r.bytes;
      if (report.ok % 100 === 0) console.log(`${report.ok}/${files.length}`);
    } catch (error) {
      report.failed.push({ file: relative(root, file), error: String(error) });
    }
  }
};
await Promise.all(Array.from({ length: 6 }, worker));

console.log(
  JSON.stringify(
    {
      dryRun,
      prefix,
      bucket: bucket || "(dry)",
      files: files.length,
      uploaded: report.ok,
      megabytes: +(report.bytes / 1024 / 1024).toFixed(2),
      failed: report.failed.length,
      examples: report.failed.slice(0, 5),
    },
    null,
    2,
  ),
);
