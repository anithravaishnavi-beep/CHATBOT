(() => {
  const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
  const button = document.getElementById("mic-button");
  const status = document.getElementById("voice-status");
  let recognition = null;
  if (SpeechRecognition) {
    recognition = new SpeechRecognition();
    recognition.lang = "en-US";
    recognition.interimResults = true;
    recognition.continuous = false;
    recognition.onstart = () => {
      button.classList.add("active");
      status.textContent = "Listening… speak naturally. Your words will appear above before you send.";
    };
    recognition.onresult = event => {
      const input = document.getElementById("chat-input");
      let transcript = "";
      for (let i = 0; i < event.results.length; i++) transcript += event.results[i][0].transcript;
      input.value = transcript;
      input.dispatchEvent(new Event("input"));
    };
    recognition.onerror = event => {
      status.textContent = event.error === "not-allowed"
        ? "Microphone access was blocked. Allow microphone access in your browser settings."
        : "Speech recognition stopped. You can type your message instead.";
      button.classList.remove("active");
    };
    recognition.onend = () => button.classList.remove("active");
  } else {
    button.addEventListener("click", () => {
      status.textContent = "Speech recognition isn't available in this browser. Try a current version of Chrome or Edge, or type your message.";
    });
  }
  if (recognition) button.addEventListener("click", () => {
    if (button.classList.contains("active")) recognition.stop();
    else {
      try { recognition.start(); }
      catch { status.textContent = "Microphone is already listening. Please finish speaking or try again."; }
    }
  });
  document.getElementById("chat-messages").addEventListener("click", event => {
    const playButton = event.target.closest(".play-response");
    if (!playButton || !("speechSynthesis" in window)) return;
    window.speechSynthesis.cancel();
    const bubble = playButton.closest(".message-content").querySelector(".message-bubble");
    const utterance = new SpeechSynthesisUtterance(bubble.textContent);
    utterance.lang = "en-US";
    utterance.rate = 0.92;
    window.speechSynthesis.speak(utterance);
  });
  document.getElementById("stop-speech").addEventListener("click", () => {
    if ("speechSynthesis" in window) window.speechSynthesis.cancel();
  });
})();
