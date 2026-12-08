#!/usr/bin/env node
/**
 * Interface Craft audit
 *
 * Static checks for the design contract in ../../SKILL.md.
 * No dependencies. Run from anywhere:
 *
 *   node .opencode/skills/interface-craft/scripts/audit-ui.mjs
 *   node .opencode/skills/interface-craft/scripts/audit-ui.mjs --verbose
 *   node .opencode/skills/interface-craft/scripts/audit-ui.mjs --strict
 *   node .opencode/skills/interface-craft/scripts/audit-ui.mjs --page=app/src/pages/StudentHomePage.tsx
 *   node .opencode/skills/interface-craft/scripts/audit-ui.mjs --json
 */

import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const ROOT = path.resolve(HERE, '../../../..');
const SRC = path.join(ROOT, 'app', 'src');

const argv = process.argv.slice(2);
const flag = (name) => argv.includes(name);
const value = (name) => {
  const hit = argv.find((arg) => arg.startsWith(`${name}=`));
  return hit ? hit.slice(name.length + 1).replace(/^["']|["']$/g, '') : null;
};

const VERBOSE = flag('--verbose');
const STRICT = flag('--strict');
const JSON_OUT = flag('--json');
const ONLY_PAGE = value('--page');
const ALL_FILES = flag('--all');

const MAX_PER_RULE = VERBOSE ? Infinity : 5;

if (!fs.existsSync(SRC)) {
  console.error(`Could not find app/src at ${SRC}. Run this from the repository root.`);
  process.exit(2);
}

function walk(dir) {
  const out = [];
  for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
    if (entry.name === 'node_modules' || entry.name === 'dist' || entry.name === '.git') continue;
    const full = path.join(dir, entry.name);
    if (entry.isDirectory()) out.push(...walk(full));
    else out.push(full);
  }
  return out;
}

const rel = (file) => path.relative(ROOT, file).replaceAll('\\', '/');
const isCss = (file) => file.endsWith('.css');
const isMarkup = (file) => file.endsWith('.tsx') || file.endsWith('.ts') || file.endsWith('.html');

const allFiles = walk(SRC);

function resolveImport(fromFile, spec) {
  if (!spec.startsWith('.')) return null;
  const base = path.resolve(path.dirname(fromFile), spec);
  const candidates = [
    base,
    `${base}.tsx`,
    `${base}.ts`,
    `${base}.css`,
    `${base}.html`,
    path.join(base, 'index.tsx'),
    path.join(base, 'index.ts'),
  ];
  return candidates.find((candidate) => fs.existsSync(candidate) && fs.statSync(candidate).isFile()) ?? null;
}

function reachableFiles() {
  const start = [path.join(SRC, 'main.tsx'), path.join(SRC, 'App.tsx')].filter((file) =>
    fs.existsSync(file),
  );
  if (!start.length) return [];

  const seen = new Set();
  const queue = [...start];

  while (queue.length) {
    const file = queue.pop();
    if (seen.has(file)) continue;
    seen.add(file);
    if (!/\.(tsx?|css|html)$/.test(file)) continue;

    const source = fs.readFileSync(file, 'utf8');
    for (const match of source.matchAll(/(?:from\s+|import\s*)['"]([^'"]+)['"]/g)) {
      const resolved = resolveImport(file, match[1]);
      if (resolved && !seen.has(resolved)) queue.push(resolved);
    }
  }

  return [...seen].filter((file) => /\.(tsx?|css|html)$/.test(file));
}

const liveFiles = reachableFiles();
const scope = ONLY_PAGE ? 'page' : ALL_FILES || !liveFiles.length ? 'all' : 'live';
const pool = scope === 'live' ? liveFiles : allFiles;

function matchesPage(file) {
  const relative = rel(file);
  if (relative.endsWith(ONLY_PAGE.replaceAll('\\', '/'))) return true;
  if (!ONLY_PAGE.includes('/') && !ONLY_PAGE.includes('\\')) {
    const base = path.basename(relative);
    return base === ONLY_PAGE || base.startsWith(`${ONLY_PAGE}.`);
  }
  return false;
}

const files = ONLY_PAGE
  ? pool.filter((file) => matchesPage(file))
  : pool.filter((file) => isCss(file) || isMarkup(file));

if (!files.length) {
  console.error(`No files matched ${ONLY_PAGE ?? 'the app source'}.`);
  process.exit(2);
}

const rules = {
  emoji: {
    severity: 'hard',
    label: 'Emoji in product UI',
    hint: 'Use a Lucide icon, a purpose-drawn SVG, or nothing.',
  },
  sparkles: {
    severity: 'hard',
    label: 'Sparkles as a generic signifier',
    hint: 'Name the real thing: XP, streak, completed, next.',
  },
  rawHex: {
    severity: 'hard',
    label: 'Raw hex in markup',
    hint: 'Use a role token from app/src/styles.css :root.',
  },
  eyebrow: {
    severity: 'soft',
    label: 'Eyebrow / stamped labels',
    hint: 'Lamp & Leaf allows a few stamped labels on named objects; not every block.',
  },
  arrow: {
    severity: 'soft',
    label: 'ArrowRight usage',
    hint: 'An arrow means “go” or “continue”; use it on the primary action, not every row.',
  },
  strongCta: {
    severity: 'soft',
    label: 'Gold / primary CTA classes',
    hint: 'One gold action per view. button-primary and button-amber both read as primary.',
  },
  duplicateLink: {
    severity: 'soft',
    label: 'Repeated link destination',
    hint: 'Link the same destination once above the fold.',
  },
  card: {
    severity: 'soft',
    label: 'Card-like class usage',
    hint: 'One paper sheet per section; no card inside a card.',
  },
  middot: {
    severity: 'soft',
    label: 'Middle-dot meta strings',
    hint: 'Use a sentence, separate lines, or a rule.',
  },
  copy: {
    severity: 'soft',
    label: 'AI-voice copy',
    hint: 'Say the thing in the student’s words. Delete reassurance that changes no decision.',
  },
  uppercase: {
    severity: 'soft',
    label: 'Uppercase text transform',
    hint: 'Sentence case reads faster and is not a template label.',
  },
};

const COPY_TELLS = [
  'small steps',
  'no rush',
  'safe place',
  'you’ve got this',
  "you've got this",
  'a good start',
  'one gentle',
  'gentle focus',
  'build from there',
  'take your time',
  "let's think",
  'let’s think',
  'made the chapter',
  'your one next step',
  'to grow next',
  'ready when you are',
  'how should we talk',
  'the conversation so far',
  'what is landing',
  'your last answer story',
  'scale without limits',
  'build the future',
  'all-in-one',
  'seamless',
  'leverage',
  'unlock',
  'elevate',
  'vibrant',
  'delve',
  'robust',
];

const findings = [];
function add(rule, file, line, text, message) {
  findings.push({
    rule,
    severity: rules[rule].severity,
    file: rel(file),
    line,
    text: String(text).trim().slice(0, 160),
    message: message ?? rules[rule].hint,
  });
}

const cssStats = {
  files: [],
  fontSizes: new Set(),
  hex: new Set(),
  hexOutsideRoot: new Set(),
  radii: new Set(),
  shadows: new Set(),
  gradients: 0,
  uppercase: 0,
  transitions: 0,
  animations: 0,
  important: 0,
  pills: 0,
  reducedMotion: false,
  shadowTokens: 0,
};

for (const file of files) {
  const source = fs.readFileSync(file, 'utf8');
  const lines = source.split(/\r?\n/);

  if (isCss(file)) {
    const clean = source.replace(/\/\*[\s\S]*?\*\//g, '');
    const rootMatch = clean.match(/:root\s*\{([\s\S]*?)\}/);
    const rootBody = rootMatch ? rootMatch[1] : '';
    const outsideRoot = rootMatch ? clean.replace(rootMatch[0], '') : clean;

    const collect = (regex, set) => {
      for (const match of clean.matchAll(regex)) set.add((match[1] ?? match[0]).trim());
    };

    collect(/font-size:\s*([^;]+);/g, cssStats.fontSizes);
    collect(/#[0-9a-fA-F]{3,8}\b/g, cssStats.hex);
    collect(/border-radius:\s*([^;]+);/g, cssStats.radii);
    collect(/box-shadow:\s*([^;]+);/g, cssStats.shadows);

    for (const match of outsideRoot.matchAll(/#[0-9a-fA-F]{3,8}\b/g)) {
      cssStats.hexOutsideRoot.add(match[0].toLowerCase());
    }

    cssStats.gradients += (clean.match(/(?:linear|radial|conic)-gradient\(/g) ?? []).length;
    cssStats.uppercase += (clean.match(/text-transform:\s*uppercase/g) ?? []).length;
    cssStats.pills += (clean.match(/border-radius:\s*999px/g) ?? []).length;
    cssStats.transitions += (clean.match(/\btransition(?:-property)?\s*:/g) ?? []).length;
    cssStats.animations += (clean.match(/\banimation(?:-name)?\s*:/g) ?? []).length;
    cssStats.important += (clean.match(/!important/g) ?? []).length;
    cssStats.shadowTokens += (clean.match(/var\(--shadow-/g) ?? []).length;
    if (/prefers-reduced-motion/.test(clean)) cssStats.reducedMotion = true;

    cssStats.files.push({ file: rel(file), lines: lines.length, rootBytes: rootBody.length });
    continue;
  }

  const linkTargets = new Map();
  let inImport = false;

  function extractLinkTargets(line) {
    const targets = [];
    let index = 0;

    while ((index = line.indexOf('to={', index)) !== -1) {
      let cursor = index + 4;
      let depth = 1;
      let quote = null;

      for (; cursor < line.length; cursor += 1) {
        const char = line[cursor];
        if (quote) {
          if (char === '\\') {
            cursor += 1;
            continue;
          }
          if (char === quote) quote = null;
          continue;
        }
        if (char === '"' || char === "'" || char === '`') {
          quote = char;
          continue;
        }
        if (char === '{') depth += 1;
        else if (char === '}') {
          depth -= 1;
          if (depth === 0) break;
        }
      }

      const target = line.slice(index + 4, cursor).trim();
      if (target) targets.push(target);
      index = cursor + 1;
    }

    return targets;
  }

  lines.forEach((line, index) => {
    const lineNo = index + 1;
    const startsImport = /^\s*import\b/.test(line);
    if (startsImport) inImport = true;
    const isImportLine = inImport;
    if (inImport && (/\bfrom\s+['"]/.test(line) || /^\s*import\s+['"]/.test(line))) {
      inImport = false;
    }
    if (isImportLine) return;

    if (/\p{Extended_Pictographic}/u.test(line) || /[\u2726\u2727\u2736]/.test(line)) {
      add('emoji', file, lineNo, line);
    }

    if (/\bSparkles\b/.test(line)) {
      add('sparkles', file, lineNo, line);
    }

    if (/#[0-9a-fA-F]{3,8}\b/.test(line)) {
      add('rawHex', file, lineNo, line);
    }

    if (
      /className=(?:"[^"]*\beyebrow\b(?!-)[^"]*"|{`[^`]*\beyebrow\b(?!-)[^`]*`})/.test(line) ||
      /\beyebrow=/.test(line)
    ) {
      add('eyebrow', file, lineNo, line);
    }

    if (/\bArrowRight\b/.test(line)) {
      add('arrow', file, lineNo, line);
    }

    const ctas = line.match(/(?:button|btn)-(?:primary|amber)/g) ?? [];
    for (let i = 0; i < ctas.length; i += 1) add('strongCta', file, lineNo, line);

    const classValues = [...line.matchAll(/className=(?:"([^"]*)"|{`([^`]*)`})/g)].flatMap(
      (match) => (match[1] ?? match[2] ?? '').split(/\s+/),
    );
    if (
      classValues.some(
        (className) => /(?:^|-)card$/.test(className) && !className.includes('skeleton'),
      )
    ) {
      add('card', file, lineNo, line);
    }

    if (line.includes('·')) {
      add('middot', file, lineNo, line);
    }

    const lower = line.toLowerCase();
    const copyHits = COPY_TELLS.filter((phrase) => lower.includes(phrase));
    if (copyHits.length) {
      add('copy', file, lineNo, line, `“${copyHits.join('”, “')}” — ${rules.copy.hint}`);
    }

    for (const target of extractLinkTargets(line)) {
      if (!linkTargets.has(target)) linkTargets.set(target, []);
      linkTargets.get(target).push(lineNo);
    }
  });

  for (const [target, lineNos] of linkTargets) {
    if (lineNos.length > 1) {
      add(
        'duplicateLink',
        file,
        lineNos[0],
        `to={${target}}`,
        `Link target repeated ${lineNos.length}× (lines ${lineNos.join(', ')}).`,
      );
    }
  }
}

const hard = findings.filter((finding) => finding.severity === 'hard');
const soft = findings.filter((finding) => finding.severity === 'soft');

function groupByRule(items) {
  const groups = new Map();
  for (const item of items) {
    if (!groups.has(item.rule)) groups.set(item.rule, []);
    groups.get(item.rule).push(item);
  }
  return [...groups.entries()].sort((a, b) => b[1].length - a[1].length);
}

function printGroup([rule, items]) {
  const meta = rules[rule];
  console.log(`\n  ${meta.label} — ${items.length}`);
  console.log(`  ${meta.hint}`);
  for (const item of items.slice(0, MAX_PER_RULE)) {
    console.log(`    ${item.file}:${item.line}  ${item.text}`);
    if (item.message && item.message !== meta.hint) {
      console.log(`      ${item.message}`);
    }
  }
  if (items.length > MAX_PER_RULE) {
    console.log(`    … and ${items.length - MAX_PER_RULE} more (use --verbose to see all)`);
  }
}

const softByFile = new Map();
for (const item of soft) {
  softByFile.set(item.file, (softByFile.get(item.file) ?? 0) + 1);
}

const hasCss = files.some(isCss);
const cssDrift = [];
if (hasCss) {
  if (cssStats.fontSizes.size > 18) {
    cssDrift.push(
      `font-size values: ${cssStats.fontSizes.size} (consolidate to the Lamp & Leaf scale)`,
    );
  }
  if (cssStats.hex.size > 16) {
    cssDrift.push(`hex colors: ${cssStats.hex.size} (Lamp & Leaf has 12 roles; target ≤ 16)`);
  }
  if (cssStats.radii.size > 8) {
    cssDrift.push(`border-radius values: ${cssStats.radii.size} (roles: 18–22, 13, 2, 999)`);
  }
  if (cssStats.shadows.size > 6) {
    cssDrift.push(
      `box-shadow values: ${cssStats.shadows.size} (tokens: card, lift, button ledge, focus)`,
    );
  }
  if (cssStats.gradients > 4) {
    cssDrift.push(
      `gradients: ${cssStats.gradients} (allowed: paper ruling, vignette, diya glow, completion flash)`,
    );
  }
  if (cssStats.uppercase > 12) {
    cssDrift.push(`uppercase transforms: ${cssStats.uppercase} (stamped labels only)`);
  }
  if (cssStats.pills > 6) {
    cssDrift.push(`pill radii (999px): ${cssStats.pills} (chips and the mic only)`);
  }
  if (cssStats.hexOutsideRoot.size > 0) {
    cssDrift.push(`raw hex outside :root: ${[...cssStats.hexOutsideRoot].slice(0, 8).join(', ')}`);
  }
  if (!cssStats.reducedMotion) {
    cssDrift.push('prefers-reduced-motion: missing');
  }
  if (cssStats.important > 10) {
    cssDrift.push(`!important declarations: ${cssStats.important}`);
  }
}

const summary = {
  root: ROOT,
  scope,
  scanned: files.length,
  files: files.map(rel),
  hard: hard.length,
  soft: soft.length,
  css: {
    fontSizes: cssStats.fontSizes.size,
    hex: cssStats.hex.size,
    radii: cssStats.radii.size,
    shadows: cssStats.shadows.size,
    gradients: cssStats.gradients,
    uppercase: cssStats.uppercase,
    pills: cssStats.pills,
    transitions: cssStats.transitions,
    animations: cssStats.animations,
    important: cssStats.important,
    reducedMotion: cssStats.reducedMotion,
    shadowTokens: cssStats.shadowTokens,
  },
  drift: cssDrift,
  findings,
};

if (JSON_OUT) {
  console.log(JSON.stringify(summary, null, 2));
  if (STRICT && hard.length > 0) process.exitCode = 1;
} else {
  console.log('Interface Craft audit');
  const scopeLabel =
    scope === 'live'
      ? 'live app (reachable from app/src/App.tsx)'
      : scope === 'page'
        ? `page ${ONLY_PAGE}`
        : 'all files in app/src (includes legacy pages)';
  console.log(
    `Scanned ${files.length} file${files.length === 1 ? '' : 's'} — ${scopeLabel}`,
  );
  console.log('Budget: 0 hard bans; at most 2 un-authored soft tells per screen.');
  console.log('Lamp & Leaf stamps, paper cards, and chips are allowed as specified in references/mysenpai.md.');
  console.log('Counts are per file, not per conditional view; use judgment for branches.');

  console.log(`\nHARD BANS — ${hard.length}`);
  if (hard.length === 0) console.log('  None. Good.');
  for (const group of groupByRule(hard)) printGroup(group);

  console.log(`\nSOFT TELLS — ${soft.length}`);
  if (soft.length === 0) console.log('  None. Good.');
  for (const group of groupByRule(soft)) printGroup(group);

  console.log('\nDESIGN-SYSTEM DRIFT');
  if (!hasCss) {
    console.log('  No CSS scanned (page-only audit). Use --all for stylesheet drift.');
  } else if (cssDrift.length === 0) {
    console.log('  None. Good.');
  } else {
    for (const item of cssDrift) console.log(`  ${item}`);
    console.log(
      `  Current: ${cssStats.fontSizes.size} sizes, ${cssStats.hex.size} hex, ` +
        `${cssStats.radii.size} radii, ${cssStats.shadows.size} shadows, ` +
        `${cssStats.gradients} gradients, ${cssStats.pills} pills.`,
    );
  }

  const offenders = [...softByFile.entries()]
    .filter(([, count]) => count > 2)
    .sort((a, b) => b[1] - a[1])
    .slice(0, 8);
  if (offenders.length) {
    console.log('\nFILES OVER THE SOFT BUDGET');
    for (const [file, count] of offenders) console.log(`  ${file} — ${count} tells`);
  }

  console.log('\nNEXT');
  if (hard.length) console.log('  1. Remove every hard ban before shipping.');
  if (soft.length) console.log('  2. Cut un-authored tells; keep the Lamp & Leaf exceptions.');
  if (cssDrift.length) console.log('  3. Consolidate tokens to the Lamp & Leaf set.');
  if (!hard.length && !soft.length && !cssDrift.length) {
    console.log('  Ship it. Then screenshot 390/1440 and remove one accessory.');
  }

  if (STRICT && hard.length > 0) process.exitCode = 1;
}
