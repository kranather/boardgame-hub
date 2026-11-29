> **OBSOLETO — archiviato il 2026-11-23 (task D0).** Basato sulla prima versione del progetto (MongoDB, Docker Compose, Supervisor), non sul codice attuale (PostgreSQL, Drone, systemd).
> La struttura reale sarà in `docs/ARCHITECTURE.md` e `docs/DATA_MODEL.md` (task D2).

# Struttura Progetto e File Necessari

## Struttura Entità BoardGame

```json
{
  "id": "uuid",
  "canonical_name": "Catan",
  "min_players": 3,
  "max_players": 4,
  "best_player_count": [3, 4],
  "genres": ["Trading", "Negotiation"],        // Mechanics in BGG
  "categories": ["Strategy", "Economic"],      // Categories in BGG
  "weight": 2.3,
  "playing_time": 90,
  "year_released": 1995,
  "image_url": "https://...",
  "description": "...",
  "bgg_id": "13",
  "metadata_sources": [...],
  "created_at": "2025-01-25T..."
}
```

---

## Problema Comune

Quando scarichi il progetto, alcuni file "base" potrebbero non essere inclusi. Questa guida elenca **tutti i file necessari** per far funzionare l'applicazione.

---

## Struttura Completa del Progetto

```
boardgame-hub/
├── .env.example
├── docker-compose.yml
├── Docs/
│   ├── README.md
│   ├── DOCKER_DEPLOYMENT.md
│   ├── LINUX_DEPLOYMENT.md
│   ├── WINDOWS_DEPLOYMENT.md
│   ├── ENVIRONMENT_VARIABLES.md
│   └── PROJECT_STRUCTURE.md
│
├── backend/
│   ├── .env
│   ├── Dockerfile
│   ├── requirements.txt
│   └── server.py
│
└── frontend/
    ├── .env
    ├── Dockerfile
    ├── package.json
    ├── yarn.lock
    ├── tailwind.config.js
    ├── postcss.config.js
    ├── jsconfig.json
    │
    ├── public/
    │   └── index.html          <-- FILE BASE REACT
    │
    └── src/
        ├── index.js            <-- ENTRY POINT REACT
        ├── index.css           <-- STILI GLOBALI + TAILWIND
        ├── App.js              <-- COMPONENTE PRINCIPALE
        ├── App.css
        │
        ├── lib/
        │   └── utils.js
        │
        ├── contexts/
        │   └── AuthContext.js
        │
        ├── components/
        │   ├── Layout.js
        │   └── ui/             <-- COMPONENTI SHADCN
        │       ├── button.jsx
        │       ├── card.jsx
        │       ├── input.jsx
        │       ├── label.jsx
        │       ├── dialog.jsx
        │       ├── tabs.jsx
        │       ├── badge.jsx
        │       ├── select.jsx
        │       ├── checkbox.jsx
        │       ├── radio-group.jsx
        │       ├── switch.jsx
        │       ├── separator.jsx
        │       ├── calendar.jsx
        │       ├── popover.jsx
        │       ├── dropdown-menu.jsx
        │       ├── alert-dialog.jsx
        │       ├── sheet.jsx
        │       ├── scroll-area.jsx
        │       ├── progress.jsx
        │       ├── sonner.jsx
        │       └── ... (altri componenti UI)
        │
        ├── pages/
        │   ├── LandingPage.js
        │   ├── AuthPage.js
        │   ├── DashboardPage.js
        │   ├── PlayGroupsPage.js
        │   ├── PlayGroupDetailPage.js
        │   ├── GameSessionsPage.js
        │   ├── GameSessionDetailPage.js
        │   ├── CreateSessionPage.js
        │   ├── LibraryPage.js
        │   └── SettingsPage.js
        │
        └── hooks/
            └── use-toast.js
```

---

## File Base Mancanti Comuni

Se `yarn build` fallisce, probabilmente mancano questi file:

### 1. `frontend/public/index.html`

