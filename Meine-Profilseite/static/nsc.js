const tabelle = document.querySelector("#nsc-tabelle");

if (tabelle) {
  const zeilen = Array.from(tabelle.tBodies[0].rows);
  ergebnisseBlaettern(zeilen);
  kopierenEinrichten(zeilen);
}

function ergebnisseBlaettern(zeilen) {
  const seitenstatus = document.querySelector("#nsc-seite");
  const zurueck = document.querySelector("#nsc-zurueck");
  const weiter = document.querySelector("#nsc-weiter");
  const seitengroesse = 10;
  let seite = 0;

  function seiteAnzeigen() {
    const start = seite * seitengroesse;
    const ende = Math.min(start + seitengroesse, zeilen.length);
    zeilen.forEach((zeile, index) => {
      zeile.hidden = index < start || index >= ende;
    });
    seitenstatus.textContent = `NSCs ${start + 1} bis ${ende} von ${zeilen.length}`;
    zurueck.disabled = seite === 0;
    weiter.disabled = ende === zeilen.length;
  }

  zurueck.hidden = weiter.hidden = zeilen.length <= seitengroesse;
  zurueck.addEventListener("click", () => {
    seite -= 1;
    seiteAnzeigen();
  });
  weiter.addEventListener("click", () => {
    seite += 1;
    seiteAnzeigen();
  });
  seiteAnzeigen();
}

function kopierenEinrichten(zeilen) {
  const kopieren = document.querySelector("#nsc-kopieren");
  const kopierstatus = document.querySelector("#nsc-kopierstatus");
  const namensfeld = document.querySelector("#nsc-namen");

  kopieren.hidden = false;
  kopieren.addEventListener("click", async () => {
    const namen = zeilen.map((zeile) => zeile.cells[0].textContent).join("\n");
    try {
      await navigator.clipboard.writeText(namen);
      kopierstatus.textContent = `Kopierte Namen: ${zeilen.length}`;
    } catch {
      document.querySelector("#nsc-namen-label").hidden = false;
      namensfeld.hidden = false;
      namensfeld.value = namen;
      namensfeld.focus();
      namensfeld.select();
      kopierstatus.textContent = "Drücke Strg+C, um die ausgewählten Namen zu kopieren.";
    }
  });
}
