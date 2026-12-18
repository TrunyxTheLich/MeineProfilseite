function zielAufklappen() {
  const ziel = document.getElementById(location.hash.slice(1));
  if (ziel instanceof HTMLDetailsElement) {
    ziel.open = true;
  }
}

zielAufklappen();
window.addEventListener("hashchange", zielAufklappen);

async function bewertungLaden(url, eingaben) {
  const antwort = await fetch(url, { method: "POST", body: eingaben });
  const html = await antwort.text();
  const seite = new DOMParser().parseFromString(html, "text/html");
  return { erfolgreich: antwort.ok, seite };
}

function bewertungAnzeigen(ergebnis, antwort, begegnungsId) {
  const begegnung = antwort.seite.getElementById("begegnung-" + begegnungsId);
  const bewertung = begegnung?.querySelector(".bewertungsergebnis");
  if (antwort.erfolgreich && bewertung && bewertung.textContent.trim()) {
    ergebnis.replaceChildren(...bewertung.childNodes);
    return;
  }

  const fehler = antwort.seite.querySelector('[role="alert"]');
  ergebnis.textContent = fehler?.textContent || "Die Bewertung konnte nicht geladen werden.";
}

async function begegnungBewerten(event) {
  event.preventDefault();

  const formular = event.currentTarget;
  const ergebnis = formular.nextElementSibling;
  const button = formular.querySelector('button[type="submit"]');
  const eingaben = new FormData(formular);
  button.setAttribute("aria-disabled", "true");
  formular.dataset.bewertungLaeuft = "ja";

  try {
    const antwort = await bewertungLaden(formular.action, eingaben);
    bewertungAnzeigen(ergebnis, antwort, eingaben.get("id"));
  } catch {
    ergebnis.textContent = "Die Verbindung ist fehlgeschlagen. Versuche es erneut.";
  } finally {
    button.removeAttribute("aria-disabled");
    delete formular.dataset.bewertungLaeuft;
  }
}

for (const formular of document.querySelectorAll(".bewertungsformular")) {
  formular.addEventListener("submit", (event) => {
    if (formular.dataset.bewertungLaeuft === "ja") {
      event.preventDefault();
      return;
    }
    begegnungBewerten(event);
  });
}

function entfernenEinrichten(button) {
  button.addEventListener("click", () => {
    const feld = button.closest(".entwurfsgruppe");
    const hinzufuegen = feld.parentElement.querySelector("[data-entwurfsfeld]");
    feld.remove();
    hinzufuegen.focus();
  });
  button.hidden = false;
}

for (const button of document.querySelectorAll(".entwurfsfeld-entfernen")) {
  entfernenEinrichten(button);
}

function entwurfsfeldHinzufuegen(button, vorlage) {
  const feld = vorlage.content.cloneNode(true);
  const name = feld.querySelector("input");
  entfernenEinrichten(feld.querySelector(".entwurfsfeld-entfernen"));
  button.before(feld);
  name.focus();
}

for (const button of document.querySelectorAll("[data-entwurfsfeld]")) {
  const vorlage = document.getElementById(button.dataset.entwurfsfeld);
  button.addEventListener("click", () => entwurfsfeldHinzufuegen(button, vorlage));
  button.hidden = false;
}
