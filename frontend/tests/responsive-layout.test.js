import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";

const readStyles = (path) =>
  readFileSync(new URL(path, import.meta.url), "utf8");

function mediaBlock(styles, maxWidth) {
  const marker = `@media (max-width: ${maxWidth}px)`;
  const start = styles.indexOf(marker);
  assert.notEqual(start, -1, `Missing ${marker}`);

  const openingBrace = styles.indexOf("{", start);
  let depth = 1;
  for (let index = openingBrace + 1; index < styles.length; index += 1) {
    if (styles[index] === "{") depth += 1;
    if (styles[index] === "}") depth -= 1;
    if (depth === 0) return styles.slice(openingBrace + 1, index);
  }
  assert.fail(`Unclosed ${marker} block`);
}

function ruleBlock(styles, selector) {
  const escapedSelector = selector.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
  const match = styles.match(new RegExp(`${escapedSelector}\\s*\\{([^}]*)\\}`));
  assert.ok(match, `Missing CSS rule for ${selector}`);
  return match[1];
}

test("home illustration scales to the available mobile width", () => {
  const styles = readStyles("../src/features/home/HomePage.css");
  const tablet = mediaBlock(styles, 800);
  const narrowPhone = mediaBlock(styles, 480);

  assert.match(ruleBlock(tablet, ".hero"), /flex-direction:\s*column/);
  assert.match(ruleBlock(tablet, ".animal-decoration"), /width:\s*min\(100%,\s*330px\)/);
  assert.match(ruleBlock(tablet, ".circle-one"), /width:\s*85%/);
  assert.match(ruleBlock(narrowPhone, ".navbar"), /height:\s*auto/);
});

test("game controls fit narrow screens without fixed-width cards", () => {
  const styles = readStyles("../src/features/game/styles/GamePage.css");
  const mobile = mediaBlock(styles, 420);

  assert.match(ruleBlock(styles, ".game-card"), /width:\s*min\(100%,\s*760px\)/);
  assert.match(ruleBlock(mobile, ".game-page-shell"), /padding:\s*20px 12px/);
  assert.match(ruleBlock(mobile, ".game-card"), /padding:\s*20px 14px/);
  assert.match(ruleBlock(mobile, ".game-topbar"), /flex-direction:\s*column/);
  assert.match(ruleBlock(mobile, ".brand-pill"), /align-self:\s*flex-end/);
  assert.match(ruleBlock(mobile, ".question-counter"), /padding-top:\s*4px/);
});

test("admin lists and dialogs adapt to mobile viewport widths", () => {
  const animalStyles = readStyles("../src/features/admin/animals/AnimalAdminPage.css");
  const questionStyles = readStyles("../src/features/admin/questions/QuestionAdminPage.css");
  const animalMobile = mediaBlock(animalStyles, 640);
  const questionMobile = mediaBlock(questionStyles, 640);

  assert.match(ruleBlock(animalMobile, ".animais-toolbar"), /flex-direction:\s*column/);
  assert.match(ruleBlock(animalMobile, ".animais-linha"), /grid-template-columns:\s*1fr auto/);
  assert.match(ruleBlock(animalMobile, ".animais-modal"), /100dvh/);
  assert.match(ruleBlock(questionMobile, ".perguntas-toolbar"), /flex-direction:\s*column/);
  assert.match(ruleBlock(questionMobile, ".perguntas-linha"), /grid-template-columns:\s*1fr auto/);
  assert.match(questionMobile, /\.perguntas-campo-rodape\s*\{[^}]*flex-wrap:\s*wrap/s);
});

test("mobile login layout can scroll vertically on short screens", () => {
  const styles = readStyles("../src/styles/global.css");
  const mobile = mediaBlock(styles, 520);

  assert.match(ruleBlock(mobile, ".page-shell"), /overflow-y:\s*auto/);
  assert.match(ruleBlock(mobile, "footer"), /position:\s*static/);
});
