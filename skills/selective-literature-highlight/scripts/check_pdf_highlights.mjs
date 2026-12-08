#!/usr/bin/env node
import assert from "node:assert/strict";
import fs from "node:fs";
import os from "node:os";
import { spawnSync } from "node:child_process";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { opacityError, readAnnotations, sha256 } from "./pdf_annotations.mjs";

function usage() {
  console.error("Usage: node scripts/check_pdf_highlights.mjs SOURCE.pdf OUTPUT.pdf --expected-count N | --self-test");
}

function quadBounds(points) {
  if (points.length !== 8 || !points.every(Number.isFinite)) return;
  const xs = [points[0], points[2], points[4], points[6]];
  const ys = [points[1], points[3], points[5], points[7]];
  const box = [Math.min(...xs), Math.min(...ys), Math.max(...xs), Math.max(...ys)];
  if (area(box) > 0) return box;
}

function area([left, bottom, right, top]) {
  return Math.max(0, right - left) * Math.max(0, top - bottom);
}

function intersection(a, b) {
  return [Math.max(a[0], b[0]), Math.max(a[1], b[1]), Math.min(a[2], b[2]), Math.min(a[3], b[3])];
}

function checkDensity(quads, count, bounds, report) {
  let totalArea = 0;
  for (const [index, quad] of quads.entries()) {
    totalArea += area(intersection(quad, bounds));
    if (quads.slice(0, index).some((other) => area(intersection(quad, other)) > 0.3 * Math.min(area(quad), area(other)))) {
      report("overlapping_highlights");
    }
  }
  if (count > 10 || totalArea > 0.12 * area(bounds)) report("excessive_highlight_density");
}

function navigation(page) {
  return page.annotations.flatMap((annot) => annot.navigation ? [annot.navigation] : []).sort();
}

async function check(sourcePath, outputPath, expectedCount) {
  const errors = [];
  if (!fs.existsSync(sourcePath) || !fs.existsSync(outputPath)) throw new Error("source and output must exist");
  if (path.resolve(sourcePath) === path.resolve(outputPath)) errors.push("source_output_must_differ");
  const source = await readAnnotations(sourcePath);
  const output = await readAnnotations(outputPath);
  if (source.pageCount !== output.pageCount) errors.push("page_count_changed");
  let total = 0;
  const markedPages = [];
  for (const page of output.pages) {
    let count = 0;
    const quads = [];
    const report = (error) => errors.push(`page_${page.page}:${error}`);
    const original = source.pages[page.page - 1];
    if (original) {
      if (JSON.stringify([page.bounds, page.cropBox, page.rotation]) !== JSON.stringify([original.bounds, original.cropBox, original.rotation])) {
        report("geometry_changed");
      }
      if (page.contentHash !== original.contentHash) report("content_stream_changed");
      if (JSON.stringify(navigation(page)) !== JSON.stringify(navigation(original))) report("navigation_changed");
    }
    const [left, bottom, right, top] = page.bounds;
    for (const annot of page.annotations) {
      if (annot.navigation) continue;
      if (annot.subtype === "Popup" || annot.hasPopup) report("popup");
      if (annot.subtype === "Popup") continue;
      if (annot.subtype !== "Highlight") {
        report("non_highlight_comment");
        continue;
      }
      count += 1;
      total += 1;
      if (annot.hasComment) report("comment_metadata");
      const opacityIssue = opacityError(annot.opacity);
      if (opacityIssue) report(opacityIssue);
      if (annot.rect.length !== 4 || !annot.rect.every(Number.isFinite) || !area(annot.rect)) report("invalid_rect");
      if (annot.quadPoints.length === 0 || annot.quadPoints.length % 8 !== 0) report("invalid_quads");
      for (let i = 0; i < annot.quadPoints.length; i += 8) {
        const quad = quadBounds(annot.quadPoints.slice(i, i + 8));
        if (!quad) report("invalid_quads");
        else if (quad[0] < left - 0.5 || quad[1] < bottom - 0.5 || quad[2] > right + 0.5 || quad[3] > top + 0.5) {
          report("quad_outside_page");
        } else quads.push(quad);
      }
    }
    checkDensity(quads, count, page.bounds, report);
    if (count) markedPages.push({ page: page.page, highlights: count });
  }
  if (expectedCount !== undefined && total !== expectedCount) errors.push("highlight_count_mismatch");
  if (total === 0 && expectedCount !== 0) errors.push("no_highlights");
  return {
    passed: errors.length === 0,
    errors: [...new Set(errors)].sort(),
    highlights: total,
    marked_pages: markedPages,
    source_sha256: sha256(sourcePath),
    output_sha256: sha256(outputPath),
    manual_checks_required: ["claim_evidence_alignment", "each_highlight_visual_review"],
  };
}

