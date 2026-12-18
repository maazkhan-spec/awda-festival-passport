// Exercises the exact inline script with a minimal offline DOM. No real pilot data.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import vm from "node:vm";
const path = process.argv[2] || new URL("./slips.html", import.meta.url);
const html = readFileSync(path, "utf8");
const script = html.match(/<script>([\s\S]+?)<\/script>/)[1];

const makePage = ({ duplicateOnly = false, noCrypto = false } = {}) => {
  let randomIndex = 0, printCount = 0;
  const ids = Object.fromEntries(["count","print","slips","status","error","generate","sample"]
    .map(id => [id, {
      value: "",
      textContent: "",
      addEventListener(type, callback) { this[type] = callback; },
      focus() { this.focused = true; },
      replaceChildren(fragment) { this.children = fragment.children; }
    }]));
  ids.print.disabled = true;
  ids.sample.content = { cloneNode() {
    const code = { textContent: "" };
    return { code, querySelector(selector) { assert.equal(selector, ".code"); return code; } };
  } };
  const crypto = noCrypto ? undefined : { getRandomValues(bytes) {
    let serial = duplicateOnly ? 0 : randomIndex++ % 2 === 0 ? randomIndex : randomIndex - 1;
    for (let i = bytes.length - 1; i >= 0; i--) { bytes[i] = serial % 256; serial >>>= 8; }
    return bytes;
  } };
  vm.runInNewContext(script, {
    document: {
      getElementById(id) { return ids[id]; },
      createDocumentFragment() { return { children: [], appendChild(node) { this.children.push(node); } }; }
    },
    window: { crypto, print() { printCount++; } }
  });
  return {
    ids,
    intent(n) { ids.count.value = n; ids.generate.click(); },
    codes() { return (ids.slips.children || []).map(node => node.code.textContent); },
    printed() { return printCount; }
  };
};

const page = makePage();
assert.equal(page.ids.print.disabled, true);
page.ids.print.click();
assert.equal(page.printed(), 0);
for (const invalid of ["","0","101","2.5","1e1","-1"]) {
  page.intent(invalid);
  assert.match(page.ids.error.textContent, /whole number/);
  assert.equal(page.ids.count.focused, true);
  assert.deepEqual(page.codes(), []);
}
page.intent("20");
const first=page.codes();
assert.equal(first.length,20);
page.ids.count.value="100";
assert.deepEqual(page.codes(),first);
page.intent("100");
const second=page.codes();
assert.equal(second.length,100);
assert.equal(new Set([...first,...second]).size,120);
assert.ok([...first,...second].every(x => /^B-[0-9A-F]{12}$/.test(x)));
assert.equal(page.ids.status.textContent,"Ready to print: 100 slips.");
assert.equal(page.printed(),0);
page.ids.print.click();
assert.equal(page.printed(),1);
page.intent("101");
assert.deepEqual(page.codes(),second);
for(const mode of [{duplicateOnly:true},{noCrypto:true}]) {
  const disabled=makePage(mode);
  disabled.intent("2");
  assert.equal(disabled.ids.print.disabled,true);
  assert.match(disabled.ids.error.textContent,/unavailable/);
  assert.deepEqual(disabled.codes(),[]);
}
assert.match(html, /default-src 'none'/);
assert.match(html, /@media print/);
assert.match(html, /break-inside:avoid/);
assert.equal([...html.matchAll(/lang="ar" dir="rtl"/g)].length,4);
assert.doesNotMatch(html, /localStorage|sessionStorage|indexedDB|fetch\(|XMLHttpRequest|Math\.random|https?:\/\//);
console.log("Offline slip behavior passed: bounds, 120 unique codes despite collisions, replay, no RNG, explicit print, bilingual markup, privacy.");
