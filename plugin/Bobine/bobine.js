// Bobine 1.4.0 — page « Regroupements » dans Stash (/plugin/bobine).
// Sans JSX ni outil de construction : React de Stash par PluginApi.React.createElement.
// Toutes les écritures passent par le script Python (runPluginOperation / runPluginTask) et ses garde-fous :
// réglage « Autoriser les écritures », sauvegarde de la base avant la première écriture, journal des créations.
(function () {
  "use strict";

  const PluginApi = window.PluginApi;
  if (!PluginApi) return;
  const React = PluginApi.React;
  const h = React.createElement;
  const { useState, useEffect, useMemo, useCallback, useRef } = React;
  const { NavLink, Link } = PluginApi.libraries.ReactRouterDOM;

  const ID_PLUGIN = "Bobine";
  const ROUTE = "/plugin/bobine";
  const TACHE_CALCUL = "Bobine : calculer (à blanc)";

  // ---------------------------------------------------------------------------------------------------------
  // Appels à Stash

  function adresse(chemin) {
    const base = document.querySelector("base");
    const racine = base && base.href ? base.href : window.location.origin + "/";
    return new URL(chemin.replace(/^\//, ""), racine).toString();
  }

  async function graphql(query, variables) {
    const r = await fetch(adresse("/graphql"), {
      method: "POST",
      credentials: "same-origin",
      headers: { "Content-Type": "application/json", Accept: "application/json" },
      body: JSON.stringify({ query, variables: variables || {} }),
    });
    let corps;
    try {
      corps = await r.json();
    } catch (e) {
      throw new Error(`Stash a répondu ${r.status} sans JSON`);
    }
    if (corps.errors && corps.errors.length) {
      throw new Error(corps.errors.map((e) => e.message).join(" ; "));
    }
    return corps.data;
  }

  // Opération immédiate du script (lire, creer, refuser, ne_plus_refuser, annuler).
  async function operation(args) {
    const d = await graphql(
      "mutation O($p: ID!, $a: Map) { runPluginOperation(plugin_id: $p, args: $a) }",
      { p: ID_PLUGIN, a: args }
    );
    let sortie = d.runPluginOperation;
    if (typeof sortie === "string") {
      try {
        sortie = JSON.parse(sortie);
      } catch (e) {
        /* texte brut */
      }
    }
    if (sortie && typeof sortie === "object" && sortie.error) throw new Error(sortie.error);
    if (sortie && typeof sortie === "object" && "output" in sortie && Object.keys(sortie).length <= 2) {
      return sortie.output;
    }
    return sortie;
  }

  // Tâche de fond dans la file de Stash (calcul, lot d'un studio) ; rend l'identifiant du travail.
  async function tache(nomTache, args, description) {
    if (nomTache) {
      const d = await graphql("mutation T($p: ID!, $t: String) { runPluginTask(plugin_id: $p, task_name: $t) }", {
        p: ID_PLUGIN,
        t: nomTache,
      });
      return d.runPluginTask;
    }
    try {
      const d = await graphql(
        "mutation T($p: ID!, $d: String, $a: Map) { runPluginTask(plugin_id: $p, description: $d, args_map: $a) }",
        { p: ID_PLUGIN, d: description, a: args }
      );
      return d.runPluginTask;
    } catch (e) {
      // Stash plus ancien : arguments sous l'ancienne forme (liste clé / valeur).
      const liste = Object.keys(args).map((k) => ({ key: k, value: { str: String(args[k]) } }));
      const d = await graphql(
        "mutation T($p: ID!, $d: String, $a: [PluginArgInput!]) { runPluginTask(plugin_id: $p, description: $d, args: $a) }",
        { p: ID_PLUGIN, d: description, a: liste }
      );
      return d.runPluginTask;
    }
  }

  async function etatTravail(id) {
    const d = await graphql("query J($i: ID!) { findJob(input: {id: $i}) { id status progress error } }", { i: id });
    return d.findJob;
  }

  // ---------------------------------------------------------------------------------------------------------
  // Petits morceaux

  const LIBELLES_INDICE = {
    part: "Part / Episode N",
    scene: "Scene N",
    iafd: "IAFD",
    gevi: "GEVI",
    gevi_acteurs: "GEVI (acteurs)",
    gevi_nom: "GEVI (nom)",
    film_entier: "film entier",
    studios_reunis: "studios réunis",
    meme_reseau: "même réseau",
  };

  function duree(secondes) {
    if (!secondes) return "";
    const s = Math.round(secondes);
    const hh = Math.floor(s / 3600);
    const mm = Math.floor((s % 3600) / 60);
    const ss = String(s % 60).padStart(2, "0");
    return hh ? `${hh}:${String(mm).padStart(2, "0")}:${ss}` : `${mm}:${ss}`;
  }

  function date(iso) {
    if (!iso) return "";
    const d = new Date(iso);
    if (isNaN(d.getTime())) return iso;
    return d.toLocaleString("fr-FR", { dateStyle: "short", timeStyle: "short" });
  }

  function pastille(texte, sorte, titre) {
    return h("span", { className: `bobine-pastille bobine-${sorte || "neutre"}`, title: titre || "" }, texte);
  }

  function IconeBobine() {
    return h(
      "svg",
      { viewBox: "0 0 24 24", width: 18, height: 18, fill: "none", stroke: "currentColor", strokeWidth: 2,
        strokeLinecap: "round", strokeLinejoin: "round", "aria-hidden": "true" },
      h("circle", { cx: 12, cy: 12, r: 9 }),
      h("circle", { cx: 12, cy: 12, r: 1.5 }),
      h("circle", { cx: 12, cy: 6.5, r: 1.8 }),
      h("circle", { cx: 12, cy: 17.5, r: 1.8 }),
      h("circle", { cx: 6.5, cy: 12, r: 1.8 }),
      h("circle", { cx: 17.5, cy: 12, r: 1.8 })
    );
  }

  function normaliser(t) {
    return String(t || "")
      .normalize("NFD")
      .replace(/[̀-ͯ]/g, "")
      .toLowerCase();
  }

  // ---------------------------------------------------------------------------------------------------------
  // Carte d'une proposition

  function Carte(props) {
    const { p, ecritures, occupe, encours, onCreer, onRefuser, homonymes, onReunir, onSeparer } = props;
    const [choix, setChoix] = useState(() => {
      const c = {};
      p.scenes.forEach((sc) => {
        c[sc.id] = { pris: !sc.doublon, position: sc.position };
      });
      return c;
    });
    const [sorte, setSorte] = useState(p.sorte || "scenes");

    const pris = p.scenes.filter((sc) => choix[sc.id] && choix[sc.id].pris);
    const positions = pris.map((sc) => Number(choix[sc.id].position));
    const positionsOk = positions.every((n) => Number.isInteger(n) && n >= 0 && n <= 999);
    const enDouble = positions.length !== new Set(positions).size;
    const modifie = p.scenes.some(
      (sc) => choix[sc.id].pris !== !sc.doublon || Number(choix[sc.id].position) !== sc.position
    );

    const raisons = [];
    if (p.scenes.some((sc) => sc.doublon)) raisons.push(pastille("doublon possible", "attention", "même studio, même numéro, durées proches : décochée par défaut"));
    if (p.scenes.some((sc) => sc.serie) && !p.film_entier) raisons.push(pastille("série ?", "attention", "« Episode » sans film entier : peut être une série plutôt qu'un film"));
    if (p.indices.includes("gevi_nom")) raisons.push(pastille("nom GEVI : à vérifier", "attention", "scène manquante d'un groupe, retrouvée par son nom et sa date sur GEVI"));
    if (p.indices.includes("gevi_acteurs")) raisons.push(pastille("acteurs : à vérifier", "attention", "scènes retrouvées par les noms des acteurs sur GEVI"));
    if (p.indices.includes("gevi") && !p.film_entier) raisons.push(pastille("GEVI sans film entier", "attention"));

    function changer(id, champ, valeur) {
      setChoix((c) => Object.assign({}, c, { [id]: Object.assign({}, c[id], { [champ]: valeur }) }));
    }

    function creer() {
      const liste = pris.map((sc) => ({ id: sc.id, position: Number(choix[sc.id].position) }));
      onCreer(p, modifie || p.cles_reunies ? liste : null, sorte !== (p.sorte || "scenes") ? sorte : null);
    }

    const bloque = !ecritures || occupe || !pris.length || !positionsOk;
    let motif = "";
    if (!ecritures) motif = "« Autoriser les écritures » n'est pas coché dans les réglages de Bobine";
    else if (!pris.length) motif = "aucune scène cochée";
    else if (!positionsOk) motif = "position entre 0 et 999";

    return h(
      "div",
      { className: "bobine-carte" + (p.sure ? " bobine-sure" : "") },
      h(
        "div",
        { className: "bobine-carte-tete" },
        h("div", { className: "bobine-titre" }, p.titre),
        p.adresse_gevi
          ? h("a", { className: "bobine-lien-gevi", href: p.adresse_gevi, target: "_blank", rel: "noopener noreferrer",
              title: "fiche GEVI du film (nouvel onglet)" }, "GEVI ↗")
          : null,
        h(
          "div",
          { className: "bobine-pastilles" },
          p.sure ? pastille("sûr", "ok") : null,
          h("button", { className: "bobine-pastille bobine-bascule " + (sorte === "film" ? "bobine-info" : "bobine-neutre"),
            disabled: occupe, onClick: () => setSorte(sorte === "film" ? "scenes" : "film"),
            title: "collection Plex « Film: … » (les scènes forment un film) ou « Scènes: … » (scènes regroupées) ; cliquer pour changer" },
            sorte === "film" ? "Film ⇄" : "Scènes ⇄"),
          p.mode === "completer" && p.groupe_existant
            ? h(Link, { to: `/groups/${p.groupe_existant.id}`, className: "bobine-pastille bobine-info" },
                `compléter « ${p.groupe_existant.name} »`)
            : pastille("nouveau groupe", "info"),
          p.indices.filter((i) => LIBELLES_INDICE[i]).map((i) => h(React.Fragment, { key: i }, pastille(LIBELLES_INDICE[i]))),
          raisons.map((r, i) => h(React.Fragment, { key: "r" + i }, r))
        )
      ),
      h(
        "table",
        { className: "bobine-scenes" },
        h(
          "tbody",
          null,
          p.scenes.map((sc) =>
            h(
              "tr",
              { key: sc.id, className: choix[sc.id].pris ? "" : "bobine-ecartee" },
              h("td", { className: "bobine-case" },
                h("input", { type: "checkbox", checked: choix[sc.id].pris, disabled: occupe,
                  title: "mettre cette scène dans le groupe",
                  onChange: (e) => changer(sc.id, "pris", e.target.checked) })),
              h("td", { className: "bobine-vignette" },
                h("a", { href: adresse(`/scenes/${sc.id}`), target: "_blank", rel: "noopener" },
                  h("img", { src: adresse(`/scene/${sc.id}/screenshot`), loading: "lazy", alt: "" }))),
              h("td", { className: "bobine-scene" },
                h("a", { href: adresse(`/scenes/${sc.id}`), target: "_blank", rel: "noopener" }, sc.titre || `scène ${sc.id}`),
                h("div", { className: "bobine-details" },
                  [sc.film_entier ? "film entier" : null, duree(sc.duree), sc.date,
                   sc.studio && sc.studio !== p.studio.name ? sc.studio : null,
                   sc.groupes && sc.groupes.length ? "groupes : " + sc.groupes.join(", ") : null]
                    .filter(Boolean).join(" · ")),
                h("div", { className: "bobine-pastilles" },
                  sc.film_entier ? null : pastille(LIBELLES_INDICE[sc.indice] || sc.indice),
                  sc.gevi
                    ? h("a", { className: "bobine-pastille bobine-info", href: sc.gevi, target: "_blank",
                        rel: "noopener noreferrer", title: "page GEVI de cette scène (nouvel onglet)" }, "GEVI ↗")
                    : null,
                  sc.doublon ? pastille("doublon ?", "attention") : null,
                  sc.serie && !p.film_entier ? pastille("série ?", "attention") : null)),
              h("td", { className: "bobine-position" },
                h("label", null, "position",
                  h("input", { type: "number", min: 0, max: 999, className: "form-control form-control-sm text-input",
                    value: choix[sc.id].position, disabled: occupe || !choix[sc.id].pris,
                    onChange: (e) => changer(sc.id, "position", e.target.value) })))
            )
          )
        )
      ),
      h(
        "div",
        { className: "bobine-actions" },
        enDouble ? h("span", { className: "bobine-note" }, "deux scènes à la même position") : null,
        modifie ? h("span", { className: "bobine-note" }, "choix modifié") : null,
        p.cles_reunies
          ? h("span", { className: "bobine-note bobine-note-info" },
              `réuni avec ${p.reunis.map((x) => x.studio.name).join(", ")} — studio du groupe : ${p.studio_groupe}`)
          : null,
        p.cles_reunies
          ? h("button", { className: "btn btn-link btn-sm", disabled: occupe, onClick: () => onSeparer(p) }, "Séparer")
          : null,
        (homonymes || []).map((x) =>
          h("button", { key: x.cle, className: "btn btn-secondary btn-sm", disabled: occupe, onClick: () => onReunir(p, x),
            title: "même titre chez un autre studio : un seul groupe pour les deux" },
            `Réunir avec ${x.studio.name || "(sans studio)"} (${x.scenes.length})`)),
        h("button", { className: "btn btn-secondary btn-sm", disabled: occupe, onClick: () => onRefuser(p),
          title: "ne plus proposer ce film (rien n'est écrit dans Stash)" }, "Refuser"),
        h("button", { className: "btn btn-primary btn-sm", disabled: bloque, title: motif, onClick: creer },
          encours ? "…" : p.mode === "completer" ? "Compléter" : "Créer")
      )
    );
  }


  // ---------------------------------------------------------------------------------------------------------
  // Carte d'une collection (1.3.0) : films d'une même suite (Whisparr / TMDB), rangés en sous-groupes d'un groupe.

  const LIBELLES_MEMBRE = {
    groupe: ["groupe existant", "neutre"],
    film_seul: ["groupe à créer", "info"],
    parties: ["en parties : à vérifier", "attention"],
  };

  function CarteCollection(props) {
    const { p, ecritures, occupe, encours, onCreer, onRefuser } = props;
    const [choix, setChoix] = useState(() => {
      const c = {};
      p.membres.forEach((m, i) => { c[m.tmdb] = { pris: !m.deja, position: i + 1 }; });
      return c;
    });
    // Après « Recalculer », une carte de même clé peut recevoir un film de plus : valeur par défaut (7 d'Ultron).
    const ch = (m) => choix[m.tmdb] || { pris: !m.deja, position: p.membres.indexOf(m) + 1 };
    const nouvelle = p.mode === "nouveau";              // Compléter : les films s'ajoutent à la suite, sans position
    const nouveaux = p.membres.filter((m) => !m.deja && ch(m).pris);
    const positions = nouveaux.map((m) => Number(ch(m).position));
    const positionsOk = !nouvelle || positions.every((n) => Number.isInteger(n) && n >= 1 && n <= 999);
    const seuil = nouvelle ? 2 : 1;
    const modifie = p.membres.some((m, i) => !m.deja && (!ch(m).pris || (nouvelle && Number(ch(m).position) !== i + 1)));

    function changer(m, champ, valeur) {
      setChoix((c) => Object.assign({}, c, { [m.tmdb]: Object.assign({}, ch(m), { [champ]: valeur }) }));
    }

    function creer() {
      const ordre = nouvelle
        ? nouveaux.slice().sort((a, b) => Number(ch(a).position) - Number(ch(b).position)) : nouveaux;
      onCreer(p, modifie ? ordre.map((m) => m.tmdb) : null);
    }

    const bloque = !ecritures || occupe || nouveaux.length < seuil || !positionsOk;
    let motif = "";
    if (!ecritures) motif = "« Autoriser les écritures » n'est pas coché dans les réglages de Bobine";
    else if (nouveaux.length < seuil) motif = p.mode === "nouveau" ? "au moins 2 films cochés" : "aucun film coché";
    else if (!positionsOk) motif = "position entre 1 et 999";

    return h(
      "div",
      { className: "bobine-carte" + (p.sure ? " bobine-sure" : "") },
      h("div", { className: "bobine-carte-tete" },
        h("div", { className: "bobine-titre" }, p.titre),
        h("a", { className: "bobine-lien-gevi", href: p.adresse, target: "_blank", rel: "noopener noreferrer",
          title: "la collection sur TMDB (nouvel onglet)" }, "TMDB ↗"),
        h("div", { className: "bobine-pastilles" },
          p.sure ? pastille("sûr", "ok", "chaque film est le fichier que Whisparr connaît") : pastille("à vérifier", "attention"),
          p.mode === "completer" && p.groupe_existant
            ? h(Link, { to: `/groups/${p.groupe_existant.id}`, className: "bobine-pastille bobine-info" },
                `compléter « ${p.groupe_existant.name} »`)
            : pastille("nouvelle collection", "info"),
          p.studio ? pastille(p.studio.name) : (p.studios && p.studios.length > 1
            ? pastille(`${p.studios.length} studios`, "neutre", p.studios.join(", ")) : null),
          p.manquants.length ? pastille(`${p.manquants.length} film${p.manquants.length > 1 ? "s" : ""} absent${p.manquants.length > 1 ? "s" : ""}`, "neutre") : null)),
      h("table", { className: "bobine-scenes" },
        h("tbody", null,
          p.membres.map((m) => {
            const [libelle, sorte] = m.deja ? ["déjà dans la collection", "ok"] : (LIBELLES_MEMBRE[m.mode] || [m.mode, "neutre"]);
            const parTitre = m.par_titre ? pastille("trouvé par titre : à vérifier", "attention", "Whisparr ne connaît pas ce film ; collection trouvée sur TMDB par son titre et son année") : null;
            const pris = m.deja || ch(m).pris;
            return h("tr", { key: m.tmdb, className: pris ? "" : "bobine-ecartee" },
              h("td", { className: "bobine-case" },
                h("input", { type: "checkbox", checked: pris, disabled: occupe || m.deja,
                  title: m.deja ? "déjà dans la collection" : "mettre ce film dans la collection",
                  onChange: (e) => changer(m, "pris", e.target.checked) })),
              h("td", { className: "bobine-vignette" },
                m.scene
                  ? h("a", { href: adresse(`/scenes/${m.scene.id}`), target: "_blank", rel: "noopener" },
                      h("img", { src: adresse(`/scene/${m.scene.id}/screenshot`), loading: "lazy", alt: "" }))
                  : h("div", { className: "bobine-sans-photo" }, "▦")),
              h("td", { className: "bobine-scene" },
                m.groupe
                  ? h(Link, { to: `/groups/${m.groupe.id}` }, m.titre)
                  : (m.scene ? h("a", { href: adresse(`/scenes/${m.scene.id}`), target: "_blank", rel: "noopener" }, m.titre) : m.titre),
                h("div", { className: "bobine-details" },
                  [m.annee, m.scene && m.scene.studio, m.groupe && m.groupe.name !== m.titre ? `groupe « ${m.groupe.name} »` : null]
                    .filter(Boolean).join(" · ")),
                h("div", { className: "bobine-pastilles" }, pastille(libelle, sorte), parTitre,
                  m.aussi && m.aussi.length ? pastille(`aussi : ${m.aussi.join(", ")}`, "neutre", "même groupe dans Stash") : null)),
              h("td", { className: "bobine-position" },
                m.deja || !nouvelle ? null : h("label", null, "position",
                  h("input", { type: "number", min: 1, max: 999, className: "form-control form-control-sm text-input",
                    value: ch(m).position, disabled: occupe || !ch(m).pris,
                    onChange: (e) => changer(m, "position", e.target.value) }))));
          }))),
      p.manquants.length
        ? h("div", { className: "bobine-absents" },
            "Absents de Stash : " + p.manquants.map((x) => x.titre + (x.annee ? ` (${x.annee})` : "")).join(" · "))
        : null,
      h("div", { className: "bobine-actions" },
        modifie ? h("span", { className: "bobine-note" }, "choix modifié") : null,
        h("button", { className: "btn btn-secondary btn-sm", disabled: occupe, onClick: () => onRefuser(p),
          title: "ne plus proposer cette collection (rien n'est écrit dans Stash)" }, "Refuser"),
        h("button", { className: "btn btn-primary btn-sm", disabled: bloque, title: motif, onClick: creer },
          encours ? "…" : p.mode === "completer" ? "Compléter" : "Créer"))
    );
  }

  function CollectionsIncompletes(props) {
    const { incompletes } = props;
    return (
      incompletes.length
        ? h("section", { className: "bobine-studio" },
            h("div", { className: "bobine-studio-tete" },
              h("span", { className: "bobine-titre" }, "Collections incomplètes"),
              h("span", { className: "bobine-compte" }, `${incompletes.length} dans Stash, des films absents`)),
            incompletes.map((x) => h("div", { key: x.cle, className: "bobine-carte" },
              h("div", { className: "bobine-carte-tete" },
                h(Link, { to: `/groups/${x.groupe.id}`, className: "bobine-titre" }, x.groupe.name),
                h("a", { className: "bobine-lien-gevi", href: x.adresse, target: "_blank", rel: "noopener noreferrer" }, "TMDB ↗"),
                h("div", { className: "bobine-pastilles" },
                  pastille(`${x.presents} présent${x.presents > 1 ? "s" : ""}`, "info"),
                  pastille(`${x.manquants.length} absent${x.manquants.length > 1 ? "s" : ""}`, "attention"))),
              h("div", { className: "bobine-absents" },
                x.manquants.map((m) => m.titre + (m.annee ? ` (${m.annee})` : "")).join(" · ")))))
        : null);
  }

  function Collections(props) {
    const { collections, calcule, ecritures, occupes, travail, onCreer, onRefuser, source } = props;
    const [recherche, setRecherche] = useState("");
    const [suresSeules, setSuresSeules] = useState(false);
    const q = normaliser(recherche.trim());
    const liste = collections.filter((p) => (!suresSeules || p.sure) && (!q || normaliser(
      [p.titre, p.nom_source].concat(p.studios || [], p.membres.map((m) => m.titre)).join(" ")).includes(q)));
    const occupe = Object.values(occupes).some(Boolean) || !!travail;
    if (!collections.length) {
      let texte = "Lancer « Recalculer » pour chercher les collections.";
      if (calcule && source === "non réglé") texte = "Renseigner l'adresse et la clé de Whisparr dans les réglages de Bobine (Réglages › Plugins), puis « Recalculer ».";
      else if (calcule && source === "injoignable") texte = "Whisparr était injoignable au dernier calcul : voir le journal de Stash, puis « Recalculer ».";
      else if (calcule) texte = "Aucune collection à proposer au dernier calcul.";
      return h("div", { className: "bobine-vide" }, texte);
    }
    return h("div", null,
      h("div", { className: "bobine-filtres" },
        h("input", { type: "search", className: "form-control text-input", placeholder: "Chercher une collection, un film, un studio…",
          value: recherche, onChange: (e) => setRecherche(e.target.value) }),
        h("label", { className: "bobine-coche" },
          h("input", { type: "checkbox", checked: suresSeules, onChange: (e) => setSuresSeules(e.target.checked) }),
          " sûres seulement"),
        h("span", { className: "bobine-compte" }, `${liste.length} collection${liste.length > 1 ? "s" : ""}`)),
      liste.map((p) => h(CarteCollection, { key: p.cle, p, ecritures, occupe, encours: !!occupes[p.cle], onCreer, onRefuser })),
      null);
  }

  // ---------------------------------------------------------------------------------------------------------
  // Section d'un studio

  function Studio(props) {
    const { studio, ouvert, basculer, ecritures, occupes, travail, onCreer, onRefuser, onLot } = props;
    const sures = studio.propositions.filter((p) => p.sure);
    return h(
      "section",
      { className: "bobine-studio" },
      h(
        "div",
        { className: "bobine-studio-tete" },
        h("button", { className: "btn btn-link bobine-deplier", onClick: basculer, "aria-expanded": ouvert },
          (ouvert ? "▾ " : "▸ ") + (studio.nom || "(sans studio)")),
        h("span", { className: "bobine-compte" },
          `${studio.propositions.length} film${studio.propositions.length > 1 ? "s" : ""}, ${sures.length} sûr${sures.length > 1 ? "s" : ""}`),
        h("button", {
          className: "btn btn-primary btn-sm",
          disabled: !ecritures || !sures.length || !!travail || Object.values(occupes).some(Boolean),
          title: !ecritures ? "« Autoriser les écritures » n'est pas coché dans les réglages de Bobine"
            : `crée (ou complète) les ${sures.length} propositions sûres de ce studio, dans la file des tâches de Stash`,
          onClick: () => onLot(studio, sures.length),
        }, "Créer les propositions sûres de ce studio")
      ),
      ouvert
        ? studio.propositions.map((p) =>
            h(Carte, { key: p.cle + "+" + (p.cles_reunies || []).join("+"), p, ecritures, encours: !!occupes[p.cle],
              homonymes: props.homonymes(p), onReunir: props.onReunir, onSeparer: props.onSeparer,
              // Une seule écriture à la fois (le journal des créations est un fichier) : tout attend la précédente.
              occupe: Object.values(occupes).some(Boolean) || !!travail, onCreer, onRefuser }))
        : null
    );
  }

  // ---------------------------------------------------------------------------------------------------------
  // Onglet « Incomplets » : groupes de Stash auxquels il manque des scènes (fiche GEVI, ou trous dans les Part N).

  // Recherche d'une scène de Stash pour la lier à une scène manquante (lecture seule : findScenes).
  // Choix de Julien (06/12/2026) : chercher dans le nom OU dans la description, et filtrer par studio (sites compris).
  const REQ_RECHERCHE = "query R($s: SceneFilterType) { findScenes(filter: {per_page: 30, sort: \"title\", direction: ASC},"
    + " scene_filter: $s) { count scenes { id title date details studio { name } files { duration } groups { group { id name } }"
    + " performers { name } } } }";
  const REQ_STUDIOS = "query { findStudios(filter: {per_page: -1, sort: \"name\", direction: ASC}) { studios { id name } } }";
  let studiosEnCache = null;

  async function listeStudios() {
    if (!studiosEnCache) {
      const d = await graphql(REQ_STUDIOS);
      studiosEnCache = (d.findStudios && d.findStudios.studios) || [];
    }
    return studiosEnCache;
  }

  function filtreRecherche(texte, dans, studioId) {
    const s = {};
    const q = texte.trim();
    if (q) s[dans === "description" ? "details" : "title"] = { value: q, modifier: "INCLUDES" };
    if (studioId) s.studios = { value: [String(studioId)], modifier: "INCLUDES", depth: -1 };
    return s;
  }

  // Texte de départ de la recherche (demande de Julien, 06/12/2026) : le nom GEVI sans « Part N », « Scene N »,
  // « Episode N »… (mêmes mots que bobine.py), sauf si le nom n'est fait que de ça.
  const MOTIF_PARTIE_JS = /^(.+?)[\s:,\-–—(]*\b(?:part|pt\.?|partie|chapter|chapitre|episode|ep\.?)\s*(?:\d+|[IVX]+)\b\)?.*$/i;
  const MOTIF_SCENE_JS = /^(.+?)[\s:,\-–—(]*\b(?:scene|scène|sc\.?)\s*\d+(?:-\d+)?\b.*$/i;

  function texteDeRecherche(nom) {
    const brut = String(nom || "").trim();
    let base = brut;
    for (const motif of [MOTIF_PARTIE_JS, MOTIF_SCENE_JS]) {
      const m = base.match(motif);
      if (m) base = m[1];
    }
    base = base.replace(/[\s:,\-–—(]+$/, "").trim();
    return base.length >= 2 ? base : brut;
  }

  function Lier(props) {
    const { groupe, manquante, ecritures, onLier, onFermer } = props;
    const [texte, setTexte] = useState(texteDeRecherche(manquante.nom));
    const [dans, setDans] = useState("nom");                 // « nom » ou « description »
    const [studios, setStudios] = useState([]);
    const [studioTexte, setStudioTexte] = useState("");
    const [resultats, setResultats] = useState(null);
    const [total, setTotal] = useState(0);
    const [erreur, setErreur] = useState("");
    const [envoi, setEnvoi] = useState(false);

    useEffect(() => {
      listeStudios().then(setStudios).catch(() => setStudios([]));
    }, []);

    const studio = studios.find((x) => normaliser(x.name) === normaliser(studioTexte.trim()));

    useEffect(() => {
      let fini = false;
      const q = texte.trim();
      if (q.length < 2 && !studio) { setResultats([]); setTotal(0); return undefined; }
      const minuterie = setTimeout(async () => {
        try {
          const d = await graphql(REQ_RECHERCHE, { s: filtreRecherche(q.length >= 2 ? q : "", dans, studio && studio.id) });
          if (!fini) {
            setResultats((d.findScenes && d.findScenes.scenes) || []);
            setTotal((d.findScenes && d.findScenes.count) || 0);
            setErreur("");
          }
        } catch (e) {
          if (!fini) setErreur(e.message);
        }
      }, 400);
      return () => { fini = true; clearTimeout(minuterie); };
    }, [texte, dans, studio && studio.id]);

    async function choisir(s) {
      if (!window.confirm(`Lier « ${s.title || "scène " + s.id} » à la scène ${manquante.numero} de « ${groupe.name} » ?\n`
        + "Elle entre dans le groupe à cette position ; l'adresse GEVI de l'épisode s'ajoute à ses adresses ; sa date est remplie si elle est vide.")) return;
      setEnvoi(true);
      const ok = await onLier(groupe, manquante, s);
      if (!ok) setEnvoi(false);
    }

    return h("div", { className: "bobine-lier" },
      h("div", { className: "bobine-filtres" },
        h("input", { type: "search", className: "form-control text-input", autoFocus: true, value: texte,
          placeholder: dans === "description" ? "Mots de la description…" : "Nom de la scène dans Stash…",
          onChange: (e) => setTexte(e.target.value) }),
        h("div", { className: "btn-group btn-group-sm", role: "group", "aria-label": "chercher dans" },
          ["nom", "description"].map((x) =>
            h("button", { key: x, type: "button", className: "btn " + (dans === x ? "btn-primary" : "btn-secondary"),
              onClick: () => setDans(x), "aria-pressed": dans === x }, x === "nom" ? "Nom" : "Description"))),
        h("input", { type: "search", className: "form-control text-input bobine-studio-filtre", list: "bobine-studios",
          placeholder: "Studio (tous)", value: studioTexte, onChange: (e) => setStudioTexte(e.target.value),
          title: "un studio inclut ses sites" }),
        h("datalist", { id: "bobine-studios" }, studios.map((x) => h("option", { key: x.id, value: x.name }))),
        groupe.studio
          ? h("button", { className: "btn btn-link btn-sm", onClick: () => setStudioTexte(groupe.studio) },
              `studio du groupe`)
          : null,
        h("button", { className: "btn btn-link btn-sm", onClick: onFermer }, "Fermer")),
      studioTexte.trim() && !studio
        ? h("div", { className: "bobine-details" }, "Studio inconnu : choisir dans la liste.") : null,
      erreur ? h("div", { className: "bobine-message bobine-erreur" }, erreur) : null,
      resultats === null ? h("div", { className: "bobine-details" }, "Recherche…")
        : !resultats.length ? h("div", { className: "bobine-details" }, "Aucune scène trouvée : raccourcir ou changer le texte, ou le studio.")
        : h(React.Fragment, null,
          total > resultats.length
            ? h("div", { className: "bobine-details" }, `${resultats.length} premières sur ${total} : préciser la recherche.`) : null,
          h("table", { className: "bobine-scenes" }, h("tbody", null, resultats.map((s) => {
            const dejaDedans = (s.groups || []).some((g) => g.group && String(g.group.id) === String(groupe.id));
            const duree_ = s.files && s.files[0] ? duree(s.files[0].duration) : "";
            return h("tr", { key: s.id, className: dejaDedans ? "bobine-ecartee" : "" },
              h("td", { className: "bobine-vignette" },
                h("a", { href: adresse(`/scenes/${s.id}`), target: "_blank", rel: "noopener" },
                  h("img", { src: adresse(`/scene/${s.id}/screenshot`), loading: "lazy", alt: "" }))),
              h("td", { className: "bobine-scene" },
                h("a", { href: adresse(`/scenes/${s.id}`), target: "_blank", rel: "noopener" }, s.title || `scène ${s.id}`),
                h("div", { className: "bobine-details" },
                  [duree_, s.date, s.studio && s.studio.name,
                   s.groups && s.groups.length ? "groupes : " + s.groups.map((g) => g.group && g.group.name).filter(Boolean).join(", ") : null]
                    .filter(Boolean).join(" · ")),
                s.performers && s.performers.length
                  ? h("div", { className: "bobine-details bobine-acteurs" },
                      s.performers.map((pf, i) => {
                        // Acteur aussi crédité sur la page GEVI de la scène manquante : mis en avant.
                        const commun = (manquante.acteurs || []).some((a) => normaliser(a) === normaliser(pf.name));
                        return h(React.Fragment, { key: i }, i ? ", " : "",
                          h("span", { className: commun ? "bobine-acteur-commun" : "",
                            title: commun ? "aussi crédité sur GEVI pour cette scène" : "" }, pf.name));
                      }))
                  : null,
                dans === "description" && s.details
                  ? h("div", { className: "bobine-details bobine-extrait" }, s.details.slice(0, 220) + (s.details.length > 220 ? "…" : ""))
                  : null),
              h("td", { className: "bobine-position" },
                h("button", { className: "btn btn-primary btn-sm", disabled: !ecritures || envoi || dejaDedans,
                  title: dejaDedans ? "déjà dans ce groupe" : ecritures ? "lier cette scène" : "« Autoriser les écritures » n'est pas coché",
                  onClick: () => choisir(s) }, envoi ? "…" : "Lier")));
          })))));
  }

  function Incomplets(props) {
    const { incomplets, calcule, ecritures, onLier } = props;
    const [recherche, setRecherche] = useState("");
    const [ouvert, setOuvert] = useState(null);           // « groupe|numéro » de la scène en cours de liaison
    const q = normaliser(recherche.trim());
    const liste = q
      ? incomplets.filter((g) => normaliser([g.groupe.name, g.groupe.studio].concat(
          g.manquantes.map((m) => [m.nom, m.studio].concat(m.acteurs).join(" "))).join(" ")).includes(q))
      : incomplets;
    if (!incomplets.length) {
      return h("div", { className: "bobine-vide" },
        calcule ? "Aucun groupe incomplet au dernier calcul (ou calcul fait avant Bobine 0.8.0 : « Recalculer »)."
          : "Lancer « Recalculer » pour chercher les groupes incomplets.");
    }
    const manquantes = incomplets.reduce((n, g) => n + g.manquantes.length, 0);
    return h(
      "div",
      null,
      h("div", { className: "bobine-filtres" },
        h("input", { type: "search", className: "form-control text-input", placeholder: "Chercher un groupe, une scène, un acteur…",
          value: recherche, onChange: (e) => setRecherche(e.target.value) }),
        h("span", { className: "bobine-compte" }, `${incomplets.length} groupes, ${manquantes} scènes manquantes`)),
      liste.map((g) =>
        h("div", { key: g.groupe.id, className: "bobine-carte" },
          h("div", { className: "bobine-carte-tete" },
            h(Link, { to: `/groups/${g.groupe.id}`, className: "bobine-titre" }, g.groupe.name),
            g.adresse_gevi
              ? h("a", { className: "bobine-lien-gevi", href: g.adresse_gevi, target: "_blank", rel: "noopener noreferrer",
                  title: "fiche GEVI du film (nouvel onglet)" }, "GEVI ↗")
              : null,
            h("div", { className: "bobine-pastilles" },
              g.groupe.studio ? pastille(g.groupe.studio) : null,
              pastille(g.total ? `${g.presentes} scène${g.presentes > 1 ? "s" : ""} sur ${g.total}` : `${g.presentes} scènes`, "info"),
              pastille(`${g.manquantes.length} manquante${g.manquantes.length > 1 ? "s" : ""}`, "attention"))),
          h("table", { className: "bobine-scenes" },
            h("tbody", null, g.manquantes.map((m) => h(React.Fragment, { key: m.numero },
              h("tr", null,
                h("td", { className: "bobine-vignette" },
                  m.image
                    ? h("a", { href: m.adresse || m.image, target: "_blank", rel: "noopener noreferrer" },
                        h("img", { src: m.image, loading: "lazy", alt: "", referrerPolicy: "no-referrer" }))
                    : h("div", { className: "bobine-sans-photo" }, "?")),
                h("td", { className: "bobine-scene" },
                  m.adresse
                    ? h("a", { href: m.adresse, target: "_blank", rel: "noopener noreferrer" }, m.nom)
                    : h("span", null, m.nom),
                  h("div", { className: "bobine-details" },
                    [m.studio, m.date, m.acteurs && m.acteurs.length ? m.acteurs.join(", ") : null].filter(Boolean).join(" · ")),
                  h("div", { className: "bobine-pastilles" },
                    m.source === "numeros" ? pastille("nom supposé", "neutre", "trou dans les numéros Part N du groupe") : pastille("GEVI"),
                    (m.scenes_stash || (m.scene_stash ? [m.scene_stash] : [])).map((id, i, tout) =>
                      h("a", { key: id, className: "bobine-pastille bobine-ok", href: adresse(`/scenes/${id}`),
                        target: "_blank", rel: "noopener",
                        title: "cette scène est dans Stash mais pas dans le groupe : proposée en « Compléter » dans Propositions" },
                        tout.length > 1 ? `dans Stash (${i + 1}) ↗` : "dans Stash ↗")))),
                h("td", { className: "bobine-position" },
                  h("label", null, "position", h("span", { className: "bobine-numero" }, m.numero)),
                  h("button", { className: "btn btn-secondary btn-sm bobine-bouton-lier",
                    title: "lier cette scène à une scène de Stash non reconnue",
                    onClick: () => setOuvert(ouvert === `${g.groupe.id}|${m.numero}` ? null : `${g.groupe.id}|${m.numero}`) },
                    "Lier…"))),
              ouvert === `${g.groupe.id}|${m.numero}`
                ? h("tr", null, h("td", { colSpan: 3 },
                    h(Lier, { groupe: g.groupe, manquante: m, ecritures,
                      onFermer: () => setOuvert(null),
                      onLier: async (gr, mq, s) => { const ok = await onLier(gr, mq, s); if (ok) setOuvert(null); return ok; } })))
                : null)))))));
  }

  // ---------------------------------------------------------------------------------------------------------
  // Page

  function Page() {
    const [donnees, setDonnees] = useState(null);
    const [erreur, setErreur] = useState("");
    const [message, setMessage] = useState(null);
    const [onglet, setOnglet] = useState("propositions");
    const [recherche, setRecherche] = useState("");
    const [suresSeules, setSuresSeules] = useState(false);
    const [ouverts, setOuverts] = useState({});
    const [occupes, setOccupes] = useState({});
    const [travail, setTravail] = useState(null);
    const vivant = useRef(true);

    const dire = useCallback((texte, sorte) => setMessage({ texte, sorte: sorte || "ok", t: Date.now() }), []);

    const charger = useCallback(async () => {
      try {
        const d = await operation({ mode: "lire" });
        if (vivant.current) {
          setDonnees(d);
          setErreur("");
        }
      } catch (e) {
        if (vivant.current) setErreur(e.message);
      }
    }, []);

    useEffect(() => {
      vivant.current = true;
      charger();
      return () => {
        vivant.current = false;
      };
    }, [charger]);

    // Suivi d'une tâche de fond (calcul ou lot) jusqu'à la fin.
    useEffect(() => {
      if (!travail) return undefined;
      let fini = false;
      const tour = async () => {
        try {
          const j = await etatTravail(travail.id);
          if (!vivant.current || fini) return;
          if (!j || ["FINISHED", "CANCELLED", "FAILED"].includes(j.status)) {
            fini = true;
            setTravail(null);
            if (j && j.status === "FAILED") dire(`${travail.libelle} : échec${j.error ? " — " + j.error : ""}`, "erreur");
            else if (j && j.status === "CANCELLED") dire(`${travail.libelle} : annulé`, "attention");
            else dire(`${travail.libelle} : terminé (détail dans le journal de Stash)`);
            charger();
            return;
          }
          setTravail((t) => (t ? Object.assign({}, t, { progression: j.progress }) : t));
        } catch (e) {
          /* nouvel essai au tour suivant */
        }
      };
      const minuterie = setInterval(tour, 2500);
      tour();
      return () => {
        fini = true;
        clearInterval(minuterie);
      };
    }, [travail && travail.id, charger, dire]);

    const propositions = (donnees && donnees.propositions) || [];
    const ecritures = !!(donnees && donnees.ecritures);

    // Réunions à la main : clé de la carte gardée → clés des propositions réunies avec elle (même titre).
    const [reunions, setReunions] = useState({});
    const parCle = useMemo(() => new Map(propositions.map((p) => [p.cle, p])), [propositions]);
    const titreDe = (cle) => cle.slice(cle.indexOf("|") + 1);

    const reunie = useCallback((p) => {
      const autres = (reunions[p.cle] || []).map((c) => parCle.get(c)).filter(Boolean);
      if (!autres.length) return p;
      const toutes = [p].concat(autres);
      const garde = toutes.slice().sort((a, b) => b.scenes.length - a.scenes.length)[0];
      const vues = new Set();
      const scenes = [];
      toutes.forEach((x) => x.scenes.forEach((sc) => {
        if (!vues.has(sc.id)) { vues.add(sc.id); scenes.push(sc); }
      }));
      scenes.sort((a, b) => a.position - b.position || Number(a.id) - Number(b.id));
      return Object.assign({}, p, {
        scenes, sure: false, reunis: autres,
        adresse_gevi: toutes.map((x) => x.adresse_gevi).find(Boolean) || null, cles_reunies: autres.map((x) => x.cle),
        studio_groupe: garde.studio.name || "(sans studio)",
        indices: Array.from(new Set([].concat(...toutes.map((x) => x.indices), ["studios_reunis"]))),
      });
    }, [reunions, parCle]);

    const cachees = useMemo(() => new Set([].concat(...Object.values(reunions))), [reunions]);

    const homonymes = useCallback((p) => {
      if (cachees.has(p.cle)) return [];
      const deja = new Set(reunions[p.cle] || []);
      return propositions.filter((x) => x.cle !== p.cle && !deja.has(x.cle) && !cachees.has(x.cle)
        && !reunions[x.cle] && titreDe(x.cle) === titreDe(p.cle));
    }, [propositions, reunions, cachees]);

    function reunir(p, x) {
      setReunions((r) => Object.assign({}, r, { [p.cle]: (r[p.cle] || []).concat([x.cle]) }));
    }

    function separer(p) {
      setReunions((r) => { const n = Object.assign({}, r); delete n[p.cle]; return n; });
    }

    const studios = useMemo(() => {
      const q = normaliser(recherche.trim());
      const par = new Map();
      propositions.forEach((brute) => {
        if (cachees.has(brute.cle)) return;
        const p = reunie(brute);
        if (suresSeules && !p.sure) return;
        if (q) {
          const texte = normaliser([p.titre, p.studio.name].concat(p.scenes.map((s) => s.titre)).join(" "));
          if (!texte.includes(q)) return;
        }
        const id = String(p.studio.id);
        if (!par.has(id)) par.set(id, { id, nom: p.studio.name, propositions: [] });
        par.get(id).propositions.push(p);
      });
      return Array.from(par.values()).sort((a, b) => (a.nom || "").localeCompare(b.nom || "", "fr"));
    }, [propositions, recherche, suresSeules, cachees, reunie]);

    async function creer(p, scenes, sorte) {
      setOccupes((o) => Object.assign({}, o, { [p.cle]: true }));
      try {
        const args = { mode: "creer", cle: p.cle };
        if (sorte) args.sorte = sorte;
        if (scenes) args.scenes = JSON.stringify(scenes);
        if (p.cles_reunies) args.avec = JSON.stringify(p.cles_reunies);
        const r = await operation(args);
        if (p.cles_reunies) separer(p);
        dire(r && r.message ? r.message : `« ${p.titre} » fait`);
        await charger();
      } catch (e) {
        dire(`« ${p.titre} » : ${e.message}`, "erreur");
      } finally {
        if (vivant.current) setOccupes((o) => Object.assign({}, o, { [p.cle]: false }));
      }
    }

    async function creerCollection(p, membres) {
      setOccupes((o) => Object.assign({}, o, { [p.cle]: true }));
      try {
        const args = { mode: "creer_collection", cle: p.cle };
        if (membres) args.membres = JSON.stringify(membres);
        const r = await operation(args);
        dire(r && r.message ? r.message : `« ${p.titre} » fait`);
        await charger();
      } catch (e) {
        dire(`« ${p.titre} » : ${e.message}`, "erreur");
      } finally {
        if (vivant.current) setOccupes((o) => Object.assign({}, o, { [p.cle]: false }));
      }
    }

    async function refuser(p) {
      setOccupes((o) => Object.assign({}, o, { [p.cle]: true }));
      try {
        const r = await operation({ mode: "refuser", cle: p.cle });
        dire(r.message);
        await charger();
      } catch (e) {
        dire(e.message, "erreur");
      } finally {
        if (vivant.current) setOccupes((o) => Object.assign({}, o, { [p.cle]: false }));
      }
    }

    async function lier(groupe, manquante, s) {
      try {
        const r = await operation({ mode: "lier", groupe_id: groupe.id, numero: manquante.numero, scene_id: s.id });
        dire(r.message);
        await charger();
        return true;
      } catch (e) {
        dire(e.message, "erreur");
        return false;
      }
    }

    async function nePlusRefuser(r) {
      try {
        const s = await operation({ mode: "ne_plus_refuser", cle: r.cle });
        dire(s.message);
        await charger();
      } catch (e) {
        dire(e.message, "erreur");
      }
    }

    async function basculerSorte(c) {
      const cle = `sorte|${c.numero}`;
      setOccupes((o) => Object.assign({}, o, { [cle]: true }));
      try {
        const r = await operation({ mode: "basculer_sorte", groupe_id: c.groupe_id });
        dire(r && r.message ? r.message : "fait");
      } catch (e) {
        dire(`« ${c.nom} » : ${e.message}`, "erreur");
      } finally {
        if (vivant.current) setOccupes((o) => Object.assign({}, o, { [cle]: false }));
      }
    }

    async function annuler(c) {
      const collection = c.type === "collection";
      const quoi = collection
        ? (c.cree ? `supprimer la collection « ${c.nom} » (et les groupes de film créés pour elle)`
          : `retirer les ${c.sous_groupes_ajoutes.length} films ajoutés à la collection « ${c.nom} »`)
        : (c.cree ? `supprimer le groupe « ${c.nom} »` : `retirer les ${c.scenes_ajoutees.length} scènes ajoutées à « ${c.nom} »`);
      if (!window.confirm(`Bobine va ${quoi}. Continuer ?`)) return;
      try {
        const s = await operation({ mode: "annuler", numero: c.numero });
        dire(s.message);
        await charger();
      } catch (e) {
        dire(e.message, "erreur");
      }
    }

    async function lot(studio, nombre) {
      if (!window.confirm(`Créer (ou compléter) ${nombre} films de « ${studio.nom} » ? La base de Stash est sauvegardée avant la première écriture du calcul.`)) return;
      try {
        // Les propositions réunies à la main (pas encore créées) restent hors du lot.
        const sauf = [].concat(...Object.keys(reunions).map((c) => [c].concat(reunions[c])));
        const args = { mode: "creer_lot", studio: studio.id };
        if (sauf.length) args.sauf = JSON.stringify(sauf);
        const id = await tache(null, args, `Bobine : lot « ${studio.nom} »`);
        setTravail({ id, libelle: `Lot « ${studio.nom} »`, progression: 0 });
      } catch (e) {
        dire(e.message, "erreur");
      }
    }

    async function completerFiches(n) {
      if (!window.confirm(`Compléter la fiche de ${n} groupes : réalisateur, résumé, adresses, tags des scènes, pochettes (GEVI, sinon IAFD) ? Seuls les champs vides sont remplis, rien n'est remplacé.`)) return;
      try {
        const id = await tache(null, { mode: "fiches" }, "Bobine : fiches des groupes");
        setTravail({ id, libelle: "Fiches", progression: 0 });
      } catch (e) {
        dire(e.message, "erreur");
      }
    }

    async function recalculer() {
      try {
        const id = await tache(TACHE_CALCUL);
        setTravail({ id, libelle: "Calcul", progression: 0 });
      } catch (e) {
        dire(e.message, "erreur");
      }
    }

    // --- rendu --------------------------------------------------------------------------------------------

    const resume = donnees && donnees.resume;
    const refusees = (donnees && donnees.refusees) || [];
    const creations = (donnees && donnees.creations) || [];
    const incomplets = (donnees && donnees.incomplets) || [];
    const collections = (donnees && donnees.collections) || [];
    const collectionsIncompletes = (donnees && donnees.collections_incompletes) || [];
    const sources = (resume && resume.collections) || {};
    const sures = propositions.filter((p) => p.sure).length;
    const tousOuverts = !!recherche.trim() || studios.length <= 3;

    const entete = h(
      "div",
      { className: "bobine-entete" },
      h("h2", null, h(IconeBobine), " Regroupements"),
      h(
        "div",
        { className: "bobine-etat" },
        resume
          ? h("span", null, `Calcul du ${date(resume.date)} (Bobine ${resume.version_plugin}) : ${propositions.length} films à traiter, ${sures} sûrs`)
          : h("span", null, "Aucun calcul pour l'instant."),
        ecritures
          ? pastille("écritures autorisées", "ok")
          : h(Link, { to: "/settings?tab=plugins", className: "bobine-pastille bobine-attention",
              title: "Réglages › Plugins › Bobine" }, "écritures désactivées : cocher « Autoriser les écritures »"),
        h("button", { className: "btn btn-secondary btn-sm", disabled: !!travail, onClick: recalculer,
          title: "relit toutes les scènes (aucune écriture dans Stash)" },
          travail && travail.libelle === "Calcul" ? `Calcul… ${Math.round((travail.progression || 0) * 100)} %` : "Recalculer"),
        donnees && donnees.a_completer
          ? h("button", { className: "btn btn-secondary btn-sm", disabled: !!travail || !ecritures,
              title: ecritures ? "réalisateur, résumé, adresses, tags des scènes et pochettes (GEVI, sinon IAFD) ; seulement les champs vides"
                : "« Autoriser les écritures » n'est pas coché",
              onClick: () => completerFiches(donnees.a_completer) },
              `Compléter les fiches des groupes (${donnees.a_completer})`)
          : null
      ),
      travail
        ? h("div", { className: "bobine-travail" },
            h("div", { className: "progress" },
              h("div", { className: "progress-bar", style: { width: `${Math.round((travail.progression || 0) * 100)}%` } })),
            h("span", null, `${travail.libelle} en cours…`))
        : null,
      message
        ? h("div", { className: `bobine-message bobine-${message.sorte}`, key: message.t },
            message.texte, h("button", { className: "btn btn-link btn-sm", onClick: () => setMessage(null) }, "×"))
        : null,
      erreur ? h("div", { className: "bobine-message bobine-erreur" }, `Lecture impossible : ${erreur}`) : null
    );

    const onglets = h(
      "ul",
      { className: "nav nav-tabs bobine-onglets" },
      [
        ["propositions", `Propositions (${propositions.length})`],
        ["collections", `Collections (${collections.length})`],
        ["refusees", `Refusées (${refusees.length})`],
        ["incomplets", `Incomplets (${incomplets.length + collectionsIncompletes.length})`],
        ["creees", `Créées par Bobine (${creations.filter((c) => !c.annulee).length})`],
      ].map(([cle, libelle]) =>
        h("li", { className: "nav-item", key: cle },
          h("a", { href: "#", className: "nav-link" + (onglet === cle ? " active" : ""),
            onClick: (e) => { e.preventDefault(); setOnglet(cle); } }, libelle)))
    );

    let corps = null;
    if (!donnees && !erreur) {
      corps = h("div", { className: "bobine-vide" }, "Chargement…");
    } else if (onglet === "propositions") {
      corps = h(
        "div",
        null,
        h(
          "div",
          { className: "bobine-filtres" },
          h("input", { type: "search", className: "form-control text-input", placeholder: "Chercher un film, un studio, une scène…",
            value: recherche, onChange: (e) => setRecherche(e.target.value) }),
          h("label", { className: "bobine-coche" },
            h("input", { type: "checkbox", checked: suresSeules, onChange: (e) => setSuresSeules(e.target.checked) }),
            " sûres seulement"),
          h("button", { className: "btn btn-link btn-sm", onClick: () => {
            const tout = {};
            const fermer = studios.every((s) => ouverts[s.id]);
            studios.forEach((s) => { tout[s.id] = !fermer; });
            setOuverts(tout);
          } }, "Tout déplier / replier")
        ),
        resume && resume.sous_le_seuil
          ? h("div", { className: "bobine-message bobine-attention" },
              `Moins de ${resume.seuil_abandon} films proposés au dernier calcul.`)
          : null,
        studios.length
          ? studios.map((s) =>
              h(Studio, {
                key: s.id, studio: s, ecritures, occupes, travail,
                ouvert: tousOuverts || !!ouverts[s.id],
                basculer: () => setOuverts((o) => Object.assign({}, o, { [s.id]: !o[s.id] })),
                onCreer: creer, onRefuser: refuser, onLot: lot,
                homonymes, onReunir: reunir, onSeparer: separer,
              }))
          : h("div", { className: "bobine-vide" }, resume ? "Rien à proposer." : "Lancer « Recalculer » pour chercher les films.")
      );
    } else if (onglet === "collections") {
      corps = h(Collections, { collections, calcule: !!resume, ecritures, occupes,
        travail, onCreer: creerCollection, onRefuser: refuser, source: sources.source });
    } else if (onglet === "incomplets") {
      // Films absents des collections déjà dans Stash : dans Incomplets, choix de Julien (20/12/2026).
      corps = h("div", null, h(Incomplets, { incomplets, calcule: !!resume, ecritures, onLier: lier }),
        h(CollectionsIncompletes, { incompletes: collectionsIncompletes }));
    } else if (onglet === "refusees") {
      corps = refusees.length
        ? h("table", { className: "table table-sm bobine-liste" },
            h("thead", null, h("tr", null, h("th", null, "Film ou collection"), h("th", null, "Studio"), h("th", null, "Refusé le"), h("th", null, ""), h("th", null, ""))),
            h("tbody", null, refusees.map((r) =>
              h("tr", { key: r.cle },
                h("td", null, r.titre, r.type === "collection" ? h("span", null, " ", pastille("collection", "info")) : null),
                h("td", null, r.studio), h("td", null, date(r.date)),
                h("td", null, r.encore_proposee ? "" : pastille("plus dans le calcul", "neutre")),
                h("td", { className: "text-right" },
                  h("button", { className: "btn btn-secondary btn-sm", onClick: () => nePlusRefuser(r) }, "Ne plus refuser"))))))
        : h("div", { className: "bobine-vide" }, "Aucun film refusé.");
    } else {
      corps = creations.length
        ? h("table", { className: "table table-sm bobine-liste" },
            h("thead", null, h("tr", null, h("th", null, "N°"), h("th", null, "Groupe"), h("th", null, "Studio"),
              h("th", null, "Quoi"), h("th", null, "Le"), h("th", null, ""))),
            h("tbody", null, creations.map((c) =>
              h("tr", { key: c.numero, className: c.annulee ? "bobine-ecartee" : "" },
                h("td", null, c.numero),
                h("td", null, c.annulee ? c.nom : h(Link, { to: `/groups/${c.groupe_id}` }, c.nom)),
                h("td", null, c.studio || ""),
                h("td", null, (c.type === "collection"
                  ? `collection ${c.cree ? "créée" : "complétée"}, ${c.sous_groupes_ajoutes.length} film${c.sous_groupes_ajoutes.length > 1 ? "s" : ""}`
                  : `${c.cree ? "créé" : "complété"}, ${c.scenes_ajoutees.length} scène${c.scenes_ajoutees.length > 1 ? "s" : ""}`)
                  + (c.origine ? ` (${c.origine})` : "")),
                h("td", null, date(c.date)),
                h("td", { className: "text-right" },
                  c.annulee
                    ? pastille(`annulé le ${date(c.annulee)}`, "neutre")
                    : h("span", { className: "bobine-boutons" },
                        c.type !== "collection" && c.groupe_id
                          ? h("button", { className: "btn btn-secondary btn-sm", disabled: !ecritures || !!travail || !!occupes[`sorte|${c.numero}`],
                              title: "collection Plex « Film: … » ou « Scènes: … » : cliquer pour passer de l'un à l'autre",
                              onClick: () => basculerSorte(c) }, "Film ⇄ Scènes")
                          : null,
                        h("button", { className: "btn btn-secondary btn-sm", disabled: !ecritures,
                          title: ecritures ? "défait cette création si personne n'y a touché" : "« Autoriser les écritures » n'est pas coché",
                          onClick: () => annuler(c) }, "Annuler")))))))
        : h("div", { className: "bobine-vide" }, "Bobine n'a encore rien créé.");
    }

    return h("div", { className: "bobine-page container-fluid" }, entete, onglets, corps);
  }

  // ---------------------------------------------------------------------------------------------------------
  // Route et bouton dans la barre de Stash

  window.__bobine = { texteDeRecherche, filtreRecherche };                // pour les tests

  PluginApi.register.route(ROUTE, Page);

  PluginApi.patch.before("MainNavBar.UtilityItems", function (props) {
    return [
      {
        children: h(
          React.Fragment,
          null,
          props.children,
          h(NavLink, { className: "nav-utility", exact: true, to: ROUTE },
            h("button", { className: "btn minimal d-flex align-items-center h-100 btn-primary", title: "Bobine : regroupements" },
              h(IconeBobine)))
        ),
      },
    ];
  });
})();
