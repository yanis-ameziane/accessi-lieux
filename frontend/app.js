const app = document.querySelector("#app")
const API_URL = "http://127.0.0.1:5000"

const profiles = [
  {
    id: "moteur",
    name: "Moteur",
    icon: "fa-wheelchair",
    description: "Rampe, ascenseur, largeur des portes…",
  },
  {
    id: "visuel",
    name: "Visuel",
    icon: "fa-eye",
    description: "Contraste, braille, bandes de guidage…",
  },
  {
    id: "auditif",
    name: "Auditif",
    icon: "fa-ear-deaf",
    description: "Boucle magnétique, sous-titrage…",
  },
  {
    id: "cognitif",
    name: "Cognitif",
    icon: "fa-face-smile",
    description: "Signalétique simple, espace calme…",
  },
]

const localPlaces = [
  {
    id_lieu: 1,
    nom: "Musée du Louvre",
    categorie: "Musée",
    adresse: "Rue de Rivoli",
    ville: "Paris",
    code_postal: "75001",
    description: "Grand musée avec parcours adaptés.",
    distance: "650 m",
    niveau: "Accessible",
    verification: "12 juin 2025",
    source: "Base HAL",
  },
  {
    id_lieu: 2,
    nom: "Le Bistrot Accessible",
    categorie: "Restaurant",
    adresse: "12 rue de la Paix",
    ville: "Paris",
    code_postal: "75002",
    description: "Restaurant de plain-pied.",
    distance: "900 m",
    niveau: "Accessible",
    verification: "28 mai 2025",
    source: "Base HAL",
  },
  {
    id_lieu: 3,
    nom: "Gare de Lyon",
    categorie: "Transport",
    adresse: "Place Louis-Armand",
    ville: "Paris",
    code_postal: "75012",
    description: "Ascenseurs et signalétique adaptée.",
    distance: "1,8 km",
    niveau: "Partiel",
    verification: "3 avril 2025",
    source: "Base HAL",
  },
  {
    id_lieu: 4,
    nom: "Cinéma Les Écrans",
    categorie: "Loisirs",
    adresse: "5 avenue Foch",
    ville: "Lyon",
    code_postal: "69006",
    description: "Cinéma avec boucle magnétique.",
    distance: "2,4 km",
    niveau: "Partiel",
    verification: "17 janvier 2025",
    source: "Base HAL",
  },
]

const criteriaByPlace = {
  1: [
    {
      handicap: "Auditif",
      label: "Boucle magnétique",
      precision: "À l’accueil",
      level: "Accessible",
    },
    {
      handicap: "Moteur",
      label: "Ascenseur",
      precision: "Disponible",
      level: "Accessible",
    },
    {
      handicap: "Moteur",
      label: "Rampe d’accès",
      precision: "Entrée principale",
      level: "Accessible",
    },
    {
      handicap: "Moteur",
      label: "Toilettes adaptées",
      precision: "Disponible",
      level: "Accessible",
    },
    {
      handicap: "Visuel",
      label: "Signalétique en braille",
      precision: "Disponible",
      level: "Accessible",
    },
  ],

  2: [
    {
      handicap: "Moteur",
      label: "Rampe d’accès",
      precision: "Entrée de plain-pied",
      level: "Accessible",
    },
    {
      handicap: "Moteur",
      label: "Toilettes adaptées",
      precision: "Disponible",
      level: "Accessible",
    },
  ],

  3: [
    {
      handicap: "Cognitif",
      label: "Pictogrammes / FALC",
      precision: "Disponible",
      level: "Accessible",
    },
    {
      handicap: "Moteur",
      label: "Ascenseur",
      precision: "Tous les quais",
      level: "Accessible",
    },
    {
      handicap: "Visuel",
      label: "Bandes podotactiles",
      precision: "Disponible",
      level: "Accessible",
    },
  ],

  4: [
    {
      handicap: "Auditif",
      label: "Accueil en langue des signes",
      precision: "Sur réservation",
      level: "Accessible",
    },
    {
      handicap: "Auditif",
      label: "Boucle magnétique",
      precision: "Salles 1 et 2",
      level: "Accessible",
    },
    {
      handicap: "Moteur",
      label: "Place de parking PMR",
      precision: "2 places devant le cinéma",
      level: "Accessible",
    },
    {
      handicap: "Moteur",
      label: "Rampe d’accès",
      precision: "Disponible",
      level: "Accessible",
    },
  ],
}

const state = {
  selectedProfile: "moteur",
  aroundMe: false,
  places: [],
  selectedFilters: new Set([
    "Entrée de plain-pied",
    "Rampe d’accès",
  ]),
  sort: "pertinence",
  mapZoom: 1,
}

const DEFAULT_SETTINGS = {
  textSize: 100,
  highContrast: false,
  darkMode: false,
  adaptedFont: false,
}

function getRoute() {
  const hash = window.location.hash.slice(1) || "/"

  const [path, queryString = ""] = hash.split("?")

  return {
    path,
    params: new URLSearchParams(queryString),
    segments: path.split("/").filter(Boolean),
  }
}

function navigate(path) {
  window.location.hash = path
}

function escapeHtml(value = "") {
  const element = document.createElement("div")
  element.textContent = String(value ?? "")
  return element.innerHTML
}

function createStatus(level = "Non renseigné") {
  const className = level
    .toLowerCase()
    .replaceAll(" ", "-")
    .replaceAll("é", "e")

  let icon = "fa-circle-info"

  if (level === "Accessible") {
    icon = "fa-check"
  }

  if (level === "Non accessible") {
    icon = "fa-xmark"
  }

  return `
    <span class="status status-${className}">
      <i
        class="fa-solid ${icon}"
        aria-hidden="true"
      ></i>

      ${escapeHtml(level)}
    </span>
  `
}

function getAccessibilitySettings() {
  try {
    const savedSettings = localStorage.getItem(
      "hal-accessibility-settings",
    )

    if (!savedSettings) {
      return { ...DEFAULT_SETTINGS }
    }

    return {
      ...DEFAULT_SETTINGS,
      ...JSON.parse(savedSettings),
    }
  } catch (error) {
    console.error(
      "Impossible de lire les réglages :",
      error,
    )

    return { ...DEFAULT_SETTINGS }
  }
}

function saveAccessibilitySettings(settings) {
  localStorage.setItem(
    "hal-accessibility-settings",
    JSON.stringify(settings),
  )

  applyAccessibilitySettings(settings)
}

function applyAccessibilitySettings(settings) {
  document.documentElement.dataset.textSize =
    String(settings.textSize)

  document.documentElement.classList.toggle(
    "high-contrast",
    settings.highContrast,
  )

  document.documentElement.classList.toggle(
    "dark-mode",
    settings.darkMode,
  )

  document.documentElement.classList.toggle(
    "adapted-font",
    settings.adaptedFont,
  )
}

