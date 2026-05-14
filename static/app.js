const healthStatus = document.getElementById("health-status");
const totalVotes = document.getElementById("total-votes");
const resultsList = document.getElementById("results-list");
const voteForm = document.getElementById("vote-form");
const chosenColor = document.getElementById("chosen-color");
const serverHost = document.getElementById("server-host");
const formMessage = document.getElementById("form-message");

const COLORS = ["Red", "Green", "Don't care"];

function buildBaseUrl(host) {
  const trimmed = host.trim();
  if (!trimmed) {
    throw new Error("Server host is required.");
  }
  if (trimmed.startsWith("http://") || trimmed.startsWith("https://")) {
    return trimmed.replace(/\/$/, "");
  }
  return `http://${trimmed.replace(/\/$/, "")}`;
}

function renderResults(statistics, total) {
  totalVotes.textContent = `Total votes: ${total}`;
  resultsList.replaceChildren();

  for (const color of COLORS) {
    const percent = statistics[color] ?? 0;
    const item = document.createElement("li");
    item.className = "results__item";
    item.innerHTML = `
      <div class="results__label">
        <span>${color}</span>
        <span>${percent}%</span>
      </div>
      <div class="results__bar" aria-hidden="true">
        <motion.div class="results__fill" style="width: ${percent}%"></div>
      </div>
    `;
    resultsList.appendChild(item);
  }
}

function setMessage(text, isError = false) {
  formMessage.textContent = text;
  formMessage.classList.toggle("form-message--error", isError);
}

async function checkHealth() {
  try {
    const baseUrl = buildBaseUrl(serverHost.value);
    const response = await fetch(`${baseUrl}/health`);
    if (!response.ok) {
      throw new Error(`Health check failed with status ${response.status}`);
    }
    const body = await response.json();
    healthStatus.textContent = body.healthy ? "Server is healthy." : "Server reported unhealthy.";
  } catch (error) {
    healthStatus.textContent = "Server is unreachable.";
  }
}

voteForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  setMessage("Submitting vote...");

  try {
    const baseUrl = buildBaseUrl(serverHost.value);
    const response = await fetch(`${baseUrl}/submit`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ chosen_color: chosenColor.value }),
    });

    if (!response.ok) {
      throw new Error(`Submit failed with status ${response.status}`);
    }

    const body = await response.json();
    renderResults(body.statistics, body.total_votes);
    setMessage("Vote submitted.");
    await checkHealth();
  } catch (error) {
    setMessage(error.message, true);
  }
});

serverHost.value = window.location.host || "127.0.0.1:8000";
renderResults({ Red: 0, Green: 0, "Don't care": 0 }, 0);
checkHealth();
