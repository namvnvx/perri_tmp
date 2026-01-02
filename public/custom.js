(async () => {
  console.log("[custom.js] Loaded");

  // ===== Dynamic imports =====
  const { initCustomButton } = await import("./custom_button.js");
  const { initTTS } = await import("./tts.js");
  const { initToast } = await import("./toast.js");
  const { initVoiceMode } = await import("./voice_mode.js");
  const { initDictate } = await import("./custom_dictate.js");
  // const { initWelcome } = await import("./welcome_custom.js");

  // ===== Init modules =====
  try {
    initCustomButton();
  } catch (e) {
    console.warn("[custom.js] initCustomButton error", e);
  }
  try {
    initTTS();
  } catch (e) {
    console.warn("[custom.js] initTTS error", e);
  }
  try {
    initToast();
  } catch (e) {
    console.warn("[custom.js] initToast error", e);
  }
  try {
    initDictate();
  } catch (e) {
    console.warn("[custom.js] initDictate error", e);
  }
  try {
    initVoiceMode();
  } catch (e) {
    console.warn("[custom.js] initVoiceMode error", e);
  }
  // try { initWelcome(); } catch (e) { console.warn("[custom.js] initWelcome error", e); }

  console.log("[custom.js] All initialized via dynamic import");

  const onReady = (fn) => {
    if (document.readyState === "loading") {
      document.addEventListener("DOMContentLoaded", fn, { once: true });
    } else {
      fn();
    }
  };

  onReady(() => {
    // ========================= THEME =========================
    function applyTheme(isDark) {
      const root = document.documentElement;
      root.style.setProperty("--cl-bg", isDark ? "#111827" : "#FFFFFF");
      root.style.setProperty("--cl-fg", isDark ? "#F9FAFB" : "#1F2937");

      const hero = document.querySelector(".compact-hero");
      if (hero) {
        hero.style.background = isDark
          ? "linear-gradient(135deg, #1e3a8a 0%, #312e81 100%)"
          : "linear-gradient(135deg, #667eea 0%, #764ba2 100%)";
      }
    }

    const htmlEl = document.documentElement;
    const isDark = () =>
      htmlEl.getAttribute("data-theme") === "dark" ||
      htmlEl.classList.contains("dark");

    applyTheme(isDark());

    const themeObs = new MutationObserver((muts) => {
      for (const m of muts) {
        if (m.attributeName === "class" || m.attributeName === "data-theme") {
          applyTheme(isDark());
        }
      }
    });

    themeObs.observe(htmlEl, {
      attributes: true,
      attributeFilter: ["class", "data-theme"],
    });

    // ================= HEADER LOGO (LEFT SLOT) =================
    const LOGO_WRAP_ID = "ppj-header-left-wrap";
    const LOGO_IMG_ID = "ppj-header-logo";
    const LOGO_PRIMARY_SRC = "/public/logo.png"; // ✅ đúng với đa số setup (public/logo.png -> /logo.png)
    const LOGO_FALLBACK_SRC = "/public/logo_light.svg"; // đổi nếu bạn dùng file khác

    let resizeBound = false;
    let moBound = false;

    function findHeader() {
      return document.querySelector("#header");
    }

    // Slot trái: <div class="flex items-center"></div> (div đầu tiên trong header)
    function findLeftSlot(header) {
      // :scope để chỉ lấy con trực tiếp của #header
      return header.querySelector(":scope > div.flex.items-center");
    }

    function ensureHeaderLogo() {
      const header = findHeader();
      if (!header) return false;

      const leftSlot = findLeftSlot(header);
      if (!leftSlot) return false;

      // wrapper giữ spacing ổn định
      let wrap = leftSlot.querySelector(`#${LOGO_WRAP_ID}`);
      if (!wrap) {
        wrap = document.createElement("div");
        wrap.id = LOGO_WRAP_ID;
        wrap.style.cssText = `
          display: inline-flex;
          align-items: center;
          gap: 8px;
          margin-right: 8px;
          pointer-events: auto;
          user-select: none;
        `;

        // nằm sát mép trái của slot (cạnh sidebar)
        // leftSlot.prepend(wrap);
        const buttons = leftSlot.querySelectorAll(":scope > button");
        const lastBtn = buttons[buttons.length - 1] || null;

        if (lastBtn) {
          lastBtn.insertAdjacentElement("afterend", wrap);
        } else {
          leftSlot.appendChild(wrap);
        }
      } else {
        // nếu bị move/rerender, đảm bảo wrap vẫn nằm trong slot
        if (wrap.parentElement !== leftSlot) {
          // leftSlot.prepend(wrap);
          const buttons = leftSlot.querySelectorAll(":scope > button");
          const lastBtn = buttons[buttons.length - 1] || null;

          if (lastBtn) {
            lastBtn.insertAdjacentElement("afterend", wrap);
          } else {
            leftSlot.appendChild(wrap);
          }
        }
      }

      let img = wrap.querySelector(`#${LOGO_IMG_ID}`);
      if (!img) {
        img = document.createElement("img");
        img.id = LOGO_IMG_ID;
        img.alt = "PPJ";
        img.decoding = "async";
        img.loading = "eager";
        img.src = LOGO_PRIMARY_SRC;

        img.style.cssText = `
          height: 28px;
          width: auto;
          object-fit: contain;
          display: block;
          max-width: 160px;
        `;

        img.onerror = () => {
          console.log("[Logo] Failed to load:", img.src);
          if (img.src.endsWith(LOGO_FALLBACK_SRC)) return;
          img.src = LOGO_FALLBACK_SRC;
        };

        img.onload = () => {
          // console.log("[Logo] Loaded:", img.src);
        };

        wrap.appendChild(img);
      }

      // responsive height
      img.style.height = window.innerWidth < 768 ? "22px" : "28px";

      // bind resize once
      if (!resizeBound) {
        resizeBound = true;
        window.addEventListener(
          "resize",
          () => {
            const i = document.querySelector(`#${LOGO_IMG_ID}`);
            if (i) i.style.height = window.innerWidth < 768 ? "22px" : "28px";
          },
          { passive: true }
        );
      }

      return true;
    }

    // throttle helper
    function throttle(fn, wait = 60) {
      let t = null;
      return () => {
        if (t) return;
        t = setTimeout(() => {
          t = null;
          fn();
        }, wait);
      };
    }

    const heal = throttle(() => ensureHeaderLogo(), 60);

    // Observe DOM changes (Chainlit rerenders header on sidebar toggle)
    if (!moBound) {
      moBound = true;
      const mo = new MutationObserver(() => heal());
      mo.observe(document.documentElement, { childList: true, subtree: true });
    }

    // First attempts
    ensureHeaderLogo();
    setTimeout(ensureHeaderLogo, 150);
    setTimeout(ensureHeaderLogo, 600);

    // OPTIONAL: nếu bạn muốn logo đứng SAU nút sidebar/hamburger thay vì trước,
    // đổi `leftSlot.prepend(wrap)` thành `leftSlot.appendChild(wrap)` ở trên.
  });
})();

