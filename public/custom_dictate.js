export function initDictate() {
  window.addEventListener("message", (event) => {
    // Optional security check in production:
    // if (event.origin !== expectedOrigin) return;

    const data = event.data;

    if (data && data.type === "transcription_result") {
      const text = data.text || "";

      const inputDiv = document.getElementById("chat-input");

      // 1. Set the text
      inputDiv.textContent = text;   // this clears and sets plain text

      // 2. If you want HTML to be preserved in the future, use innerHTML instead:
      // inputDiv.innerHTML = text.replace(/\n/g, '<br>');

      // 3. Trigger input events so frameworks (React, Alpine, etc.) notice the change
      inputDiv.dispatchEvent(new Event('input', { bubbles: true }));
      inputDiv.dispatchEvent(new Event('change', { bubbles: true }));

      // 4. Put the cursor at the end
      const range = document.createRange();
      const sel = window.getSelection();
      range.selectNodeContents(inputDiv);
      range.collapse(false);  // false = to end
      sel.removeAllRanges();
      sel.addRange(range);

      // 5. Focus it so the user can keep typing immediately
      inputDiv.focus();
    }
  });
}