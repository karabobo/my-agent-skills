#!/usr/bin/env node
// highlight_pdf.mjs — add restrained native PDF Highlight annotations to a copy.
//
// Each request names a page and an exact passage. Matching ignores whitespace
// (so "12/40" matches text split as "12/" + "40", and CJK text works), and the
// highlight groups only nearby characters on the same text line.
//
// A passage that occurs more than once on the page is an error unless the
// request disambiguates it — the same number often appears in another arm,
// a footer, or a caption, and silently marking the first hit is wrong.
//
// Disambiguators, applied in this order:
//   region:      [x1, y1, x2, y2] in PDF points (origin bottom-left); keep only
//                matches whose centre lies inside.
//   near:        anchor text on the same page (e.g. a column or row header);
//                pick the match closest to it. `near_occurrence` picks the
//                anchor when the anchor itself repeats.
//   occurrence:  1-based index among the remaining matches, in content order.
//   all: true    deliberately mark every remaining match (rarely right).
//
// Exit codes: 0 ok, 1 error (passage missing, ambiguous, IO), 2 usage.
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { densityErrors, opacityError } from "./pdf_annotations.mjs";

const DEFAULT_COLOR = [1, 0.85, 0.2];
const DEFAULT_OPACITY = 0.28;

function usage() {
  console.error("Usage: node scripts/highlight_pdf.mjs SOURCE.pdf OUTPUT.pdf SPEC.json");
  console.error("       node scripts/highlight_pdf.mjs --self-test");
  console.error(
    'SPEC: {"highlights":[{"page":3,"text":"12/40 (30%)","near":"Arm A","color":[1,0.85,0.2],"opacity":0.28}]}',
  );
  console.error("Optional per request: occurrence (1-based), near, near_occurrence, region [x1,y1,x2,y2], all");
}

// ---------------------------------------------------------------------------
// Matching (pure functions — no PDF dependencies, covered by --self-test)
// ---------------------------------------------------------------------------

const DISCRETIONARY_HYPHEN = "\u00ad";
const graphemes = new Intl.Segmenter();

function normalizeText(value) {
  return value.normalize("NFKC").replace(/[−–—]/gu, "-").replace(/\s+/gu, "");
}

/** Keep normalized characters tied to the original glyph span. */
function buildIndex(items) {
  let haystack = "";
  const map = [];
  items.forEach((item, itemIndex) => {
    const raw = String(item.text ?? "");
    const height = itemHeight(item);
    const prev = items[itemIndex - 1];
    const next = items[itemIndex + 1];
    // Vertical jump in either direction (next line down or top of next column up) marks a line wrap.
    const lineEnd = Boolean(next) && (Boolean(item.hasEOL) || Math.abs(next.y - item.y) > height * 0.5);
    const prevEndsWithLetter = Boolean(prev)
      && Math.abs(prev.y - item.y) <= height * 0.5
      && /[A-Za-z]\s*$/u.test(String(prev.text ?? ""));
    for (const { segment, index } of graphemes.segment(raw)) {
      const end = index + segment.length;
      const beforeInItem = raw.slice(0, index);
      const hasLetterBefore = beforeInItem.trim()
        ? /[A-Za-z]\s*$/u.test(beforeInItem)
        : prevEndsWithLetter;
      const text = /[-\u00ad]$/u.test(segment) && lineEnd && !raw.slice(end).trim()
        && hasLetterBefore && /^\s*[A-Za-z]/u.test(String(next.text ?? ""))
        ? DISCRETIONARY_HYPHEN
        : normalizeText(segment).replaceAll(DISCRETIONARY_HYPHEN, "");
      haystack += text;
      for (let i = 0; i < text.length; i += 1) map.push({ item: itemIndex, offset: index, end: end - 1 });
    }
  });
  return { haystack, map };
}

function itemHeight(item) {
  return Math.abs(item.height || Math.hypot(item.transform?.[2] ?? 0, item.transform?.[3] ?? 0) || 10);
}

function itemBox(item, fromChar, toChar) {
  const raw = String(item.text ?? "");
  const length = Math.max(1, raw.length);
  const width = Math.abs(item.width || 1);
  const height = itemHeight(item);
  const x1 = item.x + width * (fromChar / length);
  const x2 = item.x + width * ((toChar + 1) / length);
  return [x1, item.y - height * 0.25, x2, item.y + height * 0.9];
}

function sameLine(a, b) {
  const ha = a[3] - a[1];
  const hb = b[3] - b[1];
  const ca = (a[1] + a[3]) / 2;
  const cb = (b[1] + b[3]) / 2;
  return Math.abs(ca - cb) < Math.min(ha, hb) * 0.5;
}

