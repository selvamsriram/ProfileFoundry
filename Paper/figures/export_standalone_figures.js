#!/usr/bin/env node
const fs = require("fs");
const path = require("path");
const { pathToFileURL } = require("url");
const { chromium } = require("playwright");

const here = __dirname;
const htmlPath = path.join(here, "ProfileFoundry Figures (standalone).html");
const chromePath = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome";

const figures = [
  ["figA", "pf_fig_a_complete_object.png"],
  ["figB", "pf_fig_b_constraint_cascade.png"],
  ["figC", "pf_fig_c_household_sankey.png"],
  ["figD", "pf_fig_d_age_atlas.png"],
  ["figE", "pf_fig_e_education_career_finance.png"],
  ["figF", "pf_fig_f_temporal_replay.png"],
  ["figG", "pf_fig_g_outlier_policy.png"],
  ["figH", "pf_fig_h_audit_attachment.png"],
  ["figI", "pf_fig_i_validation_gap_matrix.png"],
  ["figJ", "pf_fig_j_release_inventory.png"],
  ["figK", "pf_fig_k_validation_target_audit.png"],
  ["figL", "pf_fig_l_release_evidence_overview.png"],
];

async function normalizeFigureDom(page) {
  await page.evaluate(() => {
    const palette = {
      charcoal: "#3c3c46",
      gold: "#b07d2b",
      green: "#3f7d4f",
      magenta: "#a8487f",
      purple: "#6b5aa6",
      rust: "#a8503a",
      blue: "#3d6fa3",
      muted: "#5a6472",
      teal: "#2f8079",
      border: "#ddd9cf",
      rule: "#ece9e1",
      paper: "#f7f5ef",
      text: "#2c2c34",
      soft: "#f6f6f4",
    };
    const mono = "'IBM Plex Mono', ui-monospace, SFMono-Regular, Menlo, monospace";
    const sans = "'Helvetica Neue', Arial, sans-serif";

    function cardFor(id) {
      const inner = document.getElementById(id);
      if (!inner) return null;
      let node = inner;
      while (node && node !== document.body) {
        const style = window.getComputedStyle(node);
        const rect = node.getBoundingClientRect();
        const hasCardBorder = style.borderTopStyle !== "none" && style.borderTopColor === "rgb(221, 217, 207)";
        if (rect.width >= 600 && hasCardBorder && style.backgroundColor === "rgb(255, 255, 255)") return node;
        node = node.parentElement;
      }
      return inner;
    }

    function removeInternalLatexDuplicates() {
      document.querySelectorAll("span").forEach((span) => {
        const text = span.textContent.trim();
        if (/^FIG [A-Z]$/.test(text) || /^(double column|single)\s*·/i.test(text)) span.remove();
      });

      document.querySelectorAll("div").forEach((div) => {
        const text = div.textContent.trim();
        const isInternalCaption = /^Figure [A-Z]\./.test(text);
        if (isInternalCaption && !div.querySelector("svg") && div.querySelectorAll("*").length <= 2) div.remove();
      });

      "ABCDEFGHIJKL".split("").forEach((letter) => {
        const card = cardFor(`fig${letter}`);
        if (!card) return;
        const header = card.firstElementChild;
        if (header) {
          header.style.alignItems = "center";
          header.style.justifyContent = "flex-start";
          header.style.paddingBottom = "13px";
        }
      });
    }

    function shell(title, id, width, bodyHtml) {
      return `
        <div style="width:${width}px;max-width:100%;margin:0 auto 60px;background:#fff;border:1px solid ${palette.border};border-radius:12px;box-shadow:0 1px 3px rgba(40,38,32,.07),0 18px 44px rgba(40,38,32,.05);padding:26px 28px 24px;">
          <div style="display:flex;align-items:center;justify-content:flex-start;border-bottom:1px solid ${palette.rule};padding-bottom:13px;margin-bottom:20px;">
            <div style="font:600 ${width > 700 ? "25px" : "21px"} ${sans};color:${palette.text};">${title}</div>
          </div>
          <div id="${id}">${bodyHtml}</div>
        </div>`;
    }

    function chip(text, fg, bg) {
      return `<span style="font:600 12px ${mono};color:${fg};background:${bg};border-radius:5px;padding:5px 8px;white-space:nowrap;">${text}</span>`;
    }

    function heatColor(v) {
      if (v === 0) return { bg: "#f7f5ef", fg: palette.muted };
      if (v >= 0.118) return { bg: palette.magenta, fg: "#fff" };
      if (v >= 0.105) return { bg: "#b96178", fg: "#fff" };
      if (v >= 0.095) return { bg: "#bc8350", fg: "#fff" };
      if (v >= 0.070) return { bg: "#d8bf86", fg: palette.charcoal };
      if (v >= 0.020) return { bg: "#e8dfc9", fg: palette.charcoal };
      return { bg: "#f2f0e8", fg: palette.muted };
    }

    function validationGapMatrix() {
      const rows = [
        ["US", 35000, 0.104, 0.100, 0.004, 0.091, 0.075],
        ["UK", 20000, 0.101, 0.093, 0.011, 0.095, 0.075],
        ["IN", 20000, 0.124, 0.124, 0.002, 0.104, 0.089],
        ["CA", 8000, 0.109, 0.102, 0.007, 0.080, 0.074],
        ["AU", 7000, 0.116, 0.102, 0.010, 0.083, 0.078],
      ];
      const attrs = ["age M", "age F", "educ.", "marital"];
      const cells = rows.map((r) => {
        const vals = r.slice(2, 6).map((v) => {
          const c = heatColor(v);
          const star = v > 0.10 ? "*" : "";
          return `<div style="background:${c.bg};color:${c.fg};border-radius:4px;padding:10px 4px;text-align:center;font:700 13px ${mono};">${v.toFixed(3)}${star}</div>`;
        }).join("");
        return `
          <div style="display:grid;grid-template-columns:44px repeat(4,1fr);gap:4px;align-items:stretch;">
            <div style="font:700 13px ${sans};color:${palette.text};display:flex;align-items:center;">${r[0]}</div>
            ${vals}
          </div>`;
      }).join("");
      const header = `
        <div style="display:grid;grid-template-columns:44px repeat(4,1fr);gap:4px;margin-bottom:7px;">
          <div style="font:700 11px ${mono};color:${palette.muted};letter-spacing:.08em;text-transform:uppercase;">locale</div>
          ${attrs.map((a) => `<div style="font:700 10px ${mono};color:${palette.muted};letter-spacing:.06em;text-transform:uppercase;text-align:center;">${a}</div>`).join("")}
        </div>`;
      return shell("Validation gap matrix", "figI", 644, `
        <div style="display:flex;gap:6px;flex-wrap:wrap;margin-bottom:14px;">
          ${chip("target <= 0.10", palette.rust, "#f4e9e4")}
          ${chip("90k profiles", palette.teal, "#e8f1ef")}
          ${chip("suite pass 100%", palette.green, "#e8f1e9")}
        </div>
        ${header}
        <div style="display:grid;gap:5px;">${cells}</div>
        <div style="font:500 12px/1.45 ${sans};color:${palette.muted};margin-top:12px;">Stars mark cells above target; values are maximum bucket-share discrepancies.</div>
      `);
    }

    function releaseInventory() {
      const rows = [
        ["events.parquet", 709228, 7.09, palette.purple],
        ["relationships.parquet", 518564, 5.19, palette.magenta],
        ["addresses.parquet", 167089, 1.67, palette.teal],
        ["social_handles.parquet", 135103, 1.35, palette.blue],
        ["employment.parquet", 111955, 1.12, palette.green],
        ["profiles.jsonl", 100000, 1.00, palette.charcoal],
        ["person_objects.parquet", 100000, 1.00, palette.charcoal],
        ["profiles.parquet", 100000, 1.00, palette.charcoal],
        ["education.parquet", 74738, 0.75, palette.gold],
        ["employers.parquet", 52491, 0.52, palette.rust],
        ["households.parquet", 40338, 0.40, palette.teal],
        ["health_allergies.parquet", 36792, 0.37, palette.muted],
      ];
      const max = Math.log10(750000);
      const bars = rows.map(([name, count, per, color]) => {
        const width = 14 + (Math.log10(count) / max) * 78;
        return `
          <div style="display:grid;grid-template-columns:245px 1fr 100px 80px;gap:14px;align-items:center;">
            <div style="font:600 15px ${mono};color:${palette.text};">${name}</div>
            <div style="height:18px;background:#f1eee7;border-radius:5px;overflow:hidden;">
              <div style="height:18px;width:${width}%;background:${color};border-radius:5px;"></div>
            </div>
            <div style="font:700 15px ${mono};color:${palette.text};text-align:right;">${count.toLocaleString()}</div>
            <div style="font:600 13px ${mono};color:${palette.muted};text-align:right;">${per.toFixed(2)}x</div>
          </div>`;
      }).join("");
      return shell("Normalized release inventory", "figJ", 1264, `
        <div style="display:grid;grid-template-columns:245px 1fr 100px 80px;gap:14px;margin-bottom:9px;">
          <div style="font:700 11px ${mono};color:${palette.muted};letter-spacing:.08em;text-transform:uppercase;">release view</div>
          <div style="font:700 11px ${mono};color:${palette.muted};letter-spacing:.08em;text-transform:uppercase;">log-scaled rows</div>
          <div style="font:700 11px ${mono};color:${palette.muted};letter-spacing:.08em;text-transform:uppercase;text-align:right;">rows</div>
          <div style="font:700 11px ${mono};color:${palette.muted};letter-spacing:.08em;text-transform:uppercase;text-align:right;">per profile</div>
        </div>
        <div style="display:grid;gap:8px;">${bars}</div>
      `);
    }

    function validationTargetAudit() {
      const rows = [
        ["US", 0.075, 2, "age M, age F at/above boundary"],
        ["UK", 0.075, 1, "age M slightly above target"],
        ["IN", 0.089, 3, "age M, age F, marital"],
        ["CA", 0.074, 2, "age M, age F"],
        ["AU", 0.078, 2, "age M, age F"],
      ];
      const bars = rows.map(([loc, mean, misses, note]) => {
        const w = Math.min(100, (mean / 0.10) * 100);
        return `
          <div style="display:grid;grid-template-columns:54px 1fr 66px 78px 300px;gap:13px;align-items:center;">
            <div style="font:700 16px ${sans};color:${palette.text};">${loc}</div>
            <div style="height:24px;background:#f1eee7;border-radius:6px;position:relative;overflow:hidden;">
              <div style="height:24px;width:${w}%;background:${mean > 0.07 ? palette.gold : palette.green};border-radius:6px;"></div>
              <div style="position:absolute;left:70%;top:0;bottom:0;width:2px;background:${palette.rust};opacity:.8;"></div>
            </div>
            <div style="font:700 15px ${mono};color:${palette.text};text-align:right;">${mean.toFixed(3)}</div>
            <div style="font:700 15px ${mono};color:${misses ? palette.rust : palette.green};text-align:center;">${misses}</div>
            <div style="font:500 13.5px ${sans};color:${palette.muted};">${note}</div>
          </div>`;
      }).join("");
      return shell("Validation target audit", "figK", 1264, `
        <div style="display:grid;grid-template-columns:1fr 1fr 1fr;gap:12px;margin-bottom:18px;">
          <div style="background:#f8f1e6;border:1px solid #eadcc4;border-radius:8px;padding:14px;"><div style="font:700 26px ${mono};color:${palette.gold};">0 / 5</div><div style="font:600 13px ${sans};color:${palette.muted};">locales below mean target</div></div>
          <div style="background:#eef4ef;border:1px solid #d8e7db;border-radius:8px;padding:14px;"><div style="font:700 26px ${mono};color:${palette.green};">100%</div><div style="font:600 13px ${sans};color:${palette.muted};">declared invariant-suite pass</div></div>
          <div style="background:#f6eef3;border:1px solid #ecd7e2;border-radius:8px;padding:14px;"><div style="font:700 26px ${mono};color:${palette.magenta};">10</div><div style="font:600 13px ${sans};color:${palette.muted};">above-target attribute cells</div></div>
        </div>
        <div style="display:grid;grid-template-columns:54px 1fr 66px 78px 300px;gap:13px;margin-bottom:8px;">
          <div style="font:700 11px ${mono};color:${palette.muted};letter-spacing:.08em;text-transform:uppercase;">locale</div>
          <div style="font:700 11px ${mono};color:${palette.muted};letter-spacing:.08em;text-transform:uppercase;">mean gap · target line at 0.07</div>
          <div style="font:700 11px ${mono};color:${palette.muted};letter-spacing:.08em;text-transform:uppercase;text-align:right;">mean</div>
          <div style="font:700 11px ${mono};color:${palette.muted};letter-spacing:.08em;text-transform:uppercase;text-align:center;">misses</div>
          <div style="font:700 11px ${mono};color:${palette.muted};letter-spacing:.08em;text-transform:uppercase;">largest source</div>
        </div>
        <div style="display:grid;gap:10px;">${bars}</div>
      `);
    }

    function evidenceOverview() {
      const stats = [
        ["adult profiles", "100,000", palette.charcoal],
        ["typed events", "709,228", palette.purple],
        ["relationship edges", "518,564", palette.magenta],
        ["households", "40,338", palette.teal],
        ["employer IDs", "52,491", palette.rust],
        ["Wikidata Bloom hits", "342", palette.gold],
      ];
      const tiles = stats.map(([label, value, color]) => `
        <div style="border:1px solid #e5e1d8;border-radius:8px;padding:16px;background:#fff;">
          <div style="font:700 30px ${mono};color:${color};letter-spacing:-.03em;">${value}</div>
          <div style="font:700 12px ${mono};color:${palette.muted};letter-spacing:.08em;text-transform:uppercase;margin-top:8px;">${label}</div>
        </div>`).join("");
      const localeRows = [
        ["US", 35, palette.green], ["UK", 20, palette.teal], ["IN", 20, palette.gold],
        ["CA", 8, palette.blue], ["AU", 7, palette.purple], ["IE/NZ/PH", 10, palette.muted],
      ].map(([l, v, c]) => `
        <div style="display:grid;grid-template-columns:74px 1fr 42px;gap:10px;align-items:center;">
          <div style="font:700 13px ${sans};color:${palette.text};">${l}</div>
          <div style="height:14px;background:#f1eee7;border-radius:4px;overflow:hidden;"><div style="height:14px;width:${v * 2.4}%;background:${c};border-radius:4px;"></div></div>
          <div style="font:700 12px ${mono};color:${palette.muted};text-align:right;">${v}K</div>
        </div>`).join("");
      const multRows = [
        ["events", "7.09x", palette.purple], ["relationships", "5.19x", palette.magenta],
        ["addresses", "1.67x", palette.teal], ["employment", "1.12x", palette.green],
        ["education", "0.75x", palette.gold],
      ].map(([l, v, c]) => `<div style="display:flex;align-items:center;justify-content:space-between;border-bottom:1px solid #ece9e1;padding:8px 0;"><span style="font:600 14px ${sans};color:${palette.text};">${l}</span><span style="font:700 14px ${mono};color:${c};">${v}</span></div>`).join("");
      return shell("Release evidence overview", "figL", 1264, `
        <div style="display:grid;grid-template-columns:1.2fr .8fr .8fr;gap:18px;">
          <div style="display:grid;grid-template-columns:1fr 1fr;gap:12px;">${tiles}</div>
          <div style="border:1px solid #e5e1d8;border-radius:8px;padding:16px;background:#faf9f5;">
            <div style="font:700 12px ${mono};color:${palette.muted};letter-spacing:.08em;text-transform:uppercase;margin-bottom:14px;">locale mix</div>
            <div style="display:grid;gap:9px;">${localeRows}</div>
          </div>
          <div style="border:1px solid #e5e1d8;border-radius:8px;padding:16px;background:#faf9f5;">
            <div style="font:700 12px ${mono};color:${palette.muted};letter-spacing:.08em;text-transform:uppercase;margin-bottom:8px;">rows per profile</div>
            ${multRows}
          </div>
        </div>
      `);
    }

    function insertExtraFigures() {
      ["I", "J", "K", "L"].forEach((letter) => {
        const oldCard = cardFor(`fig${letter}`);
        if (oldCard) oldCard.remove();
      });
      const anchor = cardFor("figH") || cardFor("figA");
      const parent = anchor ? anchor.parentElement : document.body;
      parent.insertAdjacentHTML("beforeend", validationGapMatrix() + releaseInventory() + validationTargetAudit() + evidenceOverview());
    }

    insertExtraFigures();
    removeInternalLatexDuplicates();
  });
}

