(() => {
  const api = window.SpeakSmart.api.bind(window.SpeakSmart);
  async function loadProgress() {
    try {
      const data = await api("/api/progress");
      const pairs = {
        "stat-conversations": data.conversations, "stat-messages": data.messages,
        "stat-corrections": data.corrections, "stat-words": data.words,
        "progress-conversations": data.conversations, "progress-messages": data.messages,
        "progress-corrections": data.corrections, "progress-streak": data.streak,
        "progress-level": data.level, "sidebar-level": data.level,
        "top-streak": data.streak, "completion-value": `${data.completion}%`
      };
      Object.entries(pairs).forEach(([id, value]) => {
        const element = document.getElementById(id);
        if (element) element.textContent = value;
      });
      const ring = document.getElementById("progress-ring");
      if (ring) ring.style.background = `conic-gradient(#765de4 ${data.completion}%, #ebe8f6 0)`;
      await loadChallenges();
    } catch (error) {
      window.SpeakSmart.toast(error.message, "error");
    }
  }

  async function loadChallenges() {
    try {
      const { challenges } = await api("/api/challenges");
      const count = challenges.filter(item => item.completed).length;
      const label = document.getElementById("challenge-progress-label");
      if (label) label.textContent = `${count} of ${challenges.length} complete`;
      const bar = document.getElementById("challenge-progress-bar");
      if (bar) bar.style.width = `${count / challenges.length * 100}%`;
      const counter = document.getElementById("challenge-count");
      if (counter) counter.textContent = `${count}/${challenges.length}`;
      const summaryTitle = document.getElementById("challenge-summary-title");
      if (summaryTitle) {
        summaryTitle.textContent = count === challenges.length ? "You did it — all today's challenges are complete!" : count ? "You're making lovely progress." : "You're building a great habit.";
        document.getElementById("challenge-summary-copy").textContent = count === challenges.length ? "Come back tomorrow for a fresh set of challenges." : "Pick any challenge that feels right for you today.";
      }
      const preview = document.getElementById("dashboard-challenge");
      if (preview) {
        const next = challenges.find(item => !item.completed);
        preview.textContent = next ? `${next.title} — ${next.description}` : "Wonderful work! You've completed every challenge for today.";
      }
      const list = document.getElementById("challenge-list");
      if (list) {
        list.innerHTML = "";
        challenges.forEach(item => {
          const article = document.createElement("article");
          article.className = `challenge-item${item.completed ? " complete" : ""}`;
          const check = document.createElement("span");
          check.className = "challenge-check";
          check.innerHTML = `<i class="fa-solid ${item.completed ? "fa-check" : "fa-star"}"></i>`;
          const content = document.createElement("div");
          const title = document.createElement("h3");
          title.textContent = item.title;
          const description = document.createElement("p");
          description.textContent = item.description;
          const button = document.createElement("button");
          button.textContent = item.completed ? "Completed today" : "Mark as complete";
          button.disabled = item.completed;
          button.addEventListener("click", async () => {
            try {
              await api(`/api/challenges/${encodeURIComponent(item.id)}/complete`, { method: "POST", body: "{}" });
              window.SpeakSmart.toast("Challenge complete. Nice work!");
              loadChallenges();
              loadProgress();
            } catch (error) { window.SpeakSmart.toast(error.message, "error"); }
          });
          content.append(title, description, button);
          article.append(check, content);
          list.appendChild(article);
        });
      }
    } catch (error) {
      window.SpeakSmart.toast(error.message, "error");
    }
  }

  async function runSentenceTool(endpoint, inputId, resultId, kind) {
    const input = document.getElementById(inputId);
    const result = document.getElementById(resultId);
    const sentence = input.value.trim();
    if (!sentence) {
      window.SpeakSmart.toast("Write a sentence first, and we'll take it from there.", "error");
      input.focus();
      return;
    }
    result.innerHTML = '<div class="result-card"><p>Thinking it through with your AI tutor…</p></div>';
    try {
      const data = await api(endpoint, { method: "POST", body: JSON.stringify({ sentence }) });
      result.innerHTML = "";
      const card = document.createElement("div");
      card.className = "result-card";
      const add = (title, text, original = false) => {
        if (!text) return;
        const block = document.createElement("div");
        const heading = document.createElement("h4");
        heading.textContent = title;
        const copy = document.createElement("p");
        copy.textContent = text;
        if (original) copy.className = "original";
        block.append(heading, copy);
        card.appendChild(block);
      };
      if (kind === "grammar") {
        add("Your sentence", data.original, true);
        add("A clearer version", data.corrected);
        add("Why this works", data.explanation);
        add("The grammar rule", data.rule);
        add("Another example", data.example);
        add("A natural alternative", data.improved);
      } else {
        add("Your original", data.original, true);
        add("Grammatically corrected", data.corrected);
        add("More natural", data.natural);
        add("Professional", data.professional);
        add("What changed", data.explanation);
      }
      result.appendChild(card);
    } catch (error) {
      result.innerHTML = "";
      window.SpeakSmart.toast(error.message, "error");
    }
  }

  async function loadSettings() {
    try {
      const data = await api("/api/settings");
      document.querySelectorAll('input[name="level"]').forEach(input => { input.checked = input.value === data.level; });
    } catch (error) { window.SpeakSmart.toast(error.message, "error"); }
  }

  async function loadSavedWords() {
    try {
      const data = await api("/api/vocabulary");
      const list = document.getElementById("saved-words");
      list.innerHTML = "";
      if (!data.words.length) {
        list.innerHTML = '<div class="panel-card empty-state"><i class="fa-regular fa-bookmark"></i><p>Saved words will find a home here.</p></div>';
        return;
      }
      data.words.forEach(word => {
        const item = document.createElement("article");
        item.className = "saved-word";
        const title = document.createElement("b");
        title.textContent = word.word;
        const meaning = document.createElement("p");
        meaning.textContent = `${word.meaning}${word.tamil_meaning ? ` · ${word.tamil_meaning}` : ""}`;
        item.append(title, meaning);
        list.appendChild(item);
      });
    } catch (error) { window.SpeakSmart.toast(error.message, "error"); }
  }

  function renderWordCard(word, isWordOfDay = false) {
    const card = document.createElement("article");
    card.className = "word-card";
    const top = document.createElement("div");
    top.className = "word-card-top";
    const title = document.createElement("h3");
    title.textContent = word.word || "New word";
    const difficulty = document.createElement("span");
    difficulty.className = "difficulty";
    difficulty.textContent = isWordOfDay ? "WORD OF THE DAY" : (word.difficulty || "Practice");
    top.append(title, difficulty);
    const meaning = document.createElement("p");
    meaning.textContent = `${word.meaning || ""}${word.tamil_meaning ? ` · ${word.tamil_meaning}` : ""}`;
    const example = document.createElement("p");
    example.className = "word-example";
    example.textContent = word.example || "";
    const actions = document.createElement("div");
    actions.className = "word-actions";
    const tags = document.createElement("span");
    tags.className = "word-tags";
    tags.textContent = (word.synonyms || []).slice(0, 3).join(" · ");
    const button = document.createElement("button");
    button.innerHTML = '<i class="fa-regular fa-bookmark"></i> Save';
    button.addEventListener("click", async () => {
      try {
        await api("/api/save-word", { method: "POST", body: JSON.stringify(word) });
        button.innerHTML = '<i class="fa-solid fa-check"></i> Saved';
        button.disabled = true;
        window.SpeakSmart.toast(`${word.word} added to your collection.`);
        loadSavedWords();
        loadProgress();
      } catch (error) { window.SpeakSmart.toast(error.message, "error"); }
    });
    actions.append(tags, button);
    card.append(top, meaning, example, actions);
    return card;
  }

  document.getElementById("grammar-submit").addEventListener("click", () => runSentenceTool("/api/grammar", "grammar-input", "grammar-result", "grammar"));
  document.getElementById("improve-submit").addEventListener("click", () => runSentenceTool("/api/improve-sentence", "improve-input", "improve-result", "improve"));
  document.getElementById("save-settings").addEventListener("click", async () => {
    const level = document.querySelector('input[name="level"]:checked')?.value;
    if (!level) return;
    try {
      await api("/api/settings", { method: "POST", body: JSON.stringify({ level }) });
      document.getElementById("settings-status").textContent = "Saved — your tutor will meet you at this level.";
      document.getElementById("sidebar-level").textContent = level;
      window.SpeakSmart.toast("Your learning level has been saved.");
    } catch (error) { window.SpeakSmart.toast(error.message, "error"); }
  });
  document.getElementById("generate-vocabulary").addEventListener("click", async () => {
    const output = document.getElementById("vocab-results");
    const button = document.getElementById("generate-vocabulary");
    button.disabled = true;
    output.className = "vocab-grid";
    output.innerHTML = '<div class="result-card"><p>Your tutor is finding some useful words…</p></div>';
    try {
      const topic = document.getElementById("vocab-topic").value.trim() || "everyday communication";
      const data = await api("/api/vocabulary", { method: "POST", body: JSON.stringify({ topic }) });
      output.innerHTML = "";
      data.words.forEach((word, index) => output.appendChild(renderWordCard(word, index === 0)));
    } catch (error) {
      output.className = "vocab-grid empty-state";
      output.innerHTML = "";
      window.SpeakSmart.toast(error.message, "error");
    } finally { button.disabled = false; }
  });
  window.SpeakSmartDashboard = { loadProgress, loadChallenges, loadSettings, loadSavedWords };
  loadProgress();
  loadSavedWords();
})();