function updateAccessibilitySetting(name, value) {
  const settings = getAccessibilitySettings()

  settings[name] = value

  saveAccessibilitySettings(settings)

  return settings
}

function createToggleButton(
  name,
  checked,
  accessibleLabel,
) {
  return `
    <button
      type="button"
      class="toggle-button ${checked ? "active" : ""}"
      data-setting="${name}"
      role="switch"
      aria-checked="${checked}"
      aria-label="${accessibleLabel}"
    >
      <span></span>
    </button>
  `
}

function createHeader(
  activePage = "home",
  options = {},
) {
  const contrast = options.contrast === true
  return `
    <header class="site-header ${contrast ? "header-contrast" : ""}">
      <a href="#/" class="logo" aria-label="HAL — Accueil">
        <span class="logo-mark">
          <img src="./assets/logo.png" alt="" />
        </span>

        <span>HAL</span>
      </a>

      <nav aria-label="Navigation principale">
        <a
          href="#/"
          class="${activePage === "home" ? "active" : ""}"
        >
          Accueil
        </a>

        <a
          href="#/recherche"
          class="${activePage === "search" ? "active" : ""}"
        >
          Rechercher un lieu
        </a>

        <a
          href="#/a-propos"
          class="${activePage === "about" ? "active" : ""}"
        >
          Comment ça marche ?
        </a>
      </nav>

      <a href="#/reglages" class="settings-button">
        <i
          class="fa-solid fa-gear"
          aria-hidden="true"
        ></i>

        Réglages d’accessibilité
      </a>
    </header>
  `
}

function createFooter(dark = false) {
  return `
   <footer class="site-footer ${dark ? "footer-dark" : ""}">
      <a href="#/" class="footer-logo">
        <span class="footer-logo-mark">
          <img src="./assets/logo.png" alt="" />
        </span>

        <strong>HAL</strong>
      </a>

      <p>
        Trouvez des lieux adaptés à vos besoins,
        partout en France.
      </p>

      <nav aria-label="Navigation secondaire">
        <a href="#/reglages">Accessibilité</a>
        <a href="#/a-propos">Sources des données</a>
        <a href="#/a-propos">Mentions légales</a>
      </nav>

      <small>© 2026 HAL</small>
    </footer>
  `
}

function createProfileCards() {
  return profiles
    .map((profile) => {
      const selected =
        state.selectedProfile === profile.id

      return `
        <button
          type="button"
          class="profile-card ${selected ? "selected" : ""}"
          data-profile="${profile.id}"
          aria-pressed="${selected}"
        >
          <span class="profile-icon">
            <i
              class="fa-solid ${profile.icon}"
              aria-hidden="true"
            ></i>
          </span>

          <span class="profile-copy">
            <strong>${profile.name}</strong>
            <small>${profile.description}</small>
          </span>

          ${
            selected
              ? `
                <span class="selected-check">
                  <i
                    class="fa-solid fa-check"
                    aria-hidden="true"
                  ></i>
                </span>
              `
              : ""
          }
        </button>
      `
    })
    .join("")
}

function getSelectedProfileName() {
  const profile = profiles.find(
    (item) => item.id === state.selectedProfile,
  )

  return profile?.name ?? "Moteur"
}

async function getPlaces(params) {
  const apiParams = new URLSearchParams()

  const city = params.get("ville")
  const category = params.get("categorie")
  const profile = params.get("profil")

  if (city) {
    apiParams.set("ville", city)
  }

  if (category) {
    apiParams.set("categorie", category)
  }

  if (profile) {
    apiParams.set("handicap", profile)
  }

  try {
    const response = await fetch(
      `${API_URL}/lieux?${apiParams.toString()}`,
    )

    if (!response.ok) {
      throw new Error(`Erreur HTTP ${response.status}`)
    }

    const data = await response.json()

    return data.lieux.map((place) => {
      const localPlace = localPlaces.find(
        (item) => item.id_lieu === place.id_lieu,
      )

      return {
        ...localPlace,
        ...place,
      }
    })
  } catch (error) {
    console.info(
      "API indisponible : utilisation des données locales.",
      error,
    )

    const normalizedCity = city?.trim().toLowerCase()
    const normalizedCategory =
      category?.trim().toLowerCase()

    return localPlaces.filter((place) => {
      const matchesCity =
        !normalizedCity ||
        place.ville.toLowerCase() === normalizedCity

      const matchesCategory =
        !normalizedCategory ||
        place.categorie.toLowerCase() ===
          normalizedCategory

      return matchesCity && matchesCategory
    })
  }
}

function createFilterGroup(title, items) {
  const rows = items
    .map((item) => {
      const selected =
        state.selectedFilters.has(item)

      return `
        <button
          type="button"
          class="filter-check"
          data-filter="${item}"
          aria-pressed="${selected}"
        >
          <span class="${selected ? "checked" : ""}">
            ${
              selected
                ? `
                  <i
                    class="fa-solid fa-check"
                    aria-hidden="true"
                  ></i>
                `
                : ""
            }
          </span>

          ${item}
        </button>
      `
    })
    .join("")

  return `
    <section class="filter-group">
      <h3>
        ${title}

        <i
          class="fa-solid fa-chevron-down"
          aria-hidden="true"
        ></i>
      </h3>

      ${rows}
    </section>
  `
}

function createFakeMap() {
  return `
    <div
      class="fake-map"
      style="--map-scale: ${state.mapZoom}"
    >
      <div class="river"></div>

      <div class="road road-a"></div>
      <div class="road road-b"></div>
      <div class="road road-c"></div>

      <span class="map-label map-label-a">
        LE MARAIS
      </span>

      <span class="map-label map-label-b">
        BASTILLE
      </span>

      <span class="map-label map-label-c">
        Seine
      </span>

      <span class="map-marker marker-a">1</span>
      <span class="map-marker marker-b">2</span>
      <span class="map-marker marker-c">3</span>
      <span class="map-marker marker-d">4</span>

      <div class="map-controls">
        <button
          type="button"
          data-map-zoom="in"
          aria-label="Zoomer sur la carte"
        >
          +
        </button>

        <button
          type="button"
          data-map-zoom="out"
          aria-label="Dézoomer sur la carte"
        >
          −
        </button>
      </div>
    </div>
  `
}

