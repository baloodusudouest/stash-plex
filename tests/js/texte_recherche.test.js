// Bobine 1.1.1 : texte de départ de la recherche « Lier… » (nom GEVI sans Part / Scene / Episode N).
// Lancé par la CI : node tests/js/texte_recherche.test.js
const path = require("path");
global.window = {};
global.document = { querySelector: () => null };
window.PluginApi = {
  React: { createElement() {}, useState() {}, useEffect() {}, useMemo() {}, useCallback() {}, useRef() {}, Fragment: 1 },
  libraries: { ReactRouterDOM: {} }, register: { route() {} }, patch: { before() {} },
};
require(path.join(__dirname, "..", "..", "plugin", "Bobine", "bobine.js"));
const f = window.__bobine.texteDeRecherche;
const cas = [
  ["Film Inventé: Episode 1", "Film Inventé"], ["Voyage Part 3", "Voyage"], ["Titre, Scene 5: un sous-titre", "Titre"],
  ["Titre (Part 2)", "Titre"], ["Titre - Sc. 6-1", "Titre"], ["Titre Pt. 4", "Titre"], ["Titre Chapter IV", "Titre"],
  ["Scene 4", "Scene 4"], ["Episode 2", "Episode 2"], ["La Rencontre au Port", "La Rencontre au Port"],
  ["Partner Swap", "Partner Swap"], ["", ""],
];
let echecs = 0;
for (const [entree, attendu] of cas) {
  const r = f(entree);
  if (r !== attendu) { echecs += 1; console.error(`NON : ${JSON.stringify(entree)} → ${JSON.stringify(r)}, attendu ${JSON.stringify(attendu)}`); }
}
// Filtre de recherche : nom ou description, studio avec ses sites.
const g = window.__bobine.filtreRecherche;
const attendus = [
  [g(" Voyage ", "nom", ""), { title: { value: "Voyage", modifier: "INCLUDES" } }],
  [g("plage", "description", "7"), { details: { value: "plage", modifier: "INCLUDES" },
    studios: { value: ["7"], modifier: "INCLUDES", depth: -1 } }],
  [g("", "nom", "7"), { studios: { value: ["7"], modifier: "INCLUDES", depth: -1 } }],
];
for (const [r, a] of attendus) {
  if (JSON.stringify(r) !== JSON.stringify(a)) { echecs += 1; console.error(`NON : ${JSON.stringify(r)}`); }
}
console.log(`${cas.length + attendus.length - echecs}/${cas.length + attendus.length} cas justes`);
process.exit(echecs ? 1 : 0);
