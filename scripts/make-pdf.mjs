import fs from "node:fs";

const lines = [
  "Photosynthesis is the process by which green plants make their own food.",
  "Plants use sunlight, carbon dioxide and water to produce glucose and release oxygen.",
  "Chlorophyll is the green pigment in chloroplasts that traps sunlight.",
  "Stomata are tiny pores on leaves that allow gases to move in and out.",
  "Plants need nitrogen to make proteins and grow healthy leaves.",
  "Insectivorous plants trap insects to get extra nitrogen from them.",
];

const esc = (s) => s.replace(/\\/g, "\\\\").replace(/\(/g, "\\(").replace(/\)/g, "\\)");
const content = [
  "BT",
  "/F1 13 Tf",
  "16 TL",
  "72 720 Td",
  ...lines.map((line, i) => `${i ? "T* " : ""}(${esc(line)}) Tj`),
  "ET",
].join("\n");

const objects = [
  "<< /Type /Catalog /Pages 2 0 R >>",
  "<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
  "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>",
  `<< /Length ${Buffer.byteLength(content, "ascii")} >>\nstream\n${content}\nendstream`,
  "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
];

let pdf = "%PDF-1.4\n";
const offsets = [0];
objects.forEach((obj, i) => {
  offsets.push(Buffer.byteLength(pdf, "ascii"));
  pdf += `${i + 1} 0 obj\n${obj}\nendobj\n`;
});
const xrefStart = Buffer.byteLength(pdf, "ascii");
pdf += `xref\n0 ${objects.length + 1}\n`;
pdf += "0000000000 65535 f \n";
for (let i = 1; i <= objects.length; i++) {
  pdf += `${String(offsets[i]).padStart(10, "0")} 00000 n \n`;
}
pdf += `trailer\n<< /Size ${objects.length + 1} /Root 1 0 R >>\nstartxref\n${xrefStart}\n%%EOF\n`;

const out = process.argv[2] || "sample-chapter.pdf";
fs.writeFileSync(out, Buffer.from(pdf, "ascii"));
console.log(`wrote ${out} (${Buffer.byteLength(pdf, "ascii")} bytes)`);
