document.querySelectorAll(".umschalter").forEach((schalter) => {
  const bereich = document.getElementById(schalter.getAttribute("aria-controls"));

  schalter.addEventListener("click", () => {
    bereich.hidden = !bereich.hidden;
    schalter.setAttribute("aria-expanded", String(!bereich.hidden));
    schalter.textContent = bereich.hidden
      ? schalter.dataset.geschlossen
      : schalter.dataset.offen;
  });

  schalter.hidden = false;
});

const quiz = document.getElementById("hobby-quiz");
const fragen = quiz.querySelectorAll("fieldset");
const ergebnis = document.getElementById("quiz-ergebnis");

quiz.addEventListener("submit", (event) => {
  event.preventDefault();
  let punkte = 0;

  fragen.forEach((frage) => {
    const auswahl = frage.querySelector("input:checked");
    const richtig = auswahl !== null && auswahl.value === frage.dataset.richtig;
    frage.querySelector(".antwort").textContent = richtig ? "Richtig!" : "Leider falsch.";

    if (richtig) {
      punkte += 1;
    }
  });

  ergebnis.textContent = `${punkte} von ${fragen.length} Antworten richtig.`;
});

quiz.addEventListener("change", () => {
  fragen.forEach((frage) => {
    frage.querySelector(".antwort").textContent = "";
  });
  ergebnis.textContent = "";
});

document.getElementById("quiz").hidden = false;
