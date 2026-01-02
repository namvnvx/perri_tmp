// public/welcome.js
export function initWelcome() {
  console.log("[welcome.js] loaded");

  const WELCOME_ID = "ppj-welcome";
  const FLOATING_ID = "ppj-logo-floating";

  // ===================== WELCOME UI =====================
  function buildWelcome() {
    const prose = document.createElement("div");
    prose.className = "prose lg:prose-xl";
    prose.id = WELCOME_ID;

    prose.innerHTML = `
      <div class="wrapper">
        <div class="compact-hero" style="background: linear-gradient(135deg, rgb(102, 126, 234) 0%, rgb(118, 75, 162) 100%);">
          <div style="padding: 18px 18px 14px 18px; color: white;">
            <div style="font-size: 22px; font-weight: 700; margin-bottom: 6px;">Welcome to PPJ Assistant</div>
            <div style="opacity: .9; font-size: 14px; line-height: 1.4;">Single project • Custom welcome layout (không cần chat profile).</div>
          </div>
        </div>

        <div style="margin-top: 14px; text-align: center;">
          <div style="display:flex; gap:10px; justify-content:center; flex-wrap:wrap;">
            <button class="ppj-wbtn" data-prompt="Tóm tắt KPI hôm nay">KPI hôm nay</button>
            <button class="ppj-wbtn" data-prompt="Tạo báo cáo tuần">Báo cáo tuần</button>
            <button class="ppj-wbtn" data-prompt="Hướng dẫn quy trình CTC">Quy trình CTC</button>
          </div>
          <div style="margin-top: 10px; font-size: 12px; opacity: .75;">Chọn 1 gợi ý để điền vào ô chat.</div>
        </div>

        <style>
          #${WELCOME_ID} .wrapper { max-width: 820px; margin: 0 auto; }
          #${WELCOME_ID} .compact-hero {
            border-radius: 14px;
            box-shadow: 0 10px 30px rgba(0,0,0,.25);
            background: linear-gradient(135deg, #1e3a8a 0%, #312e81 100%);
          }
          #${WELCOME_ID} .ppj-wbtn{
            padding: 10px 14px;
            border-radius: 12px;
            border: 1px solid rgba(255,255,255,.18);
            background: rgba(255,255,255,.08);
            color: white;
            cursor: pointer;
            font-weight: 600;
          }
          #${WELCOME_ID} .ppj-wbtn:hover{ background: rgba(255,255,255,.14); }

          /* ===== Floating logo: bám theo sidebar nhưng KHÔNG nằm trong sidebar ===== */
          #${FLOATING_ID}{
            position: fixed;
            top: 10px;
            left: 10px; /* JS sẽ cập nhật theo sidebar */
            z-index: 9999;
            display: flex;
            align-items: center;
            pointer-events: auto;
            transition: left .15s ease;
          }
          #${FLOATING_ID} img.logo{
            width: 140px !important;
            height: auto !important;
            margin: 0 !important;
            display:block !important;
            object-fit: contain;
          }
        </style>
      </div>
    `;

    // click gợi ý -> điền vào textarea
    prose.querySelectorAll(".ppj-wbtn").forEach((btn) => {
      btn.addEventListener("click", () => {
        const prompt = btn.getAttribute("data-prompt") || "";
        const ta = document.querySelector("#message-composer textarea, textarea");
        if (ta) {
          ta.value = prompt;
          ta.dispatchEvent(new Event("input", { bubbles: true }));
          ta.focus();
        }
      });
    });

    return prose;
  }

  function injectWelcome() {
    const ws = document.querySelector("#welcome-screen");
    if (!ws) return false;

    if (!ws.querySelector(`#${WELCOME_ID}`)) {
      ws.insertAdjacentElement("afterbegin", buildWelcome());
      console.log("[welcome.js] welcome injected");
    }
    return true;
  }

  // ===================== SIDEBAR DETECT + POSITIONING =====================
  function isProbablySidebar(el) {
    if (!el) return false;
    const r = el.getBoundingClientRect();
    if (r.width < 40) return false;
    if (r.height < window.innerHeight * 0.35) return false;
    // sidebar thường nằm sát trái
    if (r.left > window.innerWidth * 0.25) return false;
    return true;
  }

  function findSidebar() {
    // ưu tiên aside, rồi các element có hint sidebar
    const candidates = [
      ...Array.from(document.querySelectorAll("aside")),
      ...Array.from(document.querySelectorAll('[data-sidebar], [aria-label*="sidebar" i], [class*="sidebar" i], [class*="SideBar" i]')),
    ].filter(isProbablySidebar);

    if (!candidates.length) return null;

    // chọn cái "đúng nhất": nằm trái nhất + cao nhất
    candidates.sort((a, b) => {
      const ra = a.getBoundingClientRect();
      const rb = b.getBoundingClientRect();
      return (ra.left - rb.left) || (rb.height - ra.height);
    });

    return candidates[0];
  }

  function ensureFloatingSlot() {
    let slot = document.getElementById(FLOATING_ID);
    if (!slot) {
      slot = document.createElement("div");
      slot.id = FLOATING_ID;
      document.body.appendChild(slot);
    }
    return slot;
  }

function positionFloatingLogo() {
  const ws = document.querySelector("#welcome-screen");
  if (!ws) return false;

  const original = ws.querySelector("img.logo");
  if (!original) return false;

  const sidebar = findSidebar();
  if (!sidebar) return false;

  const slot = ensureFloatingSlot();

  // 1) Đảm bảo slot có 1 img riêng (KHÔNG dùng original)
  let img = slot.querySelector("img.logo");
  if (!img) {
    img = document.createElement("img");
    img.className = "logo";
    img.alt = original.getAttribute("alt") || "logo";
    slot.appendChild(img);
  }

  // 2) Đồng bộ src (kể cả theme param)
  const src = original.getAttribute("src") || "";
  if (src && img.getAttribute("src") !== src) img.setAttribute("src", src);

  // 3) Nếu muốn ẩn logo gốc trong welcome (tránh bị hiện 2 cái)
  original.style.visibility = "hidden";
  original.style.height = "0px";
  original.style.margin = "0px";
  original.style.pointerEvents = "none";

  // 4) Canh theo mép phải sidebar
  const r = sidebar.getBoundingClientRect();
  const gap = 10;
  const left = Math.max(10, Math.round(r.right + gap));
  slot.style.left = `${left}px`;
  slot.style.top = `10px`;

  return true;
}


  // ===================== RUNNER (anti re-render) =====================
  function runAll() {
    injectWelcome();
    positionFloatingLogo();
  }

  runAll();

  // DOM changes
  const obs = new MutationObserver(() => runAll());
  obs.observe(document.documentElement, { childList: true, subtree: true });

  // vài frame đầu để bắt kịp animation collapse/expand
  let frames = 0;
  const tick = () => {
    runAll();
    if (++frames < 90) requestAnimationFrame(tick);
  };
  tick();

  // resize (khi thay đổi width/zoom)
  window.addEventListener("resize", runAll);

  // route change (SPA)
  const _push = history.pushState;
  const _replace = history.replaceState;

  history.pushState = function () {
    const r = _push.apply(this, arguments);
    setTimeout(runAll, 0);
    return r;
  };

  history.replaceState = function () {
    const r = _replace.apply(this, arguments);
    setTimeout(runAll, 0);
    return r;
  };

  window.addEventListener("popstate", () => setTimeout(runAll, 0));

  // cleanup (nếu framework gọi)
  return () => {
    obs.disconnect();
    window.removeEventListener("resize", runAll);
    history.pushState = _push;
    history.replaceState = _replace;
  };
}
