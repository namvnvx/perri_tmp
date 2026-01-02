export function initTTS() {
  (function () {
    const TTS_API_POST = "/api/tts";
    const TTS_API_GET = "/api/tts/stream"; // New endpoint

    // ... [getMessageTextFromStep function stays exactly the same] ...
    function getMessageTextFromStep(stepEl) {
      if (!stepEl) return "";
      const contentContainer = stepEl.querySelector(".message-content");
      if (!contentContainer) return "";
      const clone = contentContainer.cloneNode(true);
      const selectorsToRemove = [
        "button", "svg", "audio", "video", "img", "input", "script", "style",
        ".element-container", ".dataframe", ".cl-code-block", ".step-header"
      ];
      clone.querySelectorAll(selectorsToRemove.join(",")).forEach(n => n.remove());
      const blockElements = clone.querySelectorAll("p, li, h1, h2, h3, h4, h5, h6, tr");
      blockElements.forEach(el => {
        if (!el.innerText.trim().endsWith(".")) {
            el.innerText = el.innerText + ". ";
        } else {
            el.innerText = el.innerText + " ";
        }
      });
      return clone.innerText
        .replace(/\.\s*\./g, ".")
        .replace(/\n+/g, " ")
        .replace(/\s+/g, " ")
        .trim();
    }

    // =========================================================
    // 2. AUDIO PLAYER LOGIC (OPTIMIZED)
    // =========================================================
    async function speakText(text, btn) {
      if (!text) return;

      if (btn.dataset.speaking === "true") {
        stopAudio(btn);
        return;
      }

      btn.dataset.speaking = "true";
      btn.classList.add("speaking");

      // Loading Spinner
      btn.innerHTML = `<svg class="animate-spin" xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M21 12a9 9 0 1 1-6.219-8.56"></path></svg>`;

      try {
        const audio = new Audio();
        btn._audio = audio;

        const cleanup = () => stopAudio(btn);
        audio.onended = cleanup;
        audio.onerror = (e) => { console.error("Audio Error", e); cleanup(); };

        // === KEY SPEED IMPROVEMENT ===
        // If text is short enough for a URL, use GET.
        // This allows the browser to optimize buffering automatically.
        if (text.length < 2000) {
            const params = new URLSearchParams({ text: text });
            audio.src = `${TTS_API_GET}?${params.toString()}`;
            await audio.play();
        } else {
            // Fallback to POST for huge paragraphs (original method)
            await playViaPost(text, btn, audio);
        }

        // Show Stop Icon once playing starts
        btn.innerHTML = `<svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="6" y="4" width="4" height="16"></rect><rect x="14" y="4" width="4" height="16"></rect></svg>`;

      } catch (err) {
        console.error(err);
        stopAudio(btn);
      }
    }

    // Legacy POST method for massive texts (>1500 chars)
    async function playViaPost(text, btn, audio) {
        const controller = new AbortController();
        btn._controller = controller;

        const resp = await fetch(TTS_API_POST, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ text }),
            signal: controller.signal,
        });

        if (!resp.ok) throw new Error("TTS request failed");

        const mediaSource = new MediaSource();
        audio.src = URL.createObjectURL(mediaSource);

        await new Promise((resolve) => {
            mediaSource.addEventListener("sourceopen", async () => {
                const sourceBuffer = mediaSource.addSourceBuffer("audio/mpeg");
                const reader = resp.body.getReader();

                // Try to play immediately
                audio.play().catch(e => console.log("Autoplay waiting for buffer", e));
                resolve();

                while (true) {
                    const { value, done } = await reader.read();
                    if (done) break;
                    sourceBuffer.appendBuffer(value);
                    await new Promise(r => sourceBuffer.addEventListener("updateend", r, { once: true }));
                }
                mediaSource.endOfStream();
            }, { once: true });
        });
    }

    function stopAudio(btn) {
      btn.dataset.speaking = "false";
      btn.classList.remove("speaking");
      btn.style.color = "";
      btn.innerHTML = `<svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polygon points="11 5 6 9 2 9 2 15 6 15 11 19 11 5"></polygon><path d="M15.54 8.46a5 5 0 0 1 0 7.07"></path><path d="M19.07 4.93a10 10 0 0 1 0 14.14"></path></svg>`;

      if (btn._audio) {
          btn._audio.pause();
          btn._audio.src = "";
          btn._audio = null;
      }
      if (btn._controller) { btn._controller.abort(); btn._controller = null; }
    }

    // ... [makePlayButton, attachButtons, observer stay the same] ...
    // (Include the rest of the file here if you need the full copy-paste)
    function makePlayButton() {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "cl-tts-btn text-muted-foreground hover:text-primary transition-colors";
      btn.style.cssText = "margin-left: 8px; background: transparent; border: none; cursor: pointer; display: flex; align-items: center;";
      btn.title = "Read Aloud";
      btn.innerHTML = `<svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polygon points="11 5 6 9 2 9 2 15 6 15 11 19 11 5"></polygon><path d="M15.54 8.46a5 5 0 0 1 0 7.07"></path><path d="M19.07 4.93a10 10 0 0 1 0 14.14"></path></svg>`;
      return btn;
    }

    function attachButtons() {
      const steps = Array.from(document.querySelectorAll('.step[data-step-type="assistant_message"]'));
      steps.forEach((step) => {
        if (step.dataset.clTtsAttached) return;
        const allButtons = Array.from(step.querySelectorAll('button'));
        const anchorButton = allButtons.find(b => {
            if (b.classList.contains('positive-feedback-off') || b.classList.contains('positive-feedback-on')) return true;
            if (b.getAttribute('aria-label')?.toLowerCase().includes('copy')) return true;
            if (b.parentElement.classList.contains('flex') && b.parentElement.classList.contains('gap-1')) return true;
            return false;
        });
        if (!anchorButton) return;

        const actionsContainer = anchorButton.parentElement;
        if (!actionsContainer.querySelector(".cl-tts-btn")) {
            const btn = makePlayButton();
            btn.addEventListener("click", (e) => {
                e.stopPropagation();
                e.preventDefault();
                const text = getMessageTextFromStep(step);
                speakText(text, btn);
            });
            actionsContainer.appendChild(btn);
            step.dataset.clTtsAttached = "1";
        }
      });
    }

    let debounceTimeout;
    const observer = new MutationObserver((mutations) => {
      if (mutations.some(m => m.addedNodes.length > 0)) {
        clearTimeout(debounceTimeout);
        debounceTimeout = setTimeout(attachButtons, 200);
      }
    });
    observer.observe(document.body, { childList: true, subtree: true });
    setTimeout(attachButtons, 500);
  })();
}