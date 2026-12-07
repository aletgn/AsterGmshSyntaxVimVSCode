const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");

const root = path.resolve(__dirname, "..");
const binary = path.dirname(process.execPath);
const candidates = [
  process.env.VSCODE_APP_ROOT,
  path.join(binary, "resources", "app"),
  path.join(binary, "..", "Resources", "app"),
  "/usr/share/code/resources/app",
  "/snap/code/current/usr/share/code/resources/app"
].filter(Boolean);
const app = candidates.find(folder =>
  fs.existsSync(path.join(folder, "package.json")) &&
  (fs.existsSync(path.join(folder, "node_modules.asar")) || fs.existsSync(path.join(folder, "node_modules")))
);
assert(app, "Set VSCODE_APP_ROOT to the installed VS Code resources/app directory.");

function findEngine(name) {
  for (const folder of ["node_modules.asar", "node_modules"]) {
    try {
      return require.resolve(path.join(app, folder, name));
    } catch (error) {
      if (error.code !== "MODULE_NOT_FOUND") throw error;
    }
  }
  throw new Error("The running process cannot load " + name +
    " from VS Code. Use the installed VS Code executable with ELECTRON_RUN_AS_NODE=1.");
}

const textmate = require(findEngine("vscode-textmate"));
const onigurumaPath = findEngine("vscode-oniguruma");
const oniguruma = require(onigurumaPath);
const wasmPath = path.join(path.dirname(onigurumaPath), "onig.wasm");

function readJson(filename) {
  return JSON.parse(fs.readFileSync(filename, "utf8"));
}

function registerGrammars(extensionFolder, registry) {
  const manifest = readJson(path.join(extensionFolder, "package.json"));
  for (const grammar of manifest.contributes.grammars) {
    registry.set(grammar.scopeName, path.join(extensionFolder, grammar.path));
  }
  return manifest.contributes.grammars[0].scopeName;
}

function checkFixture(grammar, test, absence) {
  const source = fs.readFileSync(path.join(__dirname, "fixtures", test.file), "utf8");
  const lines = source.split(/\r?\n/);
  let state = null;
  const tokens = lines.map(line => {
    const result = grammar.tokenizeLine(line, state);
    assert(!result.stoppedEarly, test.file + ": tokenisation stopped early");
    state = result.ruleStack;
    return result.tokens;
  });
  for (const [line, needle, , expected, occurrence, span] of test.cases) {
    const label = test.file + ":" + line + " " + needle;
    let column = -1;
    for (let count = 0; count < occurrence; count++) {
      column = lines[line - 1].indexOf(needle, column + 1);
      assert(column >= 0, label + ": fixture token missing");
    }
    for (let position = column; position < column + span; position++) {
      const token = tokens[line - 1].find(item =>
        position >= item.startIndex && position < item.endIndex
      );
      assert(token, label + ": no token at column " + (position + 1));
      const scopes = token.scopes;
      if (expected === null) {
        assert(!scopes.some(scope => absence.test(scope)), label + ": " + scopes.join(" "));
      } else {
        assert(scopes.some(scope => scope === expected || scope.startsWith(expected + ".")),
          label + ": expected " + expected + ", got " + scopes.join(" "));
      }
    }
  }
}

async function main() {
  const targets = {
    aster: ["codeastersyntax", /^(support\.function|variable\.parameter)\..*\.aster$/],
    gmsh: ["gmshsyntax", /^(keyword\.(control|other|operator\.boolean)|storage\.type|support\.|variable\.other).*\.gmsh$/]
  };
  const args = process.argv.slice(2);
  assert(args.length === 0 || (args.length === 2 && args[0] === "--language" &&
    Object.hasOwn(targets, args[1])), "Usage: test_textmate.cjs [--language aster|gmsh]");
  const languages = args.length ? [args[1]] : Object.keys(targets);
  const fixtures = readJson(path.join(__dirname, "highlighting.json"));
  const grammarFiles = new Map();
  if (languages.includes("aster")) {
    registerGrammars(path.join(app, "extensions", "python"), grammarFiles);
  }
  await oniguruma.loadWASM(fs.readFileSync(wasmPath));
  const registry = new textmate.Registry({
    onigLib: Promise.resolve({
      createOnigScanner: patterns => new oniguruma.OnigScanner(patterns),
      createOnigString: value => new oniguruma.OnigString(value)
    }),
    loadGrammar: async scope => {
      const filename = grammarFiles.get(scope);
      return filename ? textmate.parseRawGrammar(fs.readFileSync(filename, "utf8"), filename) : null;
    }
  });
  let count = 0;
  for (const language of languages) {
    const [extension, absence] = targets[language];
    const scope = registerGrammars(path.join(root, "vscode", extension), grammarFiles);
    checkFixture(await registry.loadGrammar(scope), fixtures[language], absence);
    count += fixtures[language].cases.length;
  }
  console.log(count + " TextMate highlighting checks passed");
  registry.dispose();
}

main().catch(error => {
  console.error(error.message);
  process.exitCode = 1;
});
