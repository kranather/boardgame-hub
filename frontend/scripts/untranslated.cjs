// Lists the texts of the interface that are still written in the code instead
// of the translation files (F6-04): text of JSX elements, a few attributes
// (placeholder, title, alt, aria-label) and strings that look like a sentence.
// Brand names, example values and log messages show up too: read the list,
// it is not a test. Usage: `pnpm i18n:untranslated [file...]` (default: src).
const fs = require('fs');
const path = require('path');
const ts = require('typescript');

const SKIP_FILE = /\.test\.|[\\/]ui[\\/]|[\\/]i18n[\\/]|types\.ts$|\.d\.ts$|setupTests|test-utils/;
const files = [];
const walk = (target) => {
  if (fs.statSync(target).isDirectory()) {
    for (const name of fs.readdirSync(target)) walk(path.join(target, name));
  } else if (/\.(ts|tsx)$/.test(target) && !SKIP_FILE.test(target)) {
    files.push(target);
  }
};
for (const target of process.argv.length > 2 ? process.argv.slice(2) : ['src']) walk(target);

const CLASSES = /^(flex|border|text-|bg-|h-|w-|px|py|grid|rounded|absolute|relative|space|gap|cursor|hover|opacity|group)| (flex|px-|py-|bg-|text-|border|rounded|hover:|cursor|items-|justify)/;
const ATTRS = ['placeholder', 'title', 'alt', 'aria-label', 'label'];

let count = 0;
for (const file of files) {
  const source = fs.readFileSync(file, 'utf8');
  const sf = ts.createSourceFile(file, source, ts.ScriptTarget.Latest, true, file.endsWith('x') ? ts.ScriptKind.TSX : ts.ScriptKind.TS);
  const found = [];
  const lineOf = (node) => sf.getLineAndCharacterOfPosition(node.getStart()).line + 1;
  const visit = (node) => {
    if (ts.isJsxText(node)) {
      const text = node.text.replace(/\s+/g, ' ').trim();
      if (/[A-Za-z]{2}/.test(text)) found.push([lineOf(node), 'text', text]);
    } else if (ts.isJsxAttribute(node) && node.initializer && ts.isStringLiteral(node.initializer) && ATTRS.includes(node.name.text)) {
      if (node.initializer.text) found.push([lineOf(node), node.name.text, node.initializer.text]);
    } else if (ts.isStringLiteral(node) || ts.isNoSubstitutionTemplateLiteral(node) || ts.isTemplateExpression(node)) {
      if (ts.isJsxAttribute(node.parent) || ts.isImportDeclaration(node.parent) || ts.isExportDeclaration(node.parent)) return;
      const text = node.getText().slice(1, -1);
      const sentence = /[A-Za-z]{3,} [A-Za-z]/.test(text) || (/^[A-Z][a-z]{3,}/.test(text) && !/^[A-Z][a-z]+[A-Z]/.test(text) && !text.includes('-'));
      if (sentence && !CLASSES.test(text)) found.push([lineOf(node), 'string', node.getText()]);
    }
    ts.forEachChild(node, visit);
  };
  visit(sf);
  for (const [line, kind, text] of found) {
    console.log(`${file}:${line}  ${kind}: ${text.slice(0, 120)}`);
    count += 1;
  }
}
console.log(`\n${count} text(s) outside the translation files.`);