function createPlaceCards(places) {
  if (places.length === 0) {
    return `
      <div class="empty-results">
        <i
          class="fa-solid fa-magnifying-glass"
          aria-hidden="true"
        ></i>

        <h2>Aucun lieu trouvé</h2>

        <p>
          Essayez une autre ville, une autre catégorie
          ou un autre profil.
        </p>

        <a href="#/" class="primary-button">
          Modifier la recherche
        </a>
      </div>
    `
  }

  return places
    .map((place, index) => {
      return `
        <a
          href="#/lieu/${place.id_lieu}"
          class="place-card"
        >
          <span class="place-number">
            ${index + 1}
          </span>

          <span class="place-card-content">
            <span class="place-card-top">
              <small>
                ${escapeHtml(place.categorie)}
              </small>

              ${createStatus(place.niveau)}
            </span>

            <strong class="place-name">
              ${escapeHtml(place.nom)}
            </strong>

            <span class="place-address">
              <i
                class="fa-solid fa-location-dot"
                aria-hidden="true"
              ></i>

              ${escapeHtml(place.adresse)},
              ${escapeHtml(place.ville)}

              <b>· ${escapeHtml(place.distance)}</b>
            </span>

            <span class="place-meta">
              <span>
                <i
                  class="fa-solid fa-clock"
                  aria-hidden="true"
                ></i>

                Vérifié : ${escapeHtml(place.verification)}
              </span>

              <span>
                Source :
                <u>${escapeHtml(place.source)}</u>
              </span>
            </span>
          </span>

          <i
            class="fa-solid fa-chevron-right"
            aria-hidden="true"
          ></i>
        </a>
      `
    })
    .join("")
}

async function renderResultsPage(params) {
  renderLoadingPage()

  const city = params.get("ville") || ""
  const profile =
    params.get("profil") || state.selectedProfile

  state.selectedProfile = profile
  state.places = await getPlaces(params)

  if (state.sort === "nom") {
    state.places.sort((firstPlace, secondPlace) => {
      return firstPlace.nom.localeCompare(
        secondPlace.nom,
        "fr",
      )
    })
  }

  const profileName =
    profiles.find((item) => item.id === profile)?.name ??
    profile

  app.innerHTML = `
    <div class="page">
      ${createHeader("search")}

      <section class="results-top">
        <div>
          <p class="breadcrumb">
            <a href="#/">Accueil</a>

            <i
              class="fa-solid fa-chevron-right"
              aria-hidden="true"
            ></i>

            Résultats
          </p>

          <h1>
            Lieux accessibles
            ${city ? `à ${escapeHtml(city)}` : "à proximité"}
          </h1>

          <p>
            ${state.places.length}
            lieu${state.places.length > 1 ? "x" : ""}
            correspondent à votre profil
            <strong>« ${escapeHtml(profileName)} »</strong>
          </p>
        </div>

        <a href="#/" class="outline-button">
          <i
            class="fa-solid fa-magnifying-glass"
            aria-hidden="true"
          ></i>

          Modifier la recherche
        </a>
      </section>

      <main class="results-layout">
        <aside class="filters">
          <div class="filters-heading">
            <h2>
              <i
                class="fa-solid fa-filter"
                aria-hidden="true"
              ></i>

              Filtres
            </h2>

            <button type="button" id="clear-filters">
              Tout effacer
            </button>
          </div>

          <div class="active-profile">
            <i
              class="fa-solid ${
                profiles.find(
                  (item) => item.id === profile,
                )?.icon ?? "fa-universal-access"
              }"
              aria-hidden="true"
            ></i>

            <span>
              <small>Profil actif</small>
              <strong>${escapeHtml(profileName)}</strong>
            </span>

            <i
              class="fa-solid fa-chevron-right"
              aria-hidden="true"
            ></i>
          </div>

          ${createFilterGroup("Accès au lieu", [
            "Entrée de plain-pied",
            "Rampe d’accès",
            "Ascenseur",
            "Porte automatique",
          ])}

          ${createFilterGroup("À l’intérieur", [
            "Circulation large",
            "Toilettes adaptées",
            "Comptoir accessible",
          ])}

          ${createFilterGroup("Autres besoins", [
            "Boucle magnétique",
            "Contraste renforcé",
            "Signalétique simple",
          ])}

          <button type="button" class="filter-button">
            Afficher ${state.places.length}
            résultat${state.places.length > 1 ? "s" : ""}
          </button>
        </aside>

        <section class="place-list">
          <div class="list-heading">
            <p>
              <strong>${state.places.length} résultats</strong>
              classés par pertinence
            </p>

            <label>
              Trier :

              <select id="sort-results">
                <option
                  value="pertinence"
                  ${
                    state.sort === "pertinence"
                      ? "selected"
                      : ""
                  }
                >
                  Pertinence
                </option>

                <option
                  value="nom"
                  ${state.sort === "nom" ? "selected" : ""}
                >
                  Nom
                </option>
              </select>
            </label>
          </div>

          <div id="places-container">
            ${createPlaceCards(state.places)}
          </div>
        </section>

        <aside class="map-panel">
          ${createFakeMap()}

          <div class="map-legend">
            <strong>Niveau d’accessibilité</strong>

            <span>
              <i class="legend-dot green"></i>
              Accessible
            </span>

            <span>
              <i class="legend-dot amber"></i>
              Partiel
            </span>

            <span>
              <i class="legend-dot red"></i>
              Non accessible
            </span>

            <span>
              <i class="legend-dot gray"></i>
              Non renseigné
            </span>
          </div>
        </aside>
      </main>

      ${createFooter()}
    </div>
  `

  initializeResultsPage(params)
}

function initializeResultsPage(params) {
  const filterButtons =
    document.querySelectorAll("[data-filter]")

  filterButtons.forEach((button) => {
    button.addEventListener("click", () => {
      const filter = button.dataset.filter

      if (state.selectedFilters.has(filter)) {
        state.selectedFilters.delete(filter)
      } else {
        state.selectedFilters.add(filter)
      }

      renderResultsPage(params)
    })
  })

  const clearButton =
    document.querySelector("#clear-filters")

  clearButton.addEventListener("click", () => {
    state.selectedFilters.clear()
    renderResultsPage(params)
  })

  const sortSelect =
    document.querySelector("#sort-results")

  sortSelect.addEventListener("change", () => {
    state.sort = sortSelect.value
    renderResultsPage(params)
  })

  const mapButtons =
    document.querySelectorAll("[data-map-zoom]")

  mapButtons.forEach((button) => {
    button.addEventListener("click", () => {
      if (button.dataset.mapZoom === "in") {
        state.mapZoom = Math.min(
          1.4,
          state.mapZoom + 0.1,
        )
      } else {
        state.mapZoom = Math.max(
          0.8,
          state.mapZoom - 0.1,
        )
      }

      const map = document.querySelector(".fake-map")

      map.style.setProperty(
        "--map-scale",
        state.mapZoom,
      )
    })
  })
}
function getPlaceById(placeId) {
  const numericId = Number(placeId)

  const loadedPlace = state.places.find(
    (place) => Number(place.id_lieu) === numericId,
  )

  if (loadedPlace) {
    return loadedPlace
  }

  return localPlaces.find(
    (place) => Number(place.id_lieu) === numericId,
  )
}

function getProfileInformation(profileId) {
  return (
    profiles.find((profile) => profile.id === profileId) ??
    profiles[0]
  )
}

function groupCriteriaByHandicap(criteria) {
  return criteria.reduce((groups, criterion) => {
    const handicap = criterion.handicap

    if (!groups[handicap]) {
      groups[handicap] = []
    }

    groups[handicap].push(criterion)

    return groups
  }, {})
}

