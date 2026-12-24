/**
 * NFR-30: Khmer text keeps its shape. Difficult words are drawn by a real browser with the fonts and styles of the
 * built application and compared with the approved pictures in e2e/khmer.
 *
 *   npm run build && npm run e2e
 *   APPROVE=1 npm run e2e      keeps the pictures of now as the approved ones: let a Khmer reader look at them first
 */
import assert from "node:assert/strict";
import { mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { after, before, test } from "node:test";
import { browser, serve } from "./app.mjs";

const SAMPLES = [
  "ប្រព័ន្ធគ្រប់គ្រងទំនាក់ទំនងអតិថិជន", // two consonants under one another
  "ស្ត្រី សង្គ្រាម ឥន្ទ្រី", // three levels
  "ភ្លើង ខ្មែរ ក្រៅ ស្រែ", // vowels on both sides of a cluster
  "ញ្ញ បញ្ញា ជំនាញ", // this letter changes its foot
  "ប៊ី ប៉ុន្តែ ស៊ុត ម៉ឺន", // register shifters that move below under a vowel
  "ខ្ញុំ កុំ ត្រឹមត្រូវ", // marks above and below together
  "ចំណូលចិត្ត ការអនុញ្ញាត កិច្ចព្រមព្រៀង",
  "ធ្វើឱ្យ សំណើសុំឯកជនភាព រាជធានីភ្នំពេញ",
  "០១២៣៤៥៦៧៨៩ ១.៥០០.០០០៛ ថ្ងៃទី២៤ ខែធ្នូ",
];
const FOLDER = new URL("./khmer/", import.meta.url);
/** Share of the ink that may lie elsewhere: other systems smooth the edges of letters differently. */
const TOLERANCE = 0.12;

let app, chrome, page;
before(async () => {
  app = await serve();
  chrome = await browser();
  page = await chrome.newPage({ viewport: { width: 1100, height: 700 } });
  await page.addInitScript(() => localStorage.setItem("app.lang", "km"));
  await page.goto(`${app.url}/login`, { waitUntil: "networkidle" });
});
after(async () => {
  await chrome?.close();
  app?.stop();
});

/** The text as the application draws it, dark on white. */
async function draw(text, css = "") {
  await page.evaluate(async ([text, css]) => {
    document.getElementById("sample")?.remove();
    const p = document.createElement("p");
    p.id = "sample";
    p.className = "khmer-safe";
    p.style.cssText = `position:fixed;top:0;left:0;z-index:999;width:900px;padding:16px;font-size:40px;background:#fff;color:#000;${css}`;
    p.textContent = text;
    document.body.append(p);
    await document.fonts.ready;
  }, [text, css]);
  return page.locator("#sample").screenshot();
}

/** How much of the ink lies elsewhere, after a light blur. */
const difference = (a, b) =>
  page.evaluate(async (pictures) => {
    const read = async (data) => {
      const image = new Image();
      image.src = `data:image/png;base64,${data}`;
      await image.decode();
      const canvas = new OffscreenCanvas(932, 160);
      const g = canvas.getContext("2d");
      g.fillStyle = "#fff";
      g.fillRect(0, 0, 932, 160);
      g.filter = "blur(1.5px)";
      g.drawImage(image, 0, 0);
      return g.getImageData(0, 0, 932, 160).data;
    };
    const [x, y] = await Promise.all(pictures.map(read));
    let apart = 0, ink = 0;
    for (let i = 0; i < x.length; i += 4) {
      apart += Math.abs(x[i] - y[i]);
      ink += 510 - x[i] - y[i];
    }
    return apart / ink;
  }, [a.toString("base64"), b.toString("base64")]);

for (const [i, text] of SAMPLES.entries())
  test(`sample ${i + 1} looks as approved: ${text}`, async () => {
    const now = await draw(text);
    const file = new URL(`${i + 1}.png`, FOLDER);
    if (process.env.APPROVE) {
      mkdirSync(FOLDER, { recursive: true });
      writeFileSync(file, now);
    }
    const apart = await difference(readFileSync(file), now);
    console.log(`  ${(apart * 100).toFixed(1)}% apart`);
    assert.ok(apart <= TOLERANCE, `${(apart * 100).toFixed(1)}% of the ink lies elsewhere`);
  });

test("the comparison notices broken text", async () => {
  // A joiner after each U+17D2 stops the letter below from being formed: the classic way Khmer breaks.
  for (const [i, text] of SAMPLES.entries()) {
    if (i === SAMPLES.length - 1) continue; // mostly digits: two broken letters are lost in the tolerance
    const broken = await draw(text.replaceAll("\u17d2", "\u17d2\u200c"));
    const apart = await difference(readFileSync(new URL(`${i + 1}.png`, FOLDER)), broken);
    assert.ok(apart > TOLERANCE * 2, `sample ${i + 1}: only ${(apart * 100).toFixed(1)}% apart`);
  }
  const otherFont = await draw(SAMPLES[0], "font-family:serif");
  assert.ok((await difference(readFileSync(new URL("1.png", FOLDER)), otherFont)) > TOLERANCE, "another font went unnoticed");
});

test("every sign comes from the font we ship, whatever the computer has", async () => {
  await draw(SAMPLES.join(""));
  const tools = await page.context().newCDPSession(page);
  await tools.send("DOM.enable");
  await tools.send("CSS.enable");
  const { root } = await tools.send("DOM.getDocument");
  const { nodeId } = await tools.send("DOM.querySelector", { nodeId: root.nodeId, selector: "#sample" });
  const { fonts } = await tools.send("CSS.getPlatformFontsForNode", { nodeId });
  assert.deepEqual(fonts.filter((f) => !f.isCustomFont), []);
});

test("no letter is cut off by its line", async () => {
  await draw(SAMPLES.join(" "), "font-size:16px;width:300px;overflow:hidden");
  const cut = await page.evaluate(() => {
    const p = document.getElementById("sample");
    return p.scrollHeight > p.clientHeight + 1 || parseFloat(getComputedStyle(p).lineHeight) < 16 * 1.5;
  });
  assert.equal(cut, false);
});