function union(rects) {
  return [
    Math.min(...rects.map((r) => r[0])),
    Math.min(...rects.map((r) => r[1])),
    Math.max(...rects.map((r) => r[2])),
    Math.max(...rects.map((r) => r[3])),
  ];
}

function contextFor(items, first, last) {
  const from = Math.max(0, first - 2);
  const to = Math.min(items.length - 1, last + 2);
  return items
    .slice(from, to + 1)
    .map((item) => String(item.text ?? "").trim())
    .filter(Boolean)
    .join(" ")
    .slice(0, 160);
}

/** Every non-overlapping occurrence of `phrase` among the page's text items. */
export function findOccurrences(items, phrase) {
  const needle = normalizeText(phrase).replaceAll(DISCRETIONARY_HYPHEN, "");
  if (!needle) return [];
  const { haystack, map } = buildIndex(items);
  const found = [];
  const letters = [...needle];
  const pattern = letters.map((letter, index) => {
    if (letter === "-") return `[-${DISCRETIONARY_HYPHEN}]`;
    const betweenLetters = /[A-Za-z]/u.test(letter) && /[A-Za-z]/u.test(letters[index + 1] ?? "");
    return letter.replace(/[.*+?^${}()|[\]\\]/g, "\\$&") + (betweenLetters ? `${DISCRETIONARY_HYPHEN}?` : "");
  }).join("");
  for (const match of haystack.matchAll(new RegExp(pattern, "gu"))) {
    const chars = map.slice(match.index, match.index + match[0].length);
    const perItem = new Map();
    for (const { item, offset, end } of chars) {
      const span = perItem.get(item) || [offset, end];
      perItem.set(item, [Math.min(span[0], offset), Math.max(span[1], end)]);
    }
    const boxes = [...perItem.entries()]
      .sort((a, b) => a[0] - b[0])
      .map(([index, [from, to]]) => itemBox(items[index], from, to));
    const lines = [];
    for (const box of boxes) {
      const lastLine = lines.at(-1);
      if (lastLine && sameLine(lastLine[0], box)) lastLine.push(box);
      else lines.push([box]);
    }
    const rects = lines.flatMap((line) => {
      const segments = [];
      for (const box of line.sort((a, b) => a[0] - b[0])) {
        const last = segments.at(-1);
        const maxGap = 2.5 * (box[3] - box[1]) / 1.15;
        if (last && box[0] - last[2] <= maxGap) segments[segments.length - 1] = union([last, box]);
        else segments.push(box);
      }
      return segments;
    });
    const bbox = union(rects);
    const itemIndexes = [...perItem.keys()];
    found.push({
      index: found.length + 1,
      rects,
      lineCount: lines.length,
      bbox,
      center: [(bbox[0] + bbox[2]) / 2, (bbox[1] + bbox[3]) / 2],
      context: contextFor(items, Math.min(...itemIndexes), Math.max(...itemIndexes)),
    });
  }
  return found;
}

function describe(candidates) {
  return candidates
    .map((c) => `#${c.index} at [${c.bbox.map((n) => n.toFixed(1)).join(", ")}] …${c.context}…`)
    .join("; ");
}

function inside(point, region) {
  const [x1, y1, x2, y2] = region;
  const [minX, maxX] = [Math.min(x1, x2), Math.max(x1, x2)];
  const [minY, maxY] = [Math.min(y1, y2), Math.max(y1, y2)];
  return point[0] >= minX && point[0] <= maxX && point[1] >= minY && point[1] <= maxY;
}

function distance(a, b) {
  return Math.hypot(a[0] - b[0], a[1] - b[1]);
}