function getHandicapIcon(handicap) {
  const icons = {
    Moteur: "fa-wheelchair",
    Visuel: "fa-eye",
    Auditif: "fa-ear-deaf",
    Cognitif: "fa-face-smile",
  }

  return icons[handicap] ?? "fa-universal-access"
}

function createCriteriaGroups(placeId) {
  const criteria = criteriaByPlace[placeId] ?? []
  const groups = groupCriteriaByHandicap(criteria)

  const handicaps = [
    "Moteur",
    "Visuel",
    "Auditif",
    "Cognitif",
  ]

  return handicaps
    .map((handicap, index) => {
      const items = groups[handicap] ?? []
      const opened = index === 0

      const rows =
        items.length > 0
          ? items
              .map((criterion) => {
                return `
                  <div class="criterion-detail-row">
                    <span>
                      <strong>
                        ${escapeHtml(criterion.label)}
                      </strong>

                      <small>
                        ${escapeHtml(criterion.precision)}
                      </small>
                    </span>

                    ${createStatus(criterion.level)}
                  </div>
                `
              })
              .join("")
          : `
            <div class="criterion-detail-row">
              <span>
                <strong>
                  Information non renseignée
                </strong>

                <small>
                  Aucun critère disponible pour ce profil.
                </small>
              </span>

              ${createStatus("Non renseigné")}
            </div>
          `

      return `
        <section class="criteria-group">
          <button
            type="button"
            class="criteria-title"
            data-accordion="${handicap}"
            aria-expanded="${opened}"
          >
            <i
              class="fa-solid ${getHandicapIcon(handicap)}"
              aria-hidden="true"
            ></i>

            <strong>${handicap}</strong>

            <span>
              ${items.length}
              critère${items.length > 1 ? "s" : ""}
            </span>

            <i
              class="fa-solid ${
                opened
                  ? "fa-chevron-down"
                  : "fa-chevron-right"
              }"
              data-accordion-icon
              aria-hidden="true"
            ></i>
          </button>

          <div
            class="criteria-content ${opened ? "" : "hidden"}"
            data-accordion-content="${handicap}"
          >
            ${rows}
          </div>
        </section>
      `
    })
    .join("")
}
 
function createSmallMap() {
  return `
    <div class="small-map" aria-label="Carte illustrative du lieu">
      <div class="small-map-river"></div>

      <div class="small-map-road road-one"></div>
      <div class="small-map-road road-two"></div>

      <span class="small-map-marker">
        <i
          class="fa-solid fa-location-dot"
          aria-hidden="true"
        ></i>
      </span>
    </div>
  `
}

function createProfileSummary(place, criteria) {
  const profile = getProfileInformation(
    state.selectedProfile,
  )

  const profileCriteria = criteria.filter(
    (criterion) =>
      criterion.handicap.toLowerCase() ===
      profile.name.toLowerCase(),
  )

  const summaryLevel =
    profileCriteria.length > 0
      ? "Accessible"
      : "Non renseigné"

  const summaryItems = [
    {
      label: "Entrée accessible",
      available: profileCriteria.length >= 1,
    },
    {
      label: "Circulation intérieure",
      available: profileCriteria.length >= 2,
    },
    {
      label: "Toilettes adaptées",
      available: profileCriteria.some((criterion) =>
        criterion.label
          .toLowerCase()
          .includes("toilettes"),
      ),
    },
    {
      label: "Place de stationnement",
      available: profileCriteria.some((criterion) =>
        criterion.label
          .toLowerCase()
          .includes("parking"),
      ),
    },
  ]

  const rows = summaryItems
    .map((item) => {
      return `
        <div>
          <span
            class="${
              item.available
                ? "answer-yes"
                : "answer-unknown"
            }"
          >
            <i
              class="fa-solid ${
                item.available
                  ? "fa-check"
                  : "fa-circle-info"
              }"
              aria-hidden="true"
            ></i>

            ${
              item.available
                ? "Oui"
                : "Non renseigné"
            }
          </span>

          <strong>${item.label}</strong>
        </div>
      `
    })
    .join("")

  return `
    <section class="summary-card">
      <header>
        <span class="summary-profile-icon">
          <i
            class="fa-solid ${profile.icon}"
            aria-hidden="true"
          ></i>
        </span>

        <span class="summary-profile-title">
          <small>SELON VOTRE PROFIL</small>

          <h2>
            Accessibilité ${profile.name.toLowerCase()}
          </h2>
        </span>

        ${createStatus(summaryLevel)}
      </header>

      <p>
        ${escapeHtml(place.description)}
      </p>

      <div class="answer-grid">
        ${rows}
      </div>
    </section>
  `
}

function renderDetailPage(placeId) {
  const place = getPlaceById(placeId)

  if (!place) {
    renderNotFoundPage()
    return
  }

  const criteria =
    criteriaByPlace[place.id_lieu] ?? []

  const completion = Math.min(
    100,
    criteria.length * 12,
  )

  app.innerHTML = `
    <div class="page">
      ${createHeader("search")}

      <main class="detail-main">
        <p class="breadcrumb">
          <a href="#/">Accueil</a>

          <i
            class="fa-solid fa-chevron-right"
            aria-hidden="true"
          ></i>

          <a href="#/recherche">Résultats</a>

          <i
            class="fa-solid fa-chevron-right"
            aria-hidden="true"
          ></i>

          ${escapeHtml(place.nom)}
        </p>

        <header class="detail-heading">
          <div>
            <span class="place-category">
              ${escapeHtml(place.categorie)}
            </span>

            <h1>${escapeHtml(place.nom)}</h1>

            <p>
              <i
                class="fa-solid fa-location-dot"
                aria-hidden="true"
              ></i>

              ${escapeHtml(place.adresse)},
              ${escapeHtml(place.code_postal)}
              ${escapeHtml(place.ville)}
            </p>
          </div>

          <div class="data-label">
            <i
              class="fa-solid fa-universal-access"
              aria-hidden="true"
            ></i>

            <span>
              <small>DONNÉES</small>
              <strong>Base HAL</strong>
            </span>
          </div>
        </header>

        <div class="detail-grid">
          <div class="detail-content">
            ${createProfileSummary(place, criteria)}

            <section class="all-criteria">
              <header>
                <div>
                  <h2>
                    Tous les critères d’accessibilité
                  </h2>

                  <p>
                    Informations détaillées par famille
                    de handicap.
                  </p>
                </div>

                <div class="completion">
                  <span>
                    ${criteria.length} critères renseignés
                  </span>

                  <div>
                    <i style="width: ${completion}%"></i>
                  </div>

                  <strong>${completion}% complété</strong>
                </div>
              </header>

              ${createCriteriaGroups(place.id_lieu)}
            </section>
          </div>

          <aside class="detail-aside">
            <section class="information-card">
              <h2>Informations pratiques</h2>

              <div class="information-row">
                <i
                  class="fa-solid fa-clock"
                  aria-hidden="true"
                ></i>

                <span>
                  <small>HORAIRES</small>
                  <strong>Horaires à vérifier</strong>
                </span>
              </div>

              <div class="information-row">
                <i
                  class="fa-solid fa-location-dot"
                  aria-hidden="true"
                ></i>

                <span>
                  <small>ADRESSE</small>
                  <strong>
                    ${escapeHtml(place.adresse)}
                  </strong>

                  <span>
                    ${escapeHtml(place.code_postal)}
                    ${escapeHtml(place.ville)}
                  </span>
                </span>
              </div>
            </section>

            ${createSmallMap()}

            <section class="verification-card">
              <i
                class="fa-solid fa-check"
                aria-hidden="true"
              ></i>

              <span>
                <strong>Informations enregistrées</strong>

                <p>
                  Dernière vérification :
                  ${escapeHtml(place.verification)}
                </p>

                <p>
                  Source :
                  <u>${escapeHtml(place.source)}</u>
                </p>
              </span>
            </section>

            <nav
              class="adapted-view-links"
              aria-label="Affichages adaptés"
            >
              <a
                href="#/lieu/${place.id_lieu}/visuel"
              >
                <i
                  class="fa-solid fa-eye"
                  aria-hidden="true"
                ></i>

                Vue fort contraste
              </a>

              <a
                href="#/lieu/${place.id_lieu}/cognitif"
              >
                <i
                  class="fa-solid fa-face-smile"
                  aria-hidden="true"
                ></i>

                Vue simplifiée
              </a>
            </nav>
          </aside>
        </div>
      </main>

      ${createFooter()}
    </div>
  `

  initializeDetailPage()
}

