(() => {
  const scenarios = [
    ["Introducing yourself", "Share a little about who you are.", "fa-hand"],
    ["Talking with friends", "Enjoy a relaxed, everyday conversation.", "fa-mug-hot"],
    ["Job interviews", "Practice thoughtful interview answers.", "fa-briefcase"],
    ["College conversations", "Talk about classes and campus life.", "fa-graduation-cap"],
    ["Shopping", "Ask about products, sizes, and prices.", "fa-bag-shopping"],
    ["Travelling", "Practice useful phrases for your next trip.", "fa-plane"],
    ["Ordering food at a restaurant", "Choose a meal and make a friendly order.", "fa-utensils"],
    ["Talking with strangers", "Start a friendly conversation with someone new.", "fa-people-arrows-left-right"],
    ["Workplace communication", "Practice clear, professional communication.", "fa-building"],
    ["Group discussions", "Share your thoughts and respond to others.", "fa-users"]
  ];
  let conversationId = null;
  let activeScenario = "";
  let loading = false;
  const messages = () => document.getElementById("chat-messages");

  function addMessage(role, text, feedback = null) {
    const row = document.createElement("div");
    row.className = `message-row ${role === "user" ? "user-row" : "ai-row"}`;
    if (role === "assistant") {
      const avatar = document.createElement("span");
      avatar.className = "avatar ai-avatar";
      avatar.innerHTML = '<i class="fa-solid fa-sparkles"></i>';
      row.appendChild(avatar);
    }
    const content = document.createElement("div");
    content.className = "message-content";
    const bubble = document.createElement("div");
    bubble.className = "message-bubble";
    bubble.textContent = text;
    content.appendChild(bubble);
    if (role === "assistant" && feedback) content.appendChild(makeFeedback(feedback));
    if (role === "assistant") {
      const play = document.createElement("button");
      play.type = "button";
      play.className = "icon-button play-response";
      play.title = "Read this response aloud";
      play.setAttribute("aria-label", "Read this response aloud");
      play.innerHTML = '<i class="fa-solid fa-volume-high"></i>';
      content.appendChild(play);
    }
    const time = document.createElement("small");
    time.className = "message-time";
    time.textContent = new Date().toLocaleTimeString([], { hour: "numeric", minute: "2-digit" });
    content.appendChild(time);
    row.appendChild(content);
    messages().appendChild(row);
    messages().scrollTop = messages().scrollHeight;
  }

  function makeFeedback(feedback) {
    const details = document.createElement("details");
    details.className = "feedback-card";
    const summary = document.createElement("summary");
    summary.textContent = feedback.corrected && feedback.corrected !== feedback.original ? "A gentle correction for you" : "A little learning note";
    details.appendChild(summary);
    const addLine = (label, text, className = "") => {
      if (!text) return;
      const p = document.createElement("p");
      const caption = document.createElement("span");
      caption.className = "feedback-label";
      caption.textContent = `${label} `;
      p.append(caption, document.createTextNode(text));
      if (className) p.classList.add(className);
      details.appendChild(p);
    };
    if (feedback.corrected && feedback.corrected !== feedback.original) addLine("Try:", feedback.corrected, "corrected-text");
    addLine("Why:", feedback.explanation);
    addLine("Rule:", feedback.rule);
    addLine("Example:", feedback.example);
    const vocab = feedback.vocabulary;
    if (vocab && vocab.word) addLine(`New word — ${vocab.word}:`, `${vocab.meaning || ""}${vocab.example ? ` Example: ${vocab.example}` : ""}`);
    return details;
  }

  function showWelcome() {
    messages().innerHTML = "";
    const row = document.createElement("div");
    row.className = "message-row ai-row";
    row.innerHTML = '<span class="avatar ai-avatar"><i class="fa-solid fa-sparkles"></i></span><div class="message-content"><div class="message-bubble">Hi there! I\'m so glad you\'re here. We can talk about anything you\'d like, and I\'ll gently help you grow your English along the way. What\'s something good that happened today?</div><small class="message-time">Your patient practice partner</small></div>';
    messages().appendChild(row);
  }

  async function loadHistory(id = null) {
    try {
      const query = id ? `?conversation_id=${encodeURIComponent(id)}` : "";
      const data = await window.SpeakSmart.api(`/api/history${query}`);
      const list = document.getElementById("history-list");
      list.innerHTML = "";
      data.conversations.forEach(item => {
        const button = document.createElement("button");
        button.className = `history-item${item.id === data.conversation_id ? " active" : ""}`;
        button.textContent = item.title || "New conversation";
        button.title = item.title;
        button.addEventListener("click", () => loadHistory(item.id));
        list.appendChild(button);
      });
      conversationId = data.conversation_id || null;
      activeScenario = data.conversations.find(item => item.id === conversationId)?.scenario || "";
      updateScenarioBanner();
      if (!data.messages.length) {
        showWelcome();
      } else {
        messages().innerHTML = "";
        data.messages.forEach(item => {
          if (item.role === "user") addMessage("user", item.content);
          else addMessage("assistant", item.content, item.feedback);
        });
      }
    } catch (error) {
      window.SpeakSmart.toast(error.message, "error");
    }
  }

  function updateScenarioBanner() {
    const banner = document.getElementById("scenario-banner");
    banner.hidden = !activeScenario;
    document.getElementById("scenario-name").textContent = activeScenario;
  }

  function newChat(scenario = "") {
    conversationId = null;
    activeScenario = scenario;
    updateScenarioBanner();
    showWelcome();
    window.SpeakSmart.showPage("conversation", { skipHistory: true });
    if (scenario) {
      document.getElementById("chat-input").focus();
      window.SpeakSmart.toast(`Scenario ready: ${scenario}. Say hello to begin.`);
    }
  }

  async function sendMessage(event) {
    event.preventDefault();
    const input = document.getElementById("chat-input");
    const text = input.value.trim();
    if (!text || loading) return;
    addMessage("user", text);
    input.value = "";
    input.style.height = "auto";
    loading = true;
    document.getElementById("typing-indicator").hidden = false;
    try {
      const data = await window.SpeakSmart.api("/api/chat", {
        method: "POST",
        body: JSON.stringify({ message: text, conversation_id: conversationId, scenario: activeScenario })
      });
      conversationId = data.conversation_id;
      addMessage("assistant", data.feedback.reply, { ...data.feedback, original: text });
      window.SpeakSmartDashboard?.loadProgress();
      loadHistory(conversationId);
    } catch (error) {
      window.SpeakSmart.toast(error.message, "error");
      addMessage("assistant", "I'm sorry, I couldn't reach your tutor just now. Please try again in a moment.");
      // Remove the failed exchange from the visible thread so the learner can resend it.
      messages().lastElementChild?.remove();
      messages().lastElementChild?.remove();
      input.value = text;
    } finally {
      loading = false;
      document.getElementById("typing-indicator").hidden = true;
      input.focus();
    }
  }

  function renderScenarios() {
    const grid = document.getElementById("scenario-grid");
    scenarios.forEach(([name, description, icon]) => {
      const card = document.createElement("article");
      card.className = "scenario-card";
      const iconBox = document.createElement("span");
      iconBox.className = "scenario-icon";
      iconBox.innerHTML = `<i class="fa-solid ${icon}"></i>`;
      const title = document.createElement("h3");
      title.textContent = name;
      const copy = document.createElement("p");
      copy.textContent = description;
      const button = document.createElement("button");
      button.innerHTML = 'Practice this <i class="fa-solid fa-arrow-right"></i>';
      button.addEventListener("click", () => newChat(name));
      card.append(iconBox, title, copy, button);
      grid.appendChild(card);
    });
  }

  document.getElementById("chat-form").addEventListener("submit", sendMessage);
  document.getElementById("new-chat").addEventListener("click", () => newChat());
  document.getElementById("clear-chat").addEventListener("click", () => newChat());
  document.getElementById("end-scenario").addEventListener("click", () => newChat());
  document.getElementById("chat-input").addEventListener("input", event => {
    event.target.style.height = "auto";
    event.target.style.height = `${Math.min(event.target.scrollHeight, 110)}px`;
  });
  renderScenarios();
  window.SpeakSmartChat = { loadHistory, newChat };
})();