/** Resolve one request to the occurrence(s) it means, or throw with candidates. */
export function selectOccurrences(items, request) {
  if ([...normalizeText(request.text)].length > 240) throw new Error("highlight exceeds 240 characters; select the shortest clause with the endpoint, result and qualifier");
  const label = `page ${request.page}: "${request.text}"`;
  let candidates = findOccurrences(items, request.text);
  if (candidates.length === 0) throw new Error(`passage not found on ${label}`);

  if (request.region !== undefined) {
    const region = request.region;
    if (!Array.isArray(region) || region.length !== 4 || region.some((n) => !Number.isFinite(n))) {
      throw new Error(`region must be [x1, y1, x2, y2] in PDF points for ${label}`);
    }
    candidates = candidates.filter((c) => inside(c.center, region));
    if (candidates.length === 0) throw new Error(`no match inside region for ${label}`);
  }

  if (request.near !== undefined) {
    const anchors = findOccurrences(items, request.near);
    if (anchors.length === 0) throw new Error(`near anchor "${request.near}" not found for ${label}`);
    let anchor;
    if (request.near_occurrence !== undefined) {
      anchor = anchors[Number(request.near_occurrence) - 1];
      if (!anchor) throw new Error(`near_occurrence ${request.near_occurrence} out of range (${anchors.length}) for ${label}`);
    } else if (anchors.length > 1) {
      throw new Error(`near anchor "${request.near}" is ambiguous for ${label}; set near_occurrence. Anchors: ${describe(anchors)}`);
    } else {
      anchor = anchors[0];
    }
    const ranked = [...candidates].sort((a, b) => distance(a.center, anchor.center) - distance(b.center, anchor.center));
    if (ranked.length > 1 && Math.abs(distance(ranked[0].center, anchor.center) - distance(ranked[1].center, anchor.center)) < 1) {
      throw new Error(`two matches are equally close to "${request.near}" for ${label}: ${describe(ranked.slice(0, 2))}`);
    }
    candidates = [ranked[0]];
  }

  if (request.occurrence !== undefined) {
    const n = Number(request.occurrence);
    if (!Number.isInteger(n) || n < 1 || n > candidates.length) {
      throw new Error(`occurrence ${request.occurrence} out of range (${candidates.length}) for ${label}: ${describe(candidates)}`);
    }
    candidates = [candidates[n - 1]];
  }

  if (request.all !== true && candidates.length > 1) {
    throw new Error(
      `passage occurs ${candidates.length} times on ${label}; add occurrence, near, or region. Candidates: ${describe(candidates)}`,
    );
  }
  if (candidates.some((match) => match.lineCount > 4)) throw new Error("highlight exceeds 4 lines; select the shortest clause with the endpoint, result and qualifier");
  return candidates;
}

function rgb(value) {
  if (!Array.isArray(value) || value.length !== 3 || value.some((n) => !Number.isFinite(n))) return DEFAULT_COLOR;
  return value.map((n) => Math.max(0, Math.min(1, n)));
}

function opacityOf(value) {
  const opacity = value === undefined ? DEFAULT_OPACITY : value;
  const error = opacityError(opacity);
  if (error) throw new Error(`${error}: opacity must be 0.15–0.40`);
  return opacity;
}

// ---------------------------------------------------------------------------
// PDF writing
// ---------------------------------------------------------------------------

function addHighlight(pdfLib, page, rects, color, opacity) {
  const { PDFArray, PDFName } = pdfLib;
  const context = page.doc.context;
  const quadPoints = [];
  for (const [x1, y1, x2, y2] of rects) quadPoints.push(x1, y2, x2, y2, x1, y1, x2, y1);
  const annot = context.obj({
    Type: "Annot",
    Subtype: "Highlight",
    Rect: union(rects),
    QuadPoints: quadPoints,
    C: color,
    F: 4,
    CA: opacity,
    ca: opacity,
  });
  const annots = page.node.lookupMaybe(PDFName.of("Annots"), PDFArray) || context.obj([]);
  annots.push(context.register(annot));
  page.node.set(PDFName.of("Annots"), annots);
}