// (async () => {
//   console.log("[custom.js] Loaded");

//   // ===== Dynamic imports =====
//   const { initCustomButton } = await import("./custom_button.js");
//   const { initTTS } = await import("./tts.js");
//   const { initToast } = await import("./toast.js");
//   const { initVoiceMode } = await import("./voice_mode.js");
//   const { initDictate } = await import("./custom_dictate.js");
//   // const { initWelcome } = await import("./welcome_custom.js");

//   // ===== Init modules =====
//   try { initCustomButton(); } catch (e) { console.warn("[custom.js] initCustomButton error", e); }
//   try { initTTS(); } catch (e) { console.warn("[custom.js] initTTS error", e); }
//   try { initToast(); } catch (e) { console.warn("[custom.js] initToast error", e); }
//   try { initDictate(); } catch (e) { console.warn("[custom.js] initDictate error", e); }
//   try { initVoiceMode(); } catch (e) { console.warn("[custom.js] initVoiceMode error", e); }
//   // try { initWelcome(); } catch (e) { console.warn("[custom.js] initWelcome error", e); }

//   console.log("[custom.js] All initialized via dynamic import");

//   const onReady = (fn) => {
//     if (document.readyState === "loading") {
//       document.addEventListener("DOMContentLoaded", fn, { once: true });
//     } else {
//       fn();
//     }
//   };

//   onReady(() => {
//     // ========================= THEME =========================
//     function applyTheme(isDark) {
//       const root = document.documentElement;
//       root.style.setProperty("--cl-bg", isDark ? "#111827" : "#FFFFFF");
//       root.style.setProperty("--cl-fg", isDark ? "#F9FAFB" : "#1F2937");

//       const hero = document.querySelector(".compact-hero");
//       if (hero) {
//         hero.style.background = isDark
//           ? "linear-gradient(135deg, #1e3a8a 0%, #312e81 100%)"
//           : "linear-gradient(135deg, #667eea 0%, #764ba2 100%)";
//       }
//     }

//     const htmlEl = document.documentElement;
//     const isDark = () =>
//       htmlEl.getAttribute("data-theme") === "dark" ||
//       htmlEl.classList.contains("dark");

//     applyTheme(isDark());

//     const themeObs = new MutationObserver((muts) => {
//       for (const m of muts) {
//         if (m.attributeName === "class" || m.attributeName === "data-theme") {
//           applyTheme(isDark());
//         }
//       }
//     });

