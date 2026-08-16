/**
 * T-W1 / TP-06: Interface (apps/web) must not import domain internals.
 * Forbidden: ailos_domain, packages/domain, @ailos/domain, relative domain paths.
 */
import { readdirSync, readFileSync, statSync } from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";

const here = path.dirname(fileURLToPath(import.meta.url));
const webSrcRoot = path.resolve(here, "../src");

const FORBIDDEN_IMPORT_PATTERNS: RegExp[] = [
  /\bfrom\s+["']ailos_domain(?:\/[^"']*)?["']/,
  /\bimport\s+["']ailos_domain(?:\/[^"']*)?["']/,
  /\bfrom\s+["']@ailos\/domain(?:\/[^"']*)?["']/,
  /\bimport\s+["']@ailos\/domain(?:\/[^"']*)?["']/,
  /\bfrom\s+["'][^"']*packages\/domain[^"']*["']/,
  /\bimport\s+["'][^"']*packages\/domain[^"']*["']/,
  /\bfrom\s+["'][^"']*ailos_domain[^"']*["']/,
  /\bimport\s+["'][^"']*ailos_domain[^"']*["']/,
];

function listSourceFiles(dir: string): string[] {
  const out: string[] = [];
  for (const name of readdirSync(dir)) {
    const full = path.join(dir, name);
    const st = statSync(full);
    if (st.isDirectory()) {
      out.push(...listSourceFiles(full));
      continue;
    }
    if (/\.(ts|tsx|js|jsx)$/.test(name)) out.push(full);
  }
  return out;
}

function findForbiddenImports(filePath: string): string[] {
  const text = readFileSync(filePath, "utf8");
  const hits: string[] = [];
  for (const line of text.split(/\r?\n/)) {
    const trimmed = line.trim();
    if (!trimmed || trimmed.startsWith("//") || trimmed.startsWith("*")) continue;
    for (const re of FORBIDDEN_IMPORT_PATTERNS) {
      if (re.test(line)) {
        hits.push(`${path.relative(webSrcRoot, filePath)}: ${trimmed}`);
        break;
      }
    }
  }
  return hits;
}

describe("T-W1 architecture boundary", () => {
  it("apps/web/src must not import packages/domain internals", () => {
    const files = listSourceFiles(webSrcRoot);
    expect(files.length).toBeGreaterThan(0);
    const violations = files.flatMap(findForbiddenImports);
    expect(violations).toEqual([]);
  });

  it("package.json must not declare a domain dependency", () => {
    const pkg = JSON.parse(
      readFileSync(path.resolve(here, "../package.json"), "utf8"),
    ) as {
      dependencies?: Record<string, string>;
      devDependencies?: Record<string, string>;
    };
    const deps = {
      ...(pkg.dependencies ?? {}),
      ...(pkg.devDependencies ?? {}),
    };
    expect(Object.keys(deps)).not.toContain("ailos_domain");
    expect(Object.keys(deps)).not.toContain("@ailos/domain");
    expect(Object.keys(deps)).toContain("@ailos/contracts");
  });
});