async function selfTest() {
  const { PDFDocument, PDFName } = await import("pdf-lib");
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), "pdf-highlights-"));
  const source = path.join(dir, "source.pdf");
  const output = path.join(dir, "highlighted.pdf");
  const variant = path.join(dir, "variant.pdf");
  const spec = path.join(dir, "spec.json");
  const generator = fileURLToPath(new URL("./highlight_pdf.mjs", import.meta.url));
  const labels = [];
  try {
    const doc = await PDFDocument.create();
    const page = doc.addPage([400, 400]);
    page.setMediaBox(10, 20, 400, 400);
    page.drawText("Endpoint", { x: 35, y: 80, size: 10 });
    page.drawText("12/40", { x: 300, y: 80, size: 10 });
    for (const subtype of ["Link", "Widget"]) {
      page.node.addAnnot(doc.context.register(doc.context.obj({
        Type: "Annot", Subtype: subtype, Rect: [20, 30, 60, 40],
      })));
    }
    fs.writeFileSync(source, await doc.save());
    const originalHash = sha256(source);
    fs.writeFileSync(spec, JSON.stringify({ highlights: [{ page: 1, text: "Endpoint 12/40" }] }));
    const generated = spawnSync(process.execPath, [generator, source, output, spec], { encoding: "utf8" });
    assert.equal(generated.status, 0, generated.stderr);
    const valid = await check(source, output, 1);
    assert.equal(valid.passed, true, JSON.stringify(valid));
    assert.equal(sha256(source), originalHash);
    assert.equal((await readAnnotations(output)).pages[0].annotations.at(-1).quadPoints.length, 16);
    labels.push("shifted MediaBox, original Link and Widget, separated table cells");
    fs.writeFileSync(spec, JSON.stringify({ highlights: [{ page: 1, text: "x".repeat(241) }] }));
    const rejected = spawnSync(process.execPath, [generator, source, variant, spec], { encoding: "utf8" });
    assert.equal(rejected.status, 1);
    assert.match(rejected.stderr, /240 characters/);
    assert.equal(fs.existsSync(variant), false);
    labels.push("long highlight rejected before writing");

    const cases = [
      ["navigation_changed", (pdf, pg) => pg.node.Annots().remove(0)],
      ["navigation_changed", (pdf, pg) => pg.node.Annots().push(pg.node.Annots().get(0))],
      ["popup", (pdf, pg) => pg.node.addAnnot(pdf.context.register(pdf.context.obj({ Subtype: "Popup" })))],
      ["non_highlight_comment", (pdf, pg) => pg.node.addAnnot(pdf.context.register(pdf.context.obj({ Subtype: "Text" })))],
      ["comment_metadata", (pdf, pg, annot) => annot.set(PDFName.of("Subj"), PDFName.of("comment"))],
      ["content_stream_changed", (pdf, pg) => pg.drawText("Changed")],
      ["geometry_changed", (pdf, pg) => pg.setMediaBox(20, 20, 400, 400)],
      ["opaque_highlight", (pdf, pg, annot) => annot.set(PDFName.of("CA"), pdf.context.obj(0.46))],
      ["invalid_opacity", (pdf, pg, annot) => annot.set(PDFName.of("CA"), pdf.context.obj(0.41))],
      ["overlapping_highlights", (pdf, pg) => pg.node.Annots().push(pg.node.Annots().get(2))],
      ["excessive_highlight_density", (pdf, pg, annot) => {
        annot.set(PDFName.of("Rect"), pdf.context.obj([20, 40, 390, 150]));
        annot.set(PDFName.of("QuadPoints"), pdf.context.obj([20, 150, 390, 150, 20, 40, 390, 40]));
      }],
    ];
    for (const [error, mutate] of cases) {
      const pdf = await PDFDocument.load(fs.readFileSync(output));
      const pg = pdf.getPage(0);
      mutate(pdf, pg, pg.node.Annots().lookup(2));
      fs.writeFileSync(variant, await pdf.save());
      const result = await check(source, variant);
      assert.ok(result.errors.includes(`page_1:${error}`), JSON.stringify(result));
      labels.push(error);
    }
    return { passed: true, checks: labels };
  } finally {
    fs.rmSync(dir, { recursive: true, force: true });
  }
}

async function main() {
  if (process.argv.length === 3 && process.argv[2] === "--self-test") {
    console.log(JSON.stringify(await selfTest(), null, 2));
    return;
  }
  if (process.argv.length < 4) {
    usage();
    process.exitCode = 2;
    return;
  }
  const source = process.argv[2];
  const output = process.argv[3];
  const expectedIndex = process.argv.indexOf("--expected-count");
  const expected = expectedIndex >= 0 ? Number(process.argv[expectedIndex + 1]) : undefined;
  if (expected !== undefined && (!Number.isInteger(expected) || expected < 0)) throw new Error("--expected-count must be nonnegative");
  const result = await check(source, output, expected);
  console.log(JSON.stringify(result, null, 2));
  if (!result.passed) process.exitCode = 1;
}

main().catch((error) => {
  console.error(JSON.stringify({ passed: false, errors: [error.message] }, null, 2));
  process.exitCode = 1;
});
