// Script BrowserOS neo (`browseros-neo:run`) pour tester un site sur localhost,
// verifier ses elements interactifs (`data-agent-*` + `factory:action-status`),
// capturer erreurs console/reseau et detecter les defauts visuels en desktop et mobile.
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

  // Hook runtime console, pageerror, fetch failures et CustomEvents avant interaction
  await page.evaluateInPage(() => {
    if (window.__factoryRuntimeHooked) return;
    window.__factoryRuntimeHooked = true;
    window.__factoryAgentEvents = [];
    window.__factoryConsoleErrors = [];
    window.__factoryNetworkErrors = [];

    window.addEventListener("factory:action-status", (ev) => {
      if (ev && ev.detail) window.__factoryAgentEvents.push(ev.detail);
    });
    window.addEventListener("error", (ev) => {
      window.__factoryConsoleErrors.push(ev.message || "Uncaught error");
    });
    window.addEventListener("unhandledrejection", (ev) => {
      window.__factoryConsoleErrors.push(String(ev.reason || "Unhandled rejection"));
    });
    const origConsoleError = console.error.bind(console);
    console.error = (...args) => {
      window.__factoryConsoleErrors.push(args.map((a) => String(a)).join(" ").slice(0, 200));
      origConsoleError(...args);
    };
    if (typeof window.fetch === "function") {
      const origFetch = window.fetch.bind(window);
      window.fetch = async (...args) => {
        try {
          const resp = await origFetch(...args);
          if (resp.status >= 500) {
            window.__factoryNetworkErrors.push(`HTTP ${resp.status} ${String(args[0])}`);
          }
          return resp;
        } catch (err) {
          window.__factoryNetworkErrors.push(`NET_ERR ${String(args[0])}: ${err && err.message ? err.message : err}`);
          throw err;
        }
      };
    }
  });

  // Exercer un controle interactif non destructif pour verifier l'emission CustomEvent
  await page.evaluateInPage(() => {
    const controls = [...document.querySelectorAll("[data-agent-action]")];
    const safeBtn = controls.find((el) => {
      const act = (el.getAttribute("data-agent-action") || "").toLowerCase();
      return act && !act.includes("delete") && !act.includes("destroy") && !el.disabled;
    });
    if (safeBtn && typeof safeBtn.click === "function") {
      safeBtn.click();
    }
  });
  await new Promise((r) => setTimeout(r, 350));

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
      const lowContrast = [];
      const smallTouchTargets = [];
      const vagueCtas = [];
      const vagueCtaSet = new Set(["ok", "valider", "soumettre", "submit", "continuer"]);
      const minTap = vw <= 600 ? 44 : 32;
      for (const el of document.querySelectorAll("a, button, input, select, textarea, [role='button']")) {
        const style = window.getComputedStyle(el);
        if (style.display === "none" || style.visibility === "hidden") continue;
        const rect = el.getBoundingClientRect();
        if (rect.width === 0 || rect.height === 0) {
          zeroBoxInteractives.push(el.tagName.toLowerCase());
          continue;
        }
        if ((el.tagName === "BUTTON" || el.getAttribute("role") === "button" || el.hasAttribute("data-agent-action")) && (rect.width < minTap || rect.height < minTap)) {
          smallTouchTargets.push(`${(el.innerText || el.getAttribute("data-agent-action") || el.tagName).trim().slice(0, 24)} (${Math.round(rect.width)}x${Math.round(rect.height)})`);
        }
        if (style.color && style.backgroundColor && style.color === style.backgroundColor && !style.backgroundColor.includes("0)")) {
          lowContrast.push((el.innerText || el.tagName).trim().slice(0, 30));
        }
        if (el.tagName === "A" || el.tagName === "BUTTON" || el.getAttribute("role") === "button") {
          const label = (el.innerText || el.getAttribute("aria-label") || el.getAttribute("title") || "").trim();
          if (!label && !el.querySelector("img[alt], svg")) {
            emptyInteractives.push(el.tagName.toLowerCase());
          }
          if (vagueCtaSet.has(label.toLowerCase())) {
            vagueCtas.push(label);
          }
        }
      }
      if (smallTouchTargets.length > 0) {
        defects.push({
          type: "ux-touch-target",
          severity: "medium",
          detail: `Cibles cliquables < ${minTap}px (Loi de Fitts): ${smallTouchTargets.slice(0, 3).join(", ")}`,
        });
      }
      if (vagueCtas.length > 0) {
        defects.push({
          type: "ux-cta-vague",
          severity: "medium",
          detail: `Libelles CTA generiques (utiliser Verbe + Objet): ${[...new Set(vagueCtas)].join(", ")}`,
        });
      }
      for (const nav of document.querySelectorAll("nav, [role='tablist']")) {
        const navItems = [...nav.querySelectorAll("a, button, [role='tab']")].filter((el) => {
          const st = window.getComputedStyle(el);
          return st.display !== "none" && st.visibility !== "hidden";
        });
        if (navItems.length > 5) {
          defects.push({
            type: "ux-nav-overload",
            severity: "medium",
            detail: `Navigation dense (${navItems.length} > 5 entrees principales, Loi de Hick)`,
          });
        }
        const iconOnly = navItems.filter((el) => !(el.innerText || el.getAttribute("aria-label") || "").trim());
        if (iconOnly.length > 0) {
          defects.push({
            type: "ux-nav-icon-only",
            severity: "medium",
            detail: `${iconOnly.length} entree(s) de navigation sans texte visible`,
          });
        }
      }
      const placeholderOnly = [];
      for (const inp of document.querySelectorAll("input:not([type='hidden']):not([type='submit']):not([type='button']), select, textarea")) {
        const st = window.getComputedStyle(inp);
        if (st.display === "none" || st.visibility === "hidden") continue;
        if (inp.getAttribute("placeholder")) {
          const id = inp.getAttribute("id");
          const hasFor = id ? Boolean(document.querySelector(`label[for="${CSS.escape(id)}"]`)) : false;
          const wrapped = Boolean(inp.closest("label"));
          const hasAria = Boolean((inp.getAttribute("aria-label") || inp.getAttribute("aria-labelledby") || "").trim());
          if (!hasFor && !wrapped && !hasAria) {
            placeholderOnly.push(inp.getAttribute("placeholder").slice(0, 24));
          }
        }
      }
      if (placeholderOnly.length > 0) {
        defects.push({
          type: "ux-memory-label",
          severity: "medium",
          detail: `Champs avec placeholder seul sans <label> permanent: ${placeholderOnly.slice(0, 3).join(", ")}`,
        });
      }
      for (const form of document.querySelectorAll("form")) {
        const controls = form.querySelectorAll("input:not([type='hidden']), select, textarea").length;
        const groups = form.querySelectorAll("fieldset, section, [role='group'], [data-group]").length;
        if (controls > 8 && groups === 0) {
          defects.push({
            type: "ux-form-wall",
            severity: "medium",
            detail: `Mur de ${controls} champs dans un formulaire sans groupement fractal en cartes/sections`,
          });
        }
      }
      if (document.body) {
        const bodyStyle = window.getComputedStyle(document.body);
        if (bodyStyle.color === "rgb(0, 0, 0)" && bodyStyle.backgroundColor === "rgb(255, 255, 255)") {
          defects.push({
            type: "ux-sensory-glare",
            severity: "low",
            detail: "Contraste dur noir pur #000 sur blanc pur #FFF : preferer gris anthracite sur fond casse",
          });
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
      if (lowContrast.length > 0) {
        defects.push({
          type: "low-contrast",
          severity: "high",
          detail: `Contraste nul (couleur=fond) sur ${lowContrast.length} element(s): ${lowContrast.slice(0, 3).join(", ")}`,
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
      const templateLeaks = bodyText.match(/\{\{[^}]+\}\}|\b(?:undefined|NaN)\b/g) || [];
      if (templateLeaks.length > 0) {
        defects.push({
          type: "template-leak",
          severity: "high",
          detail: `Marqueurs non rendus: ${[...new Set(templateLeaks)].slice(0, 5).join(", ")}`,
        });
      }

      const consoleErrs = window.__factoryConsoleErrors || [];
      if (consoleErrs.length > 0) {
        defects.push({
          type: "console-error",
          severity: "high",
          detail: `Erreurs console/JS (${consoleErrs.length}): ${consoleErrs.slice(0, 3).join(" | ")}`,
        });
      }
      const netErrs = window.__factoryNetworkErrors || [];
      if (netErrs.length > 0) {
        defects.push({
          type: "network-error",
          severity: "medium",
          detail: `Requetes en echec (${netErrs.length}): ${netErrs.slice(0, 3).join(" | ")}`,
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
      const agentEvents = window.__factoryAgentEvents || [];
      if (agentControls.length > 0 && agentEvents.length === 0) {
        defects.push({
          type: "missing-agent-event",
          severity: "medium",
          detail: "Aucun CustomEvent factory:action-status emis apres interaction sur data-agent-action",
        });
      }

      return {
        title: document.title,
        viewport: { width: vw, height: vh },
        scrollHeight: docEl.scrollHeight,
        interactiveCount: document.querySelectorAll("a, button, input, select, textarea").length,
        agentControlsCount: agentControls.length,
        agentEvents,
        consoleErrorsCount: consoleErrs.length,
        networkErrorsCount: netErrs.length,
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