async function run(sourcePath, outputPath, specPath) {
  const sourceStat = fs.statSync(sourcePath);
  const outputStat = fs.statSync(outputPath, { throwIfNoEntry: false });
  if (outputStat && sourceStat.dev === outputStat.dev && sourceStat.ino === outputStat.ino) {
    throw new Error("OUTPUT must differ from SOURCE; originals stay untouched");
  }
  const spec = JSON.parse(fs.readFileSync(specPath, "utf8"));
  if (!Array.isArray(spec.highlights)) throw new Error("spec.highlights must be an array");
  const pdfLib = await import("pdf-lib");
  const { extractTextItems } = await import("./pdf_annotations.mjs");
  const text = await extractTextItems(sourcePath);
  const doc = await pdfLib.PDFDocument.load(fs.readFileSync(sourcePath), { updateMetadata: false });

  // Resolve every request before writing anything: one ambiguous request fails the whole run.
  const plan = spec.highlights.map((request) => {
    const pageNumber = Number(request.page);
    if (!Number.isInteger(pageNumber) || pageNumber < 1 || pageNumber > text.pageCount) {
      throw new Error(`invalid page: ${request.page}`);
    }
    if (typeof request.text !== "string" || !normalizeText(request.text)) throw new Error("highlight text must be non-empty");
    const matches = selectOccurrences(text.pages[pageNumber - 1].items, { ...request, page: pageNumber });
    return { request, pageNumber, matches };
  });

  // Pre-flight check per-page highlight count, area density, and quad overlap before touching disk.
  const perPage = new Map();
  for (const { request, pageNumber, matches } of plan) {
    const opacity = opacityOf(request.opacity);
    const entry = perPage.get(pageNumber) || { count: 0, quads: [] };
    for (const match of matches) {
      entry.count += 1;
      entry.quads.push(...match.rects);
    }
    perPage.set(pageNumber, entry);
    request._validatedOpacity = opacity;
  }
  for (const [pageNumber, entry] of perPage.entries()) {
    const { x, y, width, height } = doc.getPage(pageNumber - 1).getMediaBox();
    const issues = densityErrors(entry.quads, entry.count, [x, y, x + width, y + height]);
    if (issues.length > 0) {
      throw new Error(
        `page ${pageNumber} failed restraint check (${issues.join(", ")}); deduplicate overlapping spans and keep <=10 highlights / <=12% area per page`,
      );
    }
  }

  const details = [];
  for (const { request, pageNumber, matches } of plan) {
    for (const match of matches) {
      addHighlight(pdfLib, doc.getPage(pageNumber - 1), match.rects, rgb(request.color), request._validatedOpacity);
      details.push({
        id: request.id,
        page: pageNumber,
        text: request.text,
        occurrence: match.index,
        lines: match.lineCount,
        bbox: match.bbox.map((n) => Number(n.toFixed(2))),
      });
    }
  }
  fs.mkdirSync(path.dirname(path.resolve(outputPath)), { recursive: true });
  fs.writeFileSync(outputPath, await doc.save({ useObjectStreams: false, addDefaultPage: false }));
  return { ok: true, output: outputPath, highlights: details.length, details };
}

// ---------------------------------------------------------------------------
// Self-test (offline, no npm install required)
// ---------------------------------------------------------------------------