function initializeDetailPage() {
  const accordionButtons =
    document.querySelectorAll("[data-accordion]")

  accordionButtons.forEach((button) => {
    button.addEventListener("click", () => {
      const handicap = button.dataset.accordion

      const content = document.querySelector(
        `[data-accordion-content="${handicap}"]`,
      )

      const icon = button.querySelector(
        "[data-accordion-icon]",
      )

      const willOpen =
        content.classList.contains("hidden")

      content.classList.toggle("hidden")

      button.setAttribute(
        "aria-expanded",
        String(willOpen),
      )

      icon.classList.toggle(
        "fa-chevron-down",
        willOpen,
      )

      icon.classList.toggle(
        "fa-chevron-right",
        !willOpen,
      )
    })
  })
}

function renderVisualPage(placeId) {
  const place = getPlaceById(placeId)

  if (!place) {
    renderNotFoundPage()
    return
  }

  const visualCriteria = [
    {
      label: "Entrée facile à repérer",
      level: "Oui",
      className: "yes",
      icon: "fa-check",
    },
    {
      label: "Éclairage homogène",
      level: "Oui",
      className: "yes",
      icon: "fa-check",
    },
    {
      label: "Signalétique contrastée",
      level: "Partiel",
      className: "partial",
      icon: "fa-circle-info",
    },
    {
      label: "Bandes de guidage",
      level: "Non renseigné",
      className: "unknown",
      icon: "fa-circle-info",
    },
  ]

  const criteriaHtml = visualCriteria
    .map((criterion) => {
      return `
        <div class="${criterion.className}">
          <i
            class="fa-solid ${criterion.icon}"
            aria-hidden="true"
          ></i>

          <span>
            <small>${criterion.level}</small>
            <strong>${criterion.label}</strong>
          </span>
        </div>
      `
    })
    .join("")

  app.innerHTML = `
    <div class="page visual-page">
      ${createHeader("search", {
        contrast: true,
      })}

      <main class="visual-main">
        <a
          href="#/lieu/${place.id_lieu}"
          class="visual-back"
        >
          <i
            class="fa-solid fa-arrow-left"
            aria-hidden="true"
          ></i>

          RETOUR À LA FICHE
        </a>

        <header class="visual-title">
          <div>
            <span class="visual-category">
              ${escapeHtml(place.categorie)}
            </span>

            <h1>${escapeHtml(place.nom)}</h1>

            <p>
              <i
                class="fa-solid fa-location-dot"
                aria-hidden="true"
              ></i>

              ${escapeHtml(place.adresse)},
              ${escapeHtml(place.code_postal)}
              ${escapeHtml(place.ville)}
            </p>
          </div>

          ${createStatus(place.niveau)}
        </header>

        <div class="visual-grid">
          <section>
            <div class="contrast-summary">
              <div>
                <i
                  class="fa-solid fa-eye"
                  aria-hidden="true"
                ></i>

                <h2>Pour votre confort visuel</h2>
              </div>

              <p>
                Les informations principales sont affichées
                en grands caractères. Les textes et les éléments
                importants sont fortement contrastés.
              </p>
            </div>

            <h2 class="large-section-title">
              L’essentiel
            </h2>

            <div class="large-criteria">
              ${criteriaHtml}
            </div>

            <a
              href="#/lieu/${place.id_lieu}"
              class="contrast-button"
            >
              VOIR TOUS LES CRITÈRES

              <i
                class="fa-solid fa-chevron-right"
                aria-hidden="true"
              ></i>
            </a>
          </section>

          <aside class="visual-information">
            <h2>Informations pratiques</h2>

            <div>
              <i
                class="fa-solid fa-clock"
                aria-hidden="true"
              ></i>

              <span>
                <small>HORAIRES À VÉRIFIER</small>
                <strong>Consulter le lieu</strong>
              </span>
            </div>

            <div>
              <i
                class="fa-solid fa-location-dot"
                aria-hidden="true"
              ></i>

              <span>
                <small>ADRESSE</small>

                <strong>
                  ${escapeHtml(place.adresse)}
                  <br />
                  ${escapeHtml(place.code_postal)}
                  ${escapeHtml(place.ville)}
                </strong>
              </span>
            </div>

            <hr />

            <p class="visual-verification">
              <i
                class="fa-solid fa-check"
                aria-hidden="true"
              ></i>

              Informations enregistrées

              <span>
                Source : ${escapeHtml(place.source)}
              </span>
            </p>
          </aside>
        </div>
      </main>

      ${createFooter(true)}
    </div>
  `
}