```html
<!DOCTYPE html>
<html lang="en">
  <head>
    <meta charset="utf-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1" />
    <meta name="theme-color" content="#09090B" />
    <meta name="description" content="BoardGame Hub - Organize your game nights with friends" />
    <title>BoardGame Hub</title>
  </head>
  <body>
    <noscript>You need to enable JavaScript to run this app.</noscript>
    <div id="root"></div>
  </body>
</html>
```

### 2. `frontend/src/index.js`

```javascript
import React from "react";
import ReactDOM from "react-dom/client";
import "./index.css";
import App from "./App";

const root = ReactDOM.createRoot(document.getElementById("root"));
root.render(
  <React.StrictMode>
    <App />
  </React.StrictMode>
);
```

### 3. `frontend/src/lib/utils.js`

```javascript
import { clsx } from "clsx";
import { twMerge } from "tailwind-merge";

export function cn(...inputs) {
  return twMerge(clsx(inputs));
}
```

### 4. `frontend/tailwind.config.js`

```javascript
/** @type {import('tailwindcss').Config} */
module.exports = {
  darkMode: ["class"],
  content: [
    "./src/**/*.{js,jsx,ts,tsx}",
  ],
  theme: {
    extend: {
      colors: {
        border: "hsl(var(--border))",
        input: "hsl(var(--input))",
        ring: "hsl(var(--ring))",
        background: "hsl(var(--background))",
        foreground: "hsl(var(--foreground))",
        primary: {
          DEFAULT: "hsl(var(--primary))",
          foreground: "hsl(var(--primary-foreground))",
        },
        secondary: {
          DEFAULT: "hsl(var(--secondary))",
          foreground: "hsl(var(--secondary-foreground))",
        },
        destructive: {
          DEFAULT: "hsl(var(--destructive))",
          foreground: "hsl(var(--destructive-foreground))",
        },
        muted: {
          DEFAULT: "hsl(var(--muted))",
          foreground: "hsl(var(--muted-foreground))",
        },
        accent: {
          DEFAULT: "hsl(var(--accent))",
          foreground: "hsl(var(--accent-foreground))",
        },
        popover: {
          DEFAULT: "hsl(var(--popover))",
          foreground: "hsl(var(--popover-foreground))",
        },
        card: {
          DEFAULT: "hsl(var(--card))",
          foreground: "hsl(var(--card-foreground))",
        },
      },
      borderRadius: {
        lg: "var(--radius)",
        md: "calc(var(--radius) - 2px)",
        sm: "calc(var(--radius) - 4px)",
      },
    },
  },
  plugins: [require("tailwindcss-animate")],
}
```

### 5. `frontend/postcss.config.js`

```javascript
module.exports = {
  plugins: {
    tailwindcss: {},
    autoprefixer: {},
  },
}
```

### 6. `frontend/jsconfig.json`

```json
{
  "compilerOptions": {
    "baseUrl": "src",
    "paths": {
      "@/*": ["./*"]
    }
  },
  "include": ["src"]
}
```

---

## Verifica Installazione

Dopo aver verificato che tutti i file esistono:

```bash
cd frontend

# Installa dipendenze
yarn install

# Verifica che funzioni in dev mode
yarn start

# Se funziona, prova il build
yarn build
```

---

## Errori Comuni e Soluzioni

| Errore | Causa | Soluzione |
|--------|-------|-----------|
| `Could not find a required file: public/index.html` | File mancante | Crea `public/index.html` |
| `Could not find a required file: src/index.js` | File mancante | Crea `src/index.js` |
| `Module not found: Can't resolve '@/...'` | jsconfig.json mancante | Crea `jsconfig.json` o cambia import da `@/` a `./` |
| `Cannot find module 'tailwindcss'` | Dipendenze mancanti | Esegui `yarn install` |
| `PostCSS plugin tailwindcss requires PostCSS 8` | Versione incompatibile | `yarn add -D tailwindcss postcss autoprefixer` |

---

## Download Completo del Progetto

Per evitare file mancanti, assicurati di scaricare **l'intero progetto** incluse:
- Cartella `public/` (contiene index.html)
- Cartella `src/` (contiene tutto il codice sorgente)
- File di configurazione nella root (`package.json`, `tailwind.config.js`, etc.)
