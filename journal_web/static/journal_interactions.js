const dateFormat = new Intl.DateTimeFormat(undefined, {
  dateStyle: "medium",
  timeStyle: "short",
});

for (const time of document.querySelectorAll("time[datetime]")) {
  time.textContent = dateFormat.format(new Date(time.dateTime));
}

const photo = document.querySelector("#photo");
const species = document.querySelector("#species");
const preview = document.querySelector("#photo-preview");
const original = document.querySelector("#original-photo");
const status = document.querySelector("#suggestion-status");
const suggestions = document.querySelector("#suggestions");
let previewUrl;
let activeRequest;
let selectedSuggestion;

photo.addEventListener("change", async () => {
  activeRequest?.abort();
  if (previewUrl) URL.revokeObjectURL(previewUrl);
  preview.hidden = true;
  original.removeAttribute("src");
  suggestions.hidden = true;
  suggestions.replaceChildren();
  status.textContent = "";
  if (species.value === selectedSuggestion) species.value = "";
  selectedSuggestion = undefined;

  const file = photo.files[0];
  if (!file) return;
  if (file.size > 10 * 1024 * 1024) {
    status.textContent = "Choose a photo that is 10 MB or smaller.";
    return;
  }

  previewUrl = URL.createObjectURL(file);
  original.src = previewUrl;
  preview.hidden = false;

  const controller = new AbortController();
  activeRequest = controller;
  status.textContent = "Looking for birds…";
  const body = new FormData();
  body.append("photo", file);
  try {
    const result = await fetch(photo.form.dataset.suggestionUrl, { method: "POST", body, signal: controller.signal });
    const data = await result.json();
    if (controller.signal.aborted) return;
    if (!result.ok) {
      status.textContent = typeof data.detail === "string" ? data.detail : "Suggestions are unavailable. Enter a species manually.";
      return;
    }
    status.textContent = data.suggestions.length
      ? "Choose a suggestion or enter a species."
      : "No confident species suggestion. Enter a species or use Unknown.";
    for (const name of data.suggestions) {
      const button = document.createElement("button");
      button.type = "button";
      button.textContent = name;
      button.addEventListener("click", () => {
        species.value = name;
        selectedSuggestion = name;
        species.focus();
      });
      suggestions.append(button);
    }
    suggestions.hidden = data.suggestions.length === 0;
  } catch (error) {
    if (!controller.signal.aborted) {
      status.textContent = "Suggestions are unavailable. Enter a species manually.";
    }
  }
});