function renderCognitivePage(placeId) {
  const place = getPlaceById(placeId)

  if (!place) {
    renderNotFoundPage()
    return
  }

  const simpleItems = [
    {
      icon: "fa-location-dot",
      title: "Entrer",
      text: "Vérifiez les conditions d’entrée du lieu.",
      level: "Information disponible",
      missing: false,
    },
    {
      icon: "fa-wheelchair",
      title: "Se déplacer",
      text:
        place.description ||
        "Des informations de déplacement sont disponibles.",
      level: "Information disponible",
      missing: false,
    },
    {
      icon: "fa-signs-post",
      title: "Comprendre",
      text:
        "Les informations principales utilisent des mots simples.",
      level: "Information disponible",
      missing: false,
    },
    {
      icon: "fa-ear-deaf",
      title: "Se reposer",
      text:
        "Il n’y a pas encore d’espace calme indiqué.",
      level: "Information manquante",
      missing: true,
    },
  ]

  const cards = simpleItems
    .map((item) => {
      return `
        <article class="simple-card">
          <span
            class="simple-icon ${
              item.missing ? "orange" : ""
            }"
          >
            <i
              class="fa-solid ${item.icon}"
              aria-hidden="true"
            ></i>
          </span>

          <div>
            <h3>${item.title}</h3>
            <p>${escapeHtml(item.text)}</p>
          </div>

          <span
            class="simple-level ${
              item.missing ? "missing" : ""
            }"
          >
            <i
              class="fa-solid ${
                item.missing
                  ? "fa-circle-info"
                  : "fa-check"
              }"
              aria-hidden="true"
            ></i>

            ${item.level}
          </span>
        </article>
      `
    })
    .join("")

  app.innerHTML = `
    <div class="page cognitive-page">
      ${createHeader("search")}

      <main class="cognitive-main">
        <a
          href="#/lieu/${place.id_lieu}"
          class="simple-back"
        >
          <i
            class="fa-solid fa-arrow-left"
            aria-hidden="true"
          ></i>

          Retour à la fiche
        </a>

        <header class="cognitive-title">
          <span class="large-place-icon">
            <i
              class="fa-solid fa-building"
              aria-hidden="true"
            ></i>
          </span>

          <div>
            <small>${escapeHtml(place.categorie)}</small>

            <h1>${escapeHtml(place.nom)}</h1>

            <p>
              <i
                class="fa-solid fa-location-dot"
                aria-hidden="true"
              ></i>

              ${escapeHtml(place.adresse)},
              ${escapeHtml(place.ville)}
            </p>
          </div>
        </header>

        <section class="easy-summary">
          <span class="easy-face">
            <i
              class="fa-solid fa-face-smile"
              aria-hidden="true"
            ></i>
          </span>

          <div>
            <small>EN RÉSUMÉ</small>

            <h2>
              Ce lieu possède des informations utiles.
            </h2>

            <p>
              Certaines informations sont encore manquantes.
            </p>
          </div>

          ${createStatus(place.niveau)}
        </section>

        <div class="simple-grid">
          <section>
            <h2>Ce qu’il faut savoir</h2>

            <div class="simple-cards">
              ${cards}
            </div>
          </section>

          <aside class="simple-information">
            <h2>Informations utiles</h2>

            <div class="simple-information-row">
              <span>
                <i
                  class="fa-solid fa-clock"
                  aria-hidden="true"
                ></i>
              </span>

              <div>
                <small>HORAIRES</small>
                <strong>À vérifier auprès du lieu</strong>
              </div>
            </div>

            <div class="simple-information-row">
              <span>
                <i
                  class="fa-solid fa-location-dot"
                  aria-hidden="true"
                ></i>
              </span>

              <div>
                <small>ADRESSE</small>

                <strong>
                  ${escapeHtml(place.adresse)}
                  <br />
                  ${escapeHtml(place.code_postal)}
                  ${escapeHtml(place.ville)}
                </strong>
              </div>
            </div>

            <div class="simple-source">
              <i
                class="fa-solid fa-circle-info"
                aria-hidden="true"
              ></i>

              <p>
                Informations provenant de
                <br />
                <strong>
                  ${escapeHtml(place.source)}
                </strong>
              </p>
            </div>
          </aside>
        </div>
      </main>

      ${createFooter()}
    </div>
  `
}

function renderSettingsPage() {
  const settings = getAccessibilitySettings()

  const progress =
    ((settings.textSize - 100) / 50) * 100

  app.innerHTML = `
    <div class="page settings-page">
      ${createHeader()}

      <main class="settings-stage">
        <div class="settings-background">
          <p>
            Les réglages choisis s’appliquent
            à l’ensemble de HAL.
          </p>

          <span></span>
          <span></span>
          <span></span>
        </div>

        <div class="settings-backdrop"></div>

        <aside
          class="settings-panel"
          aria-labelledby="settings-title"
        >
          <header class="settings-panel-header">
            <div>
              <span class="settings-icon">
                <i
                  class="fa-solid fa-gear"
                  aria-hidden="true"
                ></i>
              </span>

              <div>
                <h1 id="settings-title">
                  Réglages d’accessibilité
                </h1>

                <p>
                  Adaptez l’affichage à vos besoins.
                </p>
              </div>
            </div>

            <a
              href="#/"
              class="settings-close"
              aria-label="Fermer les réglages"
            >
              <i
                class="fa-solid fa-xmark"
                aria-hidden="true"
              ></i>
            </a>
          </header>

          <div class="settings-panel-body">
            <section class="text-size-section">
              <div class="setting-label">
                <span>
                  <i
                    class="fa-solid fa-font"
                    aria-hidden="true"
                  ></i>
                </span>

                <div>
                  <h2>Taille du texte</h2>
                  <p>Agrandir les textes du site.</p>
                </div>
              </div>

              <div class="text-size-control">
                <button
                  type="button"
                  id="decrease-text"
                  aria-label="Réduire la taille du texte"
                >
                  A−
                </button>

                <div class="text-size-track">
                  <span
                    class="text-size-progress"
                    style="width: ${progress}%"
                  ></span>

                  <i
                    style="left: ${progress}%"
                  ></i>
                </div>

                <button
                  type="button"
                  id="increase-text"
                  aria-label="Augmenter la taille du texte"
                >
                  A+
                </button>
              </div>

              <div class="text-size-labels">
                <span>Standard</span>
                <strong>${settings.textSize}%</strong>
                <span>Très grand</span>
              </div>
            </section>

            <section class="setting-row">
              <div class="setting-label">
                <span>
                  <i
                    class="fa-solid fa-eye"
                    aria-hidden="true"
                  ></i>
                </span>

                <div>
                  <h2>Contraste élevé</h2>

                  <p>
                    Renforce les couleurs et les contours.
                  </p>
                </div>
              </div>

              ${createToggleButton(
                "highContrast",
                settings.highContrast,
                "Activer le contraste élevé",
              )}
            </section>

            <section class="setting-row">
              <div class="setting-label">
                <span>
                  <i
                    class="fa-solid fa-moon"
                    aria-hidden="true"
                  ></i>
                </span>

                <div>
                  <h2>Mode sombre</h2>

                  <p>
                    Affiche le site avec un fond foncé.
                  </p>
                </div>
              </div>

              ${createToggleButton(
                "darkMode",
                settings.darkMode,
                "Activer le mode sombre",
              )}
            </section>

            <section class="setting-row">
              <div class="setting-label">
                <span>
                  <strong>Aa</strong>
                </span>

                <div>
                  <h2>
                    Police adaptée à la dyslexie
                  </h2>

                  <p>
                    Différencie davantage les caractères.
                  </p>
                </div>
              </div>

              ${createToggleButton(
                "adaptedFont",
                settings.adaptedFont,
                "Activer la police adaptée",
              )}
            </section>

            <div class="settings-preview">
              <small>APERÇU DU TEXTE</small>

              <p>
                Un texte clair et facile à lire
                pour toutes et tous.
              </p>
            </div>
          </div>

          <footer class="settings-panel-footer">
            <button
              type="button"
              id="reset-settings"
              class="reset-button"
            >
              Réinitialiser
            </button>

            <a href="#/" class="primary-button">
              Enregistrer mes réglages
            </a>

            <p>
              <i
                class="fa-solid fa-circle-info"
                aria-hidden="true"
              ></i>

              Vos réglages sont conservés sur cet appareil.
            </p>
          </footer>
        </aside>
      </main>

      ${createFooter()}
    </div>
  `

  initializeSettingsPage()
}

