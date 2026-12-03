// Script BrowserOS neo (`browseros-neo:run`) pour tester un site sur localhost,
// verifier ses elements interactifs et detecter les defauts visuels manques.
//
// Usage : executer le contenu via l'outil MCP `browseros-neo` -> `run`
// Apres avoir appele `name_session({ name: "localhost visual qa", category: "testing-and-qa", summary: "Visual and interactive QA on localhost" })`.

const BASE_URL = "http://localhost:8080";
const ROUTES = ["/"];

const results = [];

for (const route of ROUTES.slice(0, 5)) {
  const url = BASE_URL.replace(/\/+$/, "") + route;
  const page = await browser.open(url);

  const snap = await page.snapshot({ mode: "interactive", depth: 6 });

  const rawDiag = await page.evaluateInPage(() => {
    const defects = [];
    const vw = window.innerWidth;
    const vh = window.innerHeight;
    const docEl = document.documentElement;

    if (!document.title || !document.title.trim()) {
      defects.push({ type: "meta", severity: "medium", detail: "Titre <title> manquant ou vide" });
    }
    if (!document.querySelector('meta[name="viewport"]')) {
      defects.push({ type: "responsive", severity: "high", detail: "Balise <meta name=\"viewport\"> absente" });
    }
    if (docEl.scrollWidth > vw + 1) {
      defects.push({
        type: "overflow",
        severity: "high",
        detail: `Debordement horizontal detecte: scrollWidth=${docEl.scrollWidth}px > innerWidth=${vw}px`,
      });
    }

    const brokenImgs = [];
    const missingAlt = [];
    for (const img of document.querySelectorAll("img")) {
      const style = window.getComputedStyle(img);
      if (style.display === "none" || style.visibility === "hidden") continue;
      if (!img.complete || img.naturalWidth === 0) {
        brokenImgs.push(img.getAttribute("src") || "(sans src)");
      }
      if (!img.hasAttribute("alt") || img.getAttribute("alt").trim() === "") {
        missingAlt.push(img.getAttribute("src") || "(sans src)");
      }
    }
    if (brokenImgs.length > 0) {
      defects.push({
        type: "broken-image",
        severity: "high",
        detail: `Images cassees (${brokenImgs.length}): ${brokenImgs.slice(0, 5).join(", ")}`,
      });
    }
    if (missingAlt.length > 0) {
      defects.push({
        type: "a11y-image",
        severity: "low",
        detail: `Images sans attribut alt (${missingAlt.length})`,
      });
    }

    const emptyInteractives = [];
    const zeroBoxInteractives = [];
    for (const el of document.querySelectorAll("a, button, input, select, textarea")) {
      const style = window.getComputedStyle(el);
      if (style.display === "none" || style.visibility === "hidden") continue;
      const rect = el.getBoundingClientRect();
      if (rect.width === 0 || rect.height === 0) {
        zeroBoxInteractives.push(el.tagName.toLowerCase());
        continue;
      }
      if (el.tagName === "A" || el.tagName === "BUTTON") {
        const label = (el.innerText || el.getAttribute("aria-label") || el.getAttribute("title") || "").trim();
        if (!label && !el.querySelector("img[alt], svg")) {
          emptyInteractives.push(el.tagName.toLowerCase());
        }
      }
    }
    if (zeroBoxInteractives.length > 0) {
      defects.push({
        type: "layout-zero-box",
        severity: "medium",
        detail: `Elements interactifs de taille nulle (${zeroBoxInteractives.length})`,
      });
    }
    if (emptyInteractives.length > 0) {
      defects.push({
        type: "a11y-label",
        severity: "medium",
        detail: `Boutons/liens sans texte ni aria-label (${emptyInteractives.length})`,
      });
    }

    const clippedText = [];
    for (const el of document.querySelectorAll("h1, h2, h3, p, button, a, nav")) {
      const style = window.getComputedStyle(el);
      if (style.display === "none") continue;
      if ((style.overflowX === "hidden" || style.overflow === "hidden") && el.scrollWidth > el.clientWidth + 2) {
        clippedText.push((el.innerText || el.tagName).trim().slice(0, 40));
      }
    }
    if (clippedText.length > 0) {
      defects.push({
        type: "clipped-text",
        severity: "medium",
        detail: `Texte potentiellement tronque (${clippedText.length}): ${clippedText.slice(0, 3).join(" | ")}`,
      });
    }

    const bodyText = (document.body && document.body.innerText) || "";
    const templateLeaks = bodyText.match(/\{\{[^}]+\}\}|undefined|NaN/g) || [];
    if (templateLeaks.length > 0) {
      defects.push({
        type: "template-leak",
        severity: "high",
        detail: `Marqueurs non rendus dans le texte: ${[...new Set(templateLeaks)].slice(0, 5).join(", ")}`,
      });
    }

    return {
      title: document.title,
      viewport: { width: vw, height: vh },
      scrollHeight: docEl.scrollHeight,
      interactiveCount: document.querySelectorAll("a, button, input, select, textarea").length,
      defects,
    };
  });

  const diag = rawDiag && rawDiag.value !== undefined ? rawDiag.value : rawDiag;

  const fullShot = await page.screenshot({ format: "png", fullPage: true });
  const desktopShot = await page.screenshot({
    format: "jpeg",
    quality: 85,
    size: { width: 1440, height: 900 },
  });

  results.push({
    route,
    url,
    pageId: page.id,
    snapshotUrl: snap.url,
    snapshotPartial: Boolean(snap.partial),
    interactiveRefsPreview: (snap.text || "").split("\n").slice(0, 40).join("\n"),
    diagnostics: diag,
    screenshots: {
      fullPage: fullShot && fullShot.output ? fullShot.output.id : "inline",
      desktop: desktopShot && desktopShot.output ? desktopShot.output.id : "inline",
    },
  });
}

return results;
