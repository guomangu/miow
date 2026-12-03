// Script BrowserOS neo (`browseros-neo:run`) pour tester un site sur localhost,
// verifier ses elements interactifs et detecter les defauts visuels manques en desktop et mobile.
// Note : `visual_qa_probe.py` genere aussi `logs/browseros_run_ready.js` avec les valeurs de `.env`.

const BASE_URL = "http://localhost:8081";
const ROUTES = ["/"];
const VIEWPORTS = [
  { label: "desktop", width: 1440, height: 900, mobile: false },
  { label: "mobile", width: 390, height: 844, mobile: true },
];

const results = [];

for (const route of ROUTES.slice(0, 5)) {
  const url = BASE_URL.replace(/\/+$/, "") + route;
  const page = await browser.open(url);
  const snap = await page.snapshot({ mode: "interactive", depth: 6 });
  const viewportChecks = [];

  for (const vp of VIEWPORTS) {
    let cdpResized = false;
    try {
      await page.cdp("Emulation.setDeviceMetricsOverride", {
        width: vp.width,
        height: vp.height,
        deviceScaleFactor: 1,
        mobile: Boolean(vp.mobile),
      });
      cdpResized = true;
    } catch (_) {
      cdpResized = false;
    }

    const rawDiag = await page.evaluateInPage(() => {
      const defects = [];
      const vw = window.innerWidth;
      const vh = window.innerHeight;
      const docEl = document.documentElement;

      if (!document.title || !document.title.trim()) {
        defects.push({ type: "meta", severity: "medium", detail: "Titre <title> manquant ou vide" });
      }
      if (!document.querySelector('meta[name="viewport"]')) {
        defects.push({ type: "responsive", severity: "high", detail: 'Balise <meta name="viewport"> absente' });
      }
      if (docEl.scrollWidth > vw + 1) {
        defects.push({
          type: "overflow",
          severity: "high",
          detail: `Debordement horizontal: scrollWidth=${docEl.scrollWidth}px > innerWidth=${vw}px`,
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
          detail: `Marqueurs non rendus: ${[...new Set(templateLeaks)].slice(0, 5).join(", ")}`,
        });
      }

      if (!window.__factoryAgentHooked) {
        window.__factoryAgentHooked = true;
        window.__factoryAgentEvents = [];
        window.addEventListener("factory:action-status", (ev) => {
          if (ev && ev.detail) window.__factoryAgentEvents.push(ev.detail);
        });
      }

      const agentControls = [...document.querySelectorAll("[data-agent-action]")].map((el) => ({
        action: el.getAttribute("data-agent-action"),
        context: el.getAttribute("data-agent-context") || "",
        busy: el.getAttribute("aria-busy") === "true",
      }));
      const stuckBusy = agentControls.filter((c) => c.busy);
      if (stuckBusy.length > 0) {
        defects.push({
          type: "aria-busy-stuck",
          severity: "medium",
          detail: `Composants bloques en aria-busy=true: ${stuckBusy.map((s) => s.action).join(", ")}`,
        });
      }

      return {
        title: document.title,
        viewport: { width: vw, height: vh },
        scrollHeight: docEl.scrollHeight,
        interactiveCount: document.querySelectorAll("a, button, input, select, textarea").length,
        agentControlsCount: agentControls.length,
        agentEvents: window.__factoryAgentEvents || [],
        defects,
      };
    });

    const diag = rawDiag && rawDiag.value !== undefined ? rawDiag.value : rawDiag;
    const shot = await page.screenshot({
      format: "jpeg",
      quality: 85,
      size: { width: vp.width, height: vp.height },
    });

    viewportChecks.push({
      label: vp.label,
      cdpResized,
      diagnostics: diag,
      screenshot: shot && shot.output ? shot.output.id : "inline",
    });
  }

  try {
    await page.cdp("Emulation.clearDeviceMetricsOverride", {});
  } catch (_) {}

  results.push({
    route,
    url,
    pageId: page.id,
    snapshotUrl: snap.url,
    snapshotPartial: Boolean(snap.partial),
    interactiveRefsPreview: (snap.text || "").split("\n").slice(0, 40).join("\n"),
    viewports: viewportChecks,
  });
}

return results;