function initializeSettingsPage() {
  const decreaseButton = document.querySelector(
    "#decrease-text",
  )

  const increaseButton = document.querySelector(
    "#increase-text",
  )

  const resetButton = document.querySelector(
    "#reset-settings",
  )

  const toggleButtons = document.querySelectorAll(
    "[data-setting]",
  )

  decreaseButton.addEventListener("click", () => {
    const settings = getAccessibilitySettings()

    const newSize = Math.max(
      100,
      settings.textSize - 25,
    )

    updateAccessibilitySetting(
      "textSize",
      newSize,
    )

    renderSettingsPage()
  })

  increaseButton.addEventListener("click", () => {
    const settings = getAccessibilitySettings()

    const newSize = Math.min(
      150150,
      settings.textSize + 25,
    )

    updateAccessibilitySetting(
      "textSize",
      newSize,
    )

    renderSettingsPage()
  })

  toggleButtons.forEach((button) => {
    button.addEventListener("click", () => {
      const settingName = button.dataset.setting
      const settings = getAccessibilitySettings()

      updateAccessibilitySetting(
        settingName,
        !settings[settingName],
      )

      renderSettingsPage()
    })
  })

  resetButton.addEventListener("click", () => {
    localStorage.removeItem(
      "hal-accessibility-settings",
    )

    applyAccessibilitySettings(
      DEFAULT_SETTINGS,
    )

    renderSettingsPage()
  })
}

function renderAboutPage() {
  const steps = [
    {
      number: 1,
      icon: "fa-universal-access",
      title: "Choisissez votre profil",
      text:
        "Indiquez votre besoin principal : moteur, visuel, auditif ou cognitif.",
    },
    {
      number: 2,
      icon: "fa-magnifying-glass",
      title: "Recherchez un lieu",
      text:
        "Saisissez une ville et sélectionnez éventuellement une catégorie.",
    },
    {
      number: 3,
      icon: "fa-circle-check",
      title: "Consultez les informations",
      text:
        "Ouvrez la fiche d’un lieu pour découvrir ses critères d’accessibilité.",
    },
  ]

  const stepsHtml = steps
    .map((step) => {
      return `
        <article class="about-step">
          <span class="about-step-number">
            ${step.number}
          </span>

          <span class="about-step-icon">
            <i
              class="fa-solid ${step.icon}"
              aria-hidden="true"
            ></i>
          </span>

          <h2>${step.title}</h2>

          <p>${step.text}</p>
        </article>
      `
    })
    .join("")

  app.innerHTML = `
    <div class="page about-page">
      ${createHeader("about")}

      <main class="about-main">
        <section class="about-introduction">
          <p class="eyebrow">
            <span></span>
            Comment ça marche ?
          </p>

          <h1>
            Trouver un lieu adapté
            <br />
            <em>en trois étapes.</em>
          </h1>

          <p>
            HAL rassemble des informations d’accessibilité
            pour vous aider à préparer vos déplacements.
          </p>
        </section>

        <section
          class="about-steps"
          aria-labelledby="steps-title"
        >
          <h2 id="steps-title" class="visually-hidden">
            Les trois étapes
          </h2>

          ${stepsHtml}
        </section>

        <section class="data-sources">
          <div class="data-sources-heading">
            <span>
              <i
                class="fa-solid fa-database"
                aria-hidden="true"
              ></i>
            </span>

            <div>
              <small>TRANSPARENCE</small>
              <h2>D’où viennent les informations ?</h2>
            </div>
          </div>

          <div class="data-sources-grid">
            <article>
              <i
                class="fa-solid fa-server"
                aria-hidden="true"
              ></i>

              <div>
                <h3>Base HAL</h3>

                <p>
                  Les lieux et leurs critères sont enregistrés
                  dans la base de données du projet.
                </p>
              </div>
            </article>

            <article>
              <i
                class="fa-solid fa-circle-check"
                aria-hidden="true"
              ></i>

              <div>
                <h3>Informations vérifiables</h3>

                <p>
                  Chaque fiche indique les informations disponibles
                  et celles qui restent à compléter.
                </p>
              </div>
            </article>

            <article>
              <i
                class="fa-solid fa-rotate"
                aria-hidden="true"
              ></i>

              <div>
                <h3>Données évolutives</h3>

                <p>
                  Les informations pourront être mises à jour
                  lorsque de nouvelles données seront disponibles.
                </p>
              </div>
            </article>
          </div>
        </section>

        <section class="visual-identity">
          <header>
            <small>IDENTITÉ VISUELLE</small>

            <h2>Typographie et couleurs</h2>

            <p>
              Des choix sobres et lisibles pour faciliter
              la consultation de l’application.
            </p>
          </header>

          <div class="font-information">
            <small>POLICE PRINCIPALE</small>

            <strong>Atkinson Hyperlegible</strong>

            <p>
              Regular 400 pour les textes et Bold 700
              pour les titres et les actions.
            </p>

            <span aria-hidden="true">
              Aa <small>0123456789</small>
            </span>
          </div>

          <div class="color-information">
            <small>PALETTE PRINCIPALE</small>

            <div class="color-list">
              <div>
                <span
                  class="color-sample color-navy"
                  aria-hidden="true"
                ></span>

                <p>
                  <strong>Bleu nuit</strong>
                  <small>#0B2B4B · titres et actions</small>
                </p>
              </div>

              <div>
                <span
                  class="color-sample color-teal"
                  aria-hidden="true"
                ></span>

                <p>
                  <strong>Sarcelle</strong>
                  <small>#07847A · accents</small>
                </p>
              </div>

              <div>
                <span
                  class="color-sample color-light"
                  aria-hidden="true"
                ></span>

                <p>
                  <strong>Fond clair</strong>
                  <small>#F5F8FA · surfaces</small>
                </p>
              </div>

              <div>
                <span
                  class="color-sample color-orange"
                  aria-hidden="true"
                ></span>

                <p>
                  <strong>Orange</strong>
                  <small>#E36F3D · attention</small>
                </p>
              </div>
            </div>
          </div>
        </section>
      </main>

      ${createFooter()}
    </div>
  `
}

