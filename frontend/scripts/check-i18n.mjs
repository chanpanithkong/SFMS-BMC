// Fails the build when a used text has no Khmer translation, or when text is hard-coded (FR-I18N-05).
// `node scripts/check-i18n.mjs --list` prints the missing texts as JSON.
import fs from "node:fs";
import path from "node:path";
import ts from "typescript";

const FILE = "src/messages/km.json";
const km = fs.existsSync(FILE) ? JSON.parse(fs.readFileSync(FILE, "utf8")) : {};
// Properties whose English text the shared components translate themselves
const TRANSLATED = new Set(["title", "subtitle", "description", "label", "action", "hint", "text", "empty", "placeholder"]);
const ALLOWED = /^(SHF|Telegram|[\s@#·:().,%/–—→0-9]*)$/;
const used = new Map();
const problems = [];

const files = (dir) => fs.readdirSync(dir, { withFileTypes: true }).flatMap((e) => (e.isDirectory() ? files(path.join(dir, e.name)) : [path.join(dir, e.name)]));

function literals(node) {
  if (!node) return [];
  if (ts.isStringLiteral(node) || ts.isNoSubstitutionTemplateLiteral(node)) return [node.text];
  if (ts.isConditionalExpression(node)) return [...literals(node.whenTrue), ...literals(node.whenFalse)];
  if (ts.isParenthesizedExpression(node) || ts.isJsxExpression(node)) return literals(node.expression);
  return [];
}

for (const file of files("src").filter((f) => /\.tsx?$/.test(f) && !f.endsWith("manifest.ts"))) {
  const source = ts.createSourceFile(file, fs.readFileSync(file, "utf8"), ts.ScriptTarget.Latest, true);
  const at = (node) => `${file}:${source.getLineAndCharacterOfPosition(node.getStart()).line + 1}`;
  const add = (node, texts) => texts.filter((t) => t && !ALLOWED.test(t)).forEach((t) => used.has(t) || used.set(t, at(node)));
  const visit = (node) => {
    if (ts.isCallExpression(node) && ["tr", "msg"].includes(node.expression.getText())) {
      add(node, literals(node.arguments[0]));
      if (ts.isTemplateExpression(node.arguments[0])) problems.push(`${at(node)} tr() needs plain text with {values}`);
    } else if (ts.isJsxAttribute(node)) {
      const name = node.name.getText();
      const own = /^[A-Z]/.test(node.parent.parent.tagName.getText());
      if (name === "aria-label" || name === "alt" || (!own && ["title", "placeholder"].includes(name))) {
        if (literals(node.initializer).length) problems.push(`${at(node)} hard-coded ${name}`);
      } else if (own && TRANSLATED.has(name)) add(node, literals(node.initializer));
    } else if (ts.isJsxText(node) && !ALLOWED.test(node.text.trim())) problems.push(`${at(node)} hard-coded text "${node.text.trim()}"`);
    ts.forEachChild(node, visit);
  };
  visit(source);
}

const values = (text) => [...text.matchAll(/\{(\w+)\}/g)].map((m) => m[1]).sort().join();
const missing = [...used.keys()].filter((t) => !km[t]);
if (process.argv.includes("--list")) {
  console.log(JSON.stringify(missing, null, 1));
  process.exit(0);
}
for (const t of missing) problems.push(`${used.get(t)} no Khmer text for "${t}"`);
for (const [en, text] of Object.entries(km)) {
  if (!used.has(en)) problems.push(`${FILE} "${en}" is not used`);
  if ([...new Set(values(en).split(","))].join() !== [...new Set(values(text).split(","))].join()) problems.push(`${FILE} "${en}" has different {values}`);
}
if (problems.length) {
  console.error(problems.join("\n"));
  process.exit(1);
}
console.log(`i18n: ${used.size} texts in English and Khmer`);
