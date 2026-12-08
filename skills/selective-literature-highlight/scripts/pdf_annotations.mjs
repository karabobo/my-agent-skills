import crypto from "node:crypto";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const HERE = path.dirname(fileURLToPath(import.meta.url));
const SKILL_DIR = path.resolve(HERE, "..");

let pdfLibPromise;
let pdfjsPromise;

async function loadPdfLib() {
  if (!pdfLibPromise) pdfLibPromise = import("pdf-lib");
  return pdfLibPromise;
}

async function loadPdfjs() {
  if (!pdfjsPromise) {
    pdfjsPromise = import("pdfjs-dist/legacy/build/pdf.mjs");
  }
  return pdfjsPromise;
}

function standardFontDataPath() {
  const candidates = [
    process.env.DSH_PDF_STANDARD_FONTS,
    path.join(SKILL_DIR, "node_modules/pdfjs-dist/standard_fonts"),
    path.resolve(process.cwd(), "node_modules/pdfjs-dist/standard_fonts"),
  ].filter(Boolean);
  for (const dir of candidates) {
    try {
      if (fs.existsSync(dir) && fs.statSync(dir).isDirectory()) return `${dir}${path.sep}`;
    } catch {
      // Try the next candidate.
    }
  }
  return undefined;
}

export async function readAnnotations(pdfPath) {
  const { PDFDocument, PDFName, PDFNumber, PDFArray, PDFStream, decodePDFRawStream } = await loadPdfLib();
  const bytes = fs.readFileSync(pdfPath);
  const doc = await PDFDocument.load(bytes, { updateMetadata: false, ignoreEncryption: false });
  const pages = [];
  let total = 0;
  for (let index = 0; index < doc.getPageCount(); index += 1) {
    const page = doc.getPage(index);
    const annots = page.node.lookupMaybe(PDFName.of("Annots"), PDFArray);
    const items = [];
    if (annots) {
      for (let i = 0; i < annots.size(); i += 1) {
        const ref = annots.get(i);
        const annot = page.doc.context.lookup(ref);
        const get = (key) => page.doc.context.lookup(annot?.get(PDFName.of(key)));
        const subtype = get("Subtype")?.decodeText?.() || "";
        const numbers = (key) => {
          const array = get(key);
          if (!(array instanceof PDFArray)) return [];
          return Array.from({ length: array.size() }, (_, n) => array.lookupMaybe(n, PDFNumber)?.asNumber());
        };
        items.push({
          subtype,
          rect: numbers("Rect"),
          quadPoints: numbers("QuadPoints"),
          hasComment: ["Contents", "T", "Subj"].some((key) => get(key)?.decodeText?.()),
          hasPopup: Boolean(get("Popup")),
          opacity: get("CA")?.asNumber?.(),
          navigation: ["Link", "Widget"].includes(subtype) ? annot.toString() : undefined,
        });
        if (subtype === "Highlight") total += 1;
      }
    }
    const contents = page.node.Contents();
    const streams = contents instanceof PDFArray
      ? Array.from({ length: contents.size() }, (_, i) => contents.lookup(i, PDFStream))
      : contents ? [contents] : [];
    const contentHash = crypto.createHash("sha256");
    for (const stream of streams) {
      try {
        contentHash.update(decodePDFRawStream(stream).decode());
      } catch {
        contentHash.update(stream?.contents ?? new Uint8Array());
      }
    }
    const { x, y, width, height } = page.getMediaBox();
    pages.push({
      page: index + 1,
      bounds: [x, y, x + width, y + height],
      cropBox: Object.values(page.getCropBox()),
      rotation: page.getRotation().angle,
      contentHash: contentHash.digest("hex"),
      annotations: items,
    });
  }
  return { pageCount: pages.length, highlights: total, pages };
}

export async function extractTextItems(pdfPath) {
  const pdfjs = await loadPdfjs();
  const data = new Uint8Array(fs.readFileSync(pdfPath));
  const doc = await pdfjs.getDocument({
    data,
    useSystemFonts: false,
    isEvalSupported: false,
    standardFontDataUrl: standardFontDataPath(),
  }).promise;
  const pages = [];
  for (let index = 1; index <= doc.numPages; index += 1) {
    const page = await doc.getPage(index);
    const viewport = page.getViewport({ scale: 1 });
    const content = await page.getTextContent();
    const items = content.items.filter((item) => typeof item.str === "string" && item.str.length > 0).map((item) => ({
      text: item.str,
      transform: [...item.transform],
      width: item.width,
      height: item.height,
      hasEOL: item.hasEOL,
      x: item.transform[4],
      y: item.transform[5],
    }));
    pages.push({ page: index, width: viewport.width, height: viewport.height, items });
  }
  if (typeof doc.destroy === "function") await doc.destroy();
  return { pageCount: pages.length, pages };
}

export function sha256(filePath) {
  return crypto.createHash("sha256").update(fs.readFileSync(filePath)).digest("hex");
}

export function opacityError(value) {
  if (value === undefined || value > 0.45) return "opaque_highlight";
  if (!Number.isFinite(value) || value < 0.15 || value > 0.40) return "invalid_opacity";
}

export function boxArea([left, bottom, right, top]) {
  return Math.max(0, right - left) * Math.max(0, top - bottom);
}

export function boxIntersection(a, b) {
  return [Math.max(a[0], b[0]), Math.max(a[1], b[1]), Math.min(a[2], b[2]), Math.min(a[3], b[3])];
}

export function densityErrors(quads, count, bounds) {
  const found = [];
  let totalArea = 0;
  for (const [index, quad] of quads.entries()) {
    totalArea += boxArea(boxIntersection(quad, bounds));
    if (
      quads
        .slice(0, index)
        .some((other) => boxArea(boxIntersection(quad, other)) > 0.3 * Math.min(boxArea(quad), boxArea(other)))
    ) {
      if (!found.includes("overlapping_highlights")) found.push("overlapping_highlights");
    }
  }
  if (count > 10 || (boxArea(bounds) > 0 && totalArea > 0.12 * boxArea(bounds))) {
    found.push("excessive_highlight_density");
  }
  return found;
}