function renderLoadingPage() {
  app.innerHTML = `
    <main class="loading-page" aria-live="polite">
      <i
        class="fa-solid fa-spinner fa-spin"
        aria-hidden="true"
      ></i>

      <p>Chargement des lieux…</p>
    </main>
  `
}

function renderNotFoundPage() {
  app.innerHTML = `
    <div class="page">
      ${createHeader()}

      <main class="empty-page">
        <i
          class="fa-solid fa-circle-exclamation"
          aria-hidden="true"
        ></i>

        <h1>Page introuvable</h1>

        <p>
          Cette page n’existe pas ou n’est pas encore terminée.
        </p>

        <a href="#/" class="primary-button">
          Retour à l’accueil
        </a>
      </main>

      ${createFooter()}
    </div>
  `
}

function renderHomePage() {
  app.innerHTML = `
    <div class="page">
      ${createHeader("home")}

      <main class="home-main">
        <section class="hero">
          <p class="eyebrow">
            <span></span>
            Des informations vérifiées et utiles
          </p>

          <h1>
            Des lieux accessibles,
            <br />
            <em>pour toutes et tous.</em>
          </h1>

          <p>
            Restaurants, musées, transports et loisirs :
            trouvez facilement les lieux qui répondent
            à vos besoins.
          </p>
        </section>

        <section class="content-section">
          <div class="section-heading">
            <div>
              <span class="step">1</span>
              <h2>Quel est votre besoin principal ?</h2>
            </div>

            <p>
              Vous pourrez affiner ces critères ensuite.
            </p>
          </div>

          <div class="profile-grid">
            ${createProfileCards()}
          </div>
        </section>

        <section class="content-section">
          <div class="section-heading">
            <div>
              <span class="step">2</span>
              <h2>Que recherchez-vous ?</h2>
            </div>
          </div>

          <form id="search-form" class="search-bar">
            <label>
              <span>Où ?</span>

              <div>
                <i
                  class="fa-solid fa-location-dot"
                  aria-hidden="true"
                ></i>

                <input
                  type="text"
                  id="city-input"
                  name="city"
                  value="Paris"
                  placeholder="Ville ou code postal"
                  aria-label="Ville"
                />

                <button
                  type="button"
                  id="around-me"
                  class="around-button ${
                    state.aroundMe ? "active" : ""
                  }"
                  aria-pressed="${state.aroundMe}"
                >
                  <i
                    class="fa-solid fa-person-walking"
                    aria-hidden="true"
                  ></i>

                  Autour de moi
                </button>
              </div>
            </label>

            <label>
              <span>Quel type de lieu ?</span>

              <div>
                <i
                  class="fa-solid fa-building"
                  aria-hidden="true"
                ></i>

                <select
                  id="category-select"
                  name="category"
                  aria-label="Type de lieu"
                >
                  <option value="">
                    Toutes les catégories
                  </option>

                  <option value="Restaurant">
                    Restaurants
                  </option>

                  <option value="Musée">
                    Musées
                  </option>

                  <option value="Transport">
                    Transports
                  </option>

                  <option value="Loisirs">
                    Loisirs
                  </option>
                </select>
              </div>
            </label>

            <button type="submit" class="primary-button">
              <i
                class="fa-solid fa-magnifying-glass"
                aria-hidden="true"
              ></i>

              Rechercher
            </button>
          </form>

          <p class="helper">
            <i
              class="fa-solid fa-circle-info"
              aria-hidden="true"
            ></i>

            Les résultats seront adaptés à votre profil
            « ${getSelectedProfileName()} ».
          </p>
        </section>
      </main>

      ${createFooter()}
    </div>
  `

  initializeHomePage()
}

function initializeHomePage() {
  const profileButtons = document.querySelectorAll(
    "[data-profile]",
  )

  profileButtons.forEach((button) => {
    button.addEventListener("click", () => {
      state.selectedProfile = button.dataset.profile

      renderHomePage()
    })
  })

  const aroundButton =
    document.querySelector("#around-me")

  const cityInput =
    document.querySelector("#city-input")

  aroundButton.addEventListener("click", () => {
    state.aroundMe = !state.aroundMe

    if (state.aroundMe) {
      cityInput.value = ""
      cityInput.placeholder = "Autour de ma position"
      aroundButton.classList.add("active")
      aroundButton.setAttribute("aria-pressed", "true")
    } else {
      cityInput.value = "Paris"
      cityInput.placeholder = "Ville ou code postal"
      aroundButton.classList.remove("active")
      aroundButton.setAttribute("aria-pressed", "false")
    }
  })

  cityInput.addEventListener("input", () => {
    if (cityInput.value.trim()) {
      state.aroundMe = false
      aroundButton.classList.remove("active")
      aroundButton.setAttribute("aria-pressed", "false")
    }
  })

  const searchForm =
    document.querySelector("#search-form")

  searchForm.addEventListener("submit", (event) => {
    event.preventDefault()

    const formData = new FormData(searchForm)

    const city = formData.get("city")?.trim()
    const category = formData.get("category")

    const params = new URLSearchParams()

    if (city) {
      params.set("ville", city)
    }

    if (category) {
      params.set("categorie", category)
    }

    params.set("profil", state.selectedProfile)

    if (state.aroundMe) {
      params.set("autour", "1")
    }

    console.log(
      "Paramètres de recherche :",
      params.toString(),
    )

    window.location.hash =
      `/recherche?${params.toString()}`
  })
}

async function renderRouter() {
  const currentRoute = getRoute()

  window.scrollTo(0, 0)

  if (currentRoute.path === "/") {
    renderHomePage()
    return
  }

  if (currentRoute.path === "/recherche") {
    await renderResultsPage(currentRoute.params)
    return
  }

  if (
    currentRoute.segments[0] === "lieu" &&
    currentRoute.segments[1] &&
    currentRoute.segments[2] === "visuel"
  ) {
    renderVisualPage(currentRoute.segments[1])
    return
  }

  if (
    currentRoute.segments[0] === "lieu" &&
    currentRoute.segments[1] &&
    currentRoute.segments[2] === "cognitif"
  ) {
    renderCognitivePage(currentRoute.segments[1])
    return
  }

  if (
    currentRoute.segments[0] === "lieu" &&
    currentRoute.segments[1] &&
    currentRoute.segments.length === 2
  ) {
    renderDetailPage(currentRoute.segments[1])
    return
  }

  if (currentRoute.path === "/reglages") {
  renderSettingsPage()
  return
}
   if (currentRoute.path === "/a-propos") {
  renderAboutPage()
  return
}

  renderNotFoundPage()
}


window.addEventListener(
  "hashchange",
  renderRouter,
)

applyAccessibilitySettings(
  getAccessibilitySettings(),
)

renderRouter()