async function writeStaticHtml(page) {
  const html = await page.evaluate(() => {
    function cardFor(id) {
      const inner = document.getElementById(id);
      if (!inner) return null;
      let node = inner;
      while (node && node !== document.body) {
        const style = window.getComputedStyle(node);
        const rect = node.getBoundingClientRect();
        const hasCardBorder = style.borderTopStyle !== "none" && style.borderTopColor === "rgb(221, 217, 207)";
        if (rect.width >= 600 && hasCardBorder && style.backgroundColor === "rgb(255, 255, 255)") return node;
        node = node.parentElement;
      }
      return inner;
    }
    const cards = "ABCDEFGHIJKL".split("").map((letter) => cardFor(`fig${letter}`)).filter(Boolean);
    const body = cards.map((card) => card.outerHTML).join("\n");
    return `<!DOCTYPE html>
<html>
<head>
  <meta charset="utf-8">
  <title>ProfileFoundry Figures</title>
  <style>
    * { box-sizing: border-box; }
    body {
      margin: 0;
      min-height: 100vh;
      background: #e8e6df;
      font-family: -apple-system, BlinkMacSystemFont, "Helvetica Neue", Arial, sans-serif;
    }
    .figure-page {
      width: 100%;
      padding: 60px 28px;
      display: flex;
      flex-direction: column;
      gap: 0;
    }
  </style>
</head>
<body>
  <div class="figure-page">
${body}
  </div>
</body>
</html>
`;
  });
  fs.writeFileSync(htmlPath, html);
}

