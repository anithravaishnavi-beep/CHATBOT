(() => {
  const pageNames = {
    dashboard: "Dashboard", conversation: "AI conversation", grammar: "Grammar coach",
    vocabulary: "Vocabulary builder", improve: "Sentence studio", scenarios: "Practice scenarios",
    challenges: "Daily challenges", progress: "My progress", settings: "Settings"
  };
  window.SpeakSmart = {
    currentPage: "dashboard",
    async api(url, options = {}) {
      const response = await fetch(url, {
        ...options,
        headers: { "Content-Type": "application/json", ...(options.headers || {}) }
      });
      const data = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(data.error || "Something went wrong. Please try again.");
      return data;
    },
    toast(message, type = "info") {
      const container = document.getElementById("toast-container");
      const toast = document.createElement("div");
      toast.className = `toast show align-items-center text-bg-${type === "error" ? "danger" : "dark"} border-0`;
      toast.setAttribute("role", "status");
      toast.innerHTML = '<div class="d-flex"><div class="toast-body"></div><button type="button" class="btn-close btn-close-white me-2 m-auto" aria-label="Close"></button></div>';
      toast.querySelector(".toast-body").textContent = message;
      toast.querySelector("button").addEventListener("click", () => toast.remove());
      container.appendChild(toast);
      window.setTimeout(() => toast.remove(), 4200);
    },
    showPage(name, options = {}) {
      if (!pageNames[name]) name = "dashboard";
      this.currentPage = name;
      document.querySelectorAll(".page-section").forEach(section => section.classList.toggle("active", section.id === `page-${name}`));
      document.querySelectorAll(".side-nav [data-page]").forEach(link => link.classList.toggle("active", link.dataset.page === name));
      document.getElementById("page-crumb").textContent = pageNames[name];
      document.getElementById("sidebar").classList.remove("open");
      if (name === "conversation" && !options.skipHistory) window.SpeakSmartChat?.loadHistory();
      if (name === "vocabulary") window.SpeakSmartDashboard?.loadSavedWords();
      if (name === "challenges") window.SpeakSmartDashboard?.loadChallenges();
      if (name === "progress" || name === "dashboard") window.SpeakSmartDashboard?.loadProgress();
      if (name === "settings") window.SpeakSmartDashboard?.loadSettings();
    }
  };

  document.addEventListener("click", event => {
    const link = event.target.closest("[data-page]");
    if (!link) return;
    const page = link.dataset.page;
    if (!page) return;
    event.preventDefault();
    history.replaceState(null, "", `#${page}`);
    window.SpeakSmart.showPage(page);
  });
  document.getElementById("menu-toggle").addEventListener("click", () => {
    document.getElementById("sidebar").classList.toggle("open");
  });
  window.addEventListener("hashchange", () => window.SpeakSmart.showPage(location.hash.slice(1)));
  document.addEventListener("DOMContentLoaded", () => window.SpeakSmart.showPage(location.hash.slice(1) || "dashboard"));
})();