//     themeObs.observe(htmlEl, {
//       attributes: true,
//       attributeFilter: ["class", "data-theme"],
//     });

//     // ================= HEADER LOGO (ALWAYS AFTER 2 LEFT BUTTONS) =================
//     const LOGO_WRAP_ID = "ppj-header-left-wrap";
//     const LOGO_IMG_ID = "ppj-header-logo";

//     // ✅ Correct paths for assets in /public
//     const LOGO_PRIMARY_SRC = "public/logo.png";
//     const LOGO_FALLBACK_SRC = "/logo_light.svg";

//     let resizeBound = false;

//     const findHeader = () => document.querySelector("#header");
//     const findLeftSlot = (header) => header.querySelector(":scope > div.flex.items-center");

//     function placeWrapAfterLeftButtons(leftSlot, wrap) {
//       // Chainlit structure (from your DOM):
//       // <div class="flex items-center">
//       //   <button id="sidebar-trigger-button">
//       //   <div><button id="new-chat-button"></button></div>
//       //   ... we want wrap AFTER these 2 controls
//       const sidebarBtn = leftSlot.querySelector("#sidebar-trigger-button");
//       const newChatBtn = leftSlot.querySelector("#new-chat-button");

//       // anchor = node we insert AFTER (prefer new-chat container, else sidebar button, else last child)
//       let anchorNode = null;

//       if (newChatBtn && newChatBtn.parentElement) {
//         // new-chat is inside a wrapping <div>
//         anchorNode = newChatBtn.parentElement;
//       } else if (sidebarBtn) {
//         anchorNode = sidebarBtn;
//       } else {
//         // fallback: last non-wrap element
//         const kids = Array.from(leftSlot.children).filter((el) => el.id !== LOGO_WRAP_ID);
//         anchorNode = kids[kids.length - 1] || null;
//       }

//       if (anchorNode) {
//         anchorNode.insertAdjacentElement("afterend", wrap);
//       } else {
//         leftSlot.appendChild(wrap);
//       }
//     }

//     function ensureHeaderLogo() {
//       const header = findHeader();
//       if (!header) return false;

//       const leftSlot = findLeftSlot(header);
//       if (!leftSlot) return false;

//       // ensure wrap exists (append tạm, rồi reposition)
//       let wrap = leftSlot.querySelector(`#${LOGO_WRAP_ID}`);
//       if (!wrap) {
//         wrap = document.createElement("div");
//         wrap.id = LOGO_WRAP_ID;
//         wrap.style.cssText = `
//           display: inline-flex;
//           align-items: center;
//           gap: 8px;
//           margin-left: 8px;   /* khoảng cách với cụm nút bên trái */
//           pointer-events: auto;
//           user-select: none;
//         `;
//         leftSlot.appendChild(wrap);
//       }

//       // ✅ IMPORTANT: always reposition, even if parent is correct
//       placeWrapAfterLeftButtons(leftSlot, wrap);

//       // img
//       let img = wrap.querySelector(`#${LOGO_IMG_ID}`);
//       if (!img) {
//         img = document.createElement("img");
//         img.id = LOGO_IMG_ID;
//         img.alt = "PPJ";
//         img.decoding = "async";
//         img.loading = "eager";
//         img.src = LOGO_PRIMARY_SRC;

//         img.style.cssText = `
//           height: 28px;
//           width: auto;
//           object-fit: contain;
//           display: block;
//           max-width: 160px;
//         `;

//         img.onerror = () => {
//           // avoid infinite loop
//           if (img.src.endsWith(LOGO_FALLBACK_SRC)) return;
//           console.log("[Logo] Failed to load:", img.src);
//           img.src = LOGO_FALLBACK_SRC;
//         };

//         wrap.appendChild(img);
//       }

//       // responsive height
//       img.style.height = window.innerWidth < 768 ? "22px" : "28px";

//       // bind resize once
//       if (!resizeBound) {
//         resizeBound = true;
//         window.addEventListener(
//           "resize",
//           () => ensureHeaderLogo(),
//           { passive: true }
//         );
//       }

//       return true;
//     }

//     // throttle helper
//     function throttle(fn, wait = 80) {
//       let t = null;
//       return () => {
//         if (t) return;
//         t = setTimeout(() => {
//           t = null;
//           fn();
//         }, wait);
//       };
//     }

//     const heal = throttle(() => ensureHeaderLogo(), 80);

//     // Observe DOM changes (Chainlit rerenders header on sidebar toggle)
//     const mo = new MutationObserver(() => heal());
//     mo.observe(document.documentElement, { childList: true, subtree: true });

//     // First attempts
//     ensureHeaderLogo();
//     setTimeout(ensureHeaderLogo, 120);
//     setTimeout(ensureHeaderLogo, 500);
//     setTimeout(ensureHeaderLogo, 1200);
//   });
// })();