async function main() {
  const browser = await chromium.launch({
    executablePath: chromePath,
    headless: true,
    args: ["--allow-file-access-from-files"],
  });
  const page = await browser.newPage({
    viewport: { width: 1500, height: 1800 },
    deviceScaleFactor: 2,
  });

  await page.goto(pathToFileURL(htmlPath).href, { waitUntil: "load" });
  await page.waitForSelector("#figH", { timeout: 30000 });
  await page.waitForFunction(() => !document.body.innerText.includes("Unpacking"), null, { timeout: 30000 });
  await normalizeFigureDom(page);
  await page.waitForSelector("#figL", { timeout: 30000 });

  if (process.argv.includes("--write-static")) {
    await writeStaticHtml(page);
    console.log(`wrote ${path.basename(htmlPath)}`);
  }

  for (const [id, filename] of figures) {
    const handle = await page.evaluateHandle((targetId) => {
      const inner = document.getElementById(targetId);
      if (!inner) return null;
      let node = inner;
      while (node && node !== document.body) {
        const style = window.getComputedStyle(node);
        const rect = node.getBoundingClientRect();
        const hasCardBorder = style.borderTopStyle !== "none" && style.borderTopColor === "rgb(221, 217, 207)";
        if (rect.width >= 600 && hasCardBorder && style.backgroundColor === "rgb(255, 255, 255)") {
          return node;
        }
        node = node.parentElement;
      }
      return inner;
    }, id);

    const element = handle.asElement();
    if (!element) throw new Error(`Could not find ${id}`);
    await element.screenshot({ path: path.join(here, filename) });
    console.log(`wrote ${filename}`);
  }

  await browser.close();
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
