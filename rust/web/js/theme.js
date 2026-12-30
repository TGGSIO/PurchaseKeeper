// Avant le premier affichage : évite un éclair blanc en mode sombre.
document.documentElement.dataset.theme = location.hash === "#sombre" ? "dark" : "light";