function selfTest() {
  const item = (text, x, y, width, height = 10) => ({ text, x, y, width, height });
  const checks = [];
  const check = (name, fn) => {
    try {
      fn();
      checks.push({ name, ok: true });
    } catch (error) {
      checks.push({ name, ok: false, error: error.message });
    }
  };
  const expectThrow = (fn, pattern) => {
    try {
      fn();
    } catch (error) {
      if (pattern.test(error.message)) return;
      throw new Error(`unexpected error: ${error.message}`);
    }
    throw new Error("expected an error");
  };
  const assert = (condition, message) => {
    if (!condition) throw new Error(message);
  };

  // A results table: Arm A and Arm B both report 12/40; the footer repeats it.
  const table = [
    item("Arm A", 100, 700, 50),
    item("Arm B", 300, 700, 50),
    item("ORR 12/40", 100, 680, 90),
    item("ORR 12/40", 300, 680, 90),
    item("Footnote: 12/40 responders", 60, 60, 200, 8),
  ];

  check("unique passage resolves", () => {
    const found = selectOccurrences([item("Median OS 21.9 months", 50, 500, 200)], { page: 1, text: "21.9 months" });
    assert(found.length === 1, "expected one match");
  });
  check("partial item highlight is proportional", () => {
    const [match] = findOccurrences([item("Median OS 21.9 months", 0, 500, 210)], "21.9");
    assert(match.bbox[0] > 90 && match.bbox[2] < 150, `bbox ${match.bbox}`);
  });
  check("repeated passage without disambiguator fails", () => {
    expectThrow(() => selectOccurrences(table, { page: 1, text: "12/40" }), /occurs 3 times/);
  });
  check("near picks the match under the anchor", () => {
    const [match] = selectOccurrences(table, { page: 1, text: "12/40", near: "Arm B" });
    assert(match.center[0] > 300, `center ${match.center}`);
  });
  check("occurrence picks by content order", () => {
    const [match] = selectOccurrences(table, { page: 1, text: "12/40", occurrence: 1 });
    assert(match.center[0] < 200 && match.center[1] > 600, `center ${match.center}`);
  });
  check("region excludes the footer", () => {
    const found = selectOccurrences(table, { page: 1, text: "12/40", region: [0, 600, 250, 760] });
    assert(found.length === 1 && found[0].center[0] < 200, "expected Arm A only");
  });
  check("ambiguous anchor is reported", () => {
    const repeated = [...table, item("Arm B", 300, 400, 50)];
    expectThrow(() => selectOccurrences(repeated, { page: 1, text: "12/40", near: "Arm B" }), /near_occurrence/);
  });
  check("passage split across items matches", () => {
    const found = findOccurrences([item("ORR 12/", 0, 300, 70), item("40 (30%)", 72, 300, 80)], "12/40 (30%)");
    assert(found.length === 1 && found[0].rects.length === 1, "expected one single-line match");
  });
  check("two-line sentence yields one quad per line", () => {
    const found = findOccurrences(
      [item("The primary endpoint was", 50, 400, 200), item("met at 24 months.", 50, 386, 150)],
      "endpoint was met at 24",
    );
    assert(found.length === 1 && found[0].rects.length === 2, `lines ${found[0]?.rects.length}`);
  });
  check("CJK passage matches without spaces", () => {
    const found = findOccurrences([item("中位 OS 达到 21.9 个月", 0, 200, 160)], "中位OS达到21.9个月");
    assert(found.length === 1, "expected CJK match");
  });
  check("line-end hyphen, ligatures and mathematical dashes match", () => {
    const layout = [item("treat-", 20, 400, 35), item("ment eﬀect −0.8", 20, 388, 90)];
    for (const phrase of ["treatment effect -0.8", "treat-ment effect –0.8"]) {
      const [match] = findOccurrences(layout, phrase);
      assert(match?.rects.length === 2, phrase);
    }
    assert(!findOccurrences([item("progression-free", 20, 400, 100)], "progressionfree").length, "in-line hyphen lost");
    // Column-bottom -> next-column-top wrap (next.y > item.y)
    const colWrap = [item("treat-", 220, 80, 30), item("ment improved", 320, 720, 80)];
    assert(findOccurrences(colWrap, "treatment improved").length === 1, "column-wrap hyphen failed");
    // Standalone kerned hyphen item (["treat", "-", "ment"])
    const kerned = [item("treat", 200, 400, 25), item("-", 225, 400, 5), item("ment", 50, 386, 25)];
    assert(findOccurrences(kerned, "treatment").length === 1, "standalone hyphen item failed");
  });
  check("two-column wrap with matching baselines counts sequential lines", () => {
    const twoCol = [
      item("col1a", 40, 120, 40),
      item("col1b", 40, 100, 40),
      item("col2a", 300, 120, 40),
      item("col2b", 300, 100, 40),
      item("col2c", 300, 80, 40),
    ];
    expectThrow(() => selectOccurrences(twoCol, { page: 1, text: "col1a col1b col2a col2b col2c" }), /4 lines/);
  });
  check("overlapping quads and page density are caught pre-flight", () => {
    const q = [20, 100, 180, 112];
    assert(densityErrors([q, [30, 100, 170, 112]], 2, [0, 0, 600, 800]).includes("overlapping_highlights"), "overlap missed");
  });
  check("distant cells get separate quads on the same line", () => {
    const [match] = findOccurrences([item("ORR", 20, 400, 25), item("30%", 300, 400, 25)], "ORR 30%");
    assert(match.rects.length === 2 && match.lineCount === 1, "highlight crosses the gap");
  });
  check("zero text height uses the font transform", () => {
    const [match] = findOccurrences([{ ...item("ORR", 20, 400, 21, 0), transform: [7, 0, 0, 7, 20, 400] }], "ORR");
    assert(Math.abs(match.bbox[3] - match.bbox[1] - 8.05) < 0.001, "expected 7 pt font");
  });
  check("long text and excessive line count fail", () => {
    const long = "A".repeat(241);
    expectThrow(() => selectOccurrences([item(long, 20, 400, 300)], { page: 1, text: long }), /240/);
    const lines = Array.from({ length: 5 }, (_, i) => item(String(i), 20, 400 - i * 14, 5));
    expectThrow(() => selectOccurrences(lines, { page: 1, text: "01234" }), /4 lines/);
  });
  check("invalid opacity fails", () => {
    expectThrow(() => opacityOf(0.46), /opaque_highlight/);
    expectThrow(() => opacityOf(0.41), /invalid_opacity/);
  });
  check("missing passage fails", () => {
    expectThrow(() => selectOccurrences(table, { page: 1, text: "HR 0.62" }), /not found/);
  });

  return { ok: checks.every((c) => c.ok), checks };
}

async function main() {
  const args = process.argv.slice(2);
  if (args[0] === "--self-test") {
    const result = selfTest();
    console.log(JSON.stringify(result, null, 2));
    return result.ok ? 0 : 1;
  }
  if (args.length !== 3) {
    usage();
    return 2;
  }
  const result = await run(...args);
  console.log(JSON.stringify(result, null, 2));
  return 0;
}

const invokedDirectly = process.argv[1] && path.resolve(process.argv[1]) === fileURLToPath(import.meta.url);
if (invokedDirectly) {
  main()
    .then((code) => {
      process.exitCode = code;
    })
    .catch((error) => {
      console.error(JSON.stringify({ ok: false, error: error.message }, null, 2));
      process.exitCode = 1;
    });
}
