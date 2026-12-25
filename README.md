# Ava — World Language Studio

Un **estudio neón de idiomas reales** en tu navegador o escritorio. Primera vez: bienvenida bilingüe (español + inglés) + **test de nivel de 10 preguntas en el idioma que elijas**. Después: capítulos, sesiones cortas, frases nativas, XP, ritmo y progreso.

Puedes aprender **cualquiera de los 7.923 idiomas** del catálogo ISO 639-3 (inglés, español, ruso, bielorruso, ucraniano, árabe, japonés, hindi…) desde el onboarding o desde **Settings → Idioma que aprendes**. La práctica, los ejercicios, el test, los retos de speaking y el feedback de Ava se generan **100 % en el idioma meta**; el inglés conserva su currículo curado de siempre.

Nada de copiar la interfaz de otra app: la estructura es un estudio editorial propio, ahora en modo neón.

![Estudio neón](docs/screenshot.png)

![Sesión de Ava](docs/lesson.png)

La voz de bienvenida está descargada en `app/static/ava_welcome.mp3`. Para escuchar a Ava en el ordenador, revisa que el altavoz no esté muteado.

---

## 🚀 Abrir

```bash
cd ~/ava
./app.sh
```

Se abre la ventana nativa y el núcleo local en `http://127.0.0.1:8777`.
También está en el menú como **Ava — Real-English Studio**:

```bash
./install_app.sh
```

Si el puerto `8777` está ocupado: `./app.sh --port 8788`.

---

## 🌐 Modo web

Ava ya tiene un modo web real: la interfaz corre en el navegador y la voz se reproduce en tu dispositivo.

```bash
cd ~/ava
./web.sh
```

Abre <http://127.0.0.1:8777> en tu navegador. Opciones:

```bash
./web.sh --no-browser          # solo servidor, sin abrir pestaña
./web.sh --port=8788           # otro puerto
./web.sh --host=0.0.0.0        # bloqueado por el escudo hasta autorizar la LAN
AVA_ALLOW_REMOTE=1 ./web.sh --host=0.0.0.0   # acceso LAN explícito
```

La voz de Ava se genera con **Edge TTS** en el servidor y se reproduce en el
cliente con `/api/tts`; si el servicio falla, el navegador usa su propia voz.
El audio de bienvenida (`app/static/ava_welcome.mp3`) también se sirve al navegador.
En Chrome puedes instalarla como **PWA** desde el menú del navegador
(“Instalar Ava”), con icono propio y funcionamiento offline de la interfaz.

### Desde el móvil

En la misma red Wi-Fi:

```bash
AVA_ALLOW_REMOTE=1 ./web.sh --host=0.0.0.0
```

Y abre `http://IP-DE-TU-PC:8777` en el teléfono. El servidor solo escucha en
`127.0.0.1` por defecto y **rechaza** cualquier bind fuera de loopback si no
defines `AVA_ALLOW_REMOTE=1`. **Aviso:** el token de la app no es autenticación
de usuarios. No expongas Ava a Internet tal cual; usa un proxy inverso con
HTTPS y autenticación (Caddy, Nginx, Tailscale, etc.). Si necesitas un dominio
concreto para el proxy, añádelo a `AVA_ALLOWED_HOSTS` (lista separada por comas).

### Docker

Requisitos: Docker Engine + el plugin `docker compose`.

Si no lo tienes instalado en Arch Linux:

```bash
sudo pacman -S --needed docker docker-compose
sudo systemctl enable --now docker
sudo usermod -aG docker "$USER"
# cierra sesión y vuelve a entrar para usar docker sin sudo
```

Después:

```bash
cd ~/ava
docker compose up -d --build
```

Queda en <http://127.0.0.1:8777>. Para ver el estado y los logs:

```bash
docker compose ps
docker compose logs -f ava
```

Para detenerla (tus datos se conservan):

```bash
docker compose down
```

Qué hace el contenedor:

- Sirve la interfaz y la API en el puerto `8777`.
- Ejecuta la app con **UID/GID 1000** para que `./data` siga siendo tuyo.
  Si tu usuario tiene otro UID, arráncalo así:
  ```bash
  AVA_UID=$(id -u) AVA_GID=$(id -g) docker compose up -d --build
  ```
- Persiste el progreso, el cuaderno y el onboarding en `./data`.
- Lee `NVIDIA_API_KEY` y el resto de configuración desde `.env`.
- Genera la voz con Edge TTS en el servidor y la envía al navegador por
  `/api/tts`; no necesita tarjeta de sonido ni `ffmpeg` dentro del contenedor.
- **Speaking Lab**: graba con el micrófono del **navegador** (tu PC o tu
  móvil), no con el del servidor. En Docker funciona sin micrófono en el
  contenedor. En el móvil necesita HTTPS para que el navegador permita el
  micrófono; si el navegador no soporta dictado, usa **Type instead**.
- Solo publica el puerto en `127.0.0.1`. El contenedor corre en modo read-only
  (solo `./data` y `/tmp` son escribibles), sin capacidades Linux (`cap_drop: ALL`),
  con `no-new-privileges` y como UID/GID 1000. Para LAN:
  ```bash
  AVA_BIND=0.0.0.0 docker compose up -d
  ```
  Y añade autenticación en un proxy inverso antes de exponerla a Internet.
  El contenedor arranca con `AVA_ALLOW_REMOTE=1` porque escucha en `0.0.0.0`
  dentro de su red aislada; el puerto del host sigue en `127.0.0.1` por defecto.
  Para un dominio público, apunta el DNS al servidor y pon Caddy/Nginx con
  HTTPS y autenticación delante de `127.0.0.1:8777`; no abras el puerto del
  contenedor directamente a Internet.

Si el puerto `8777` está ocupado por la app nativa, ciérrala primero:

```bash
pkill -f 'app/server.py' 2>/dev/null || true
pkill -f 'app/desktop.py' 2>/dev/null || true
```

También puedes cambiar el puerto del host sin tocar el contenedor:

```bash
AVA_PORT=8788 docker compose up -d
```

---

## ✦ Primera vez: intro + examen

Al abrir por primera vez, Ava te recibe con una introducción y un **placement test**:

- **10 preguntas** de vocabulario real, expresiones nativas, gramática y registro.
- Resultado orientativo **B2 / C1**, guardado en tu perfil.
- Puedes **saltarlo** y hacerlo después desde **Settings → Take placement test**.
- Puedes **repetirlo** cuando quieras.

El examen no bloquea el estudio: ajusta tu nivel y tus recomendaciones. El resultado se guarda en `data/app_settings.json`.

![Examen de nivel](docs/placement.png)

---

## ✦ La idea

Un **estudio editorial neón**: papel oscuro, lima eléctrica, cian y magenta. La gamificación está en el progreso y el diseño, no en copiar una interfaz conocida.

- **6 capítulos · 18 sesiones · 72 ejercicios** en el currículo curado de inglés; para el resto de idiomas, Ava genera al vuelo 6 capítulos × 3 sesiones × 4 ejercicios (elección, completar, ordenar y escuchar) en el idioma meta y los guarda en caché dentro de SQLite para no regenerarlos.
- Cada capítulo es una tarjeta con sus sesiones: completadas, actual y bloqueadas.
- **XP, ritmo (racha), nivel y meta diaria** de 30 XP.
- **Lecciones de 3-4 pasos:** elige la opción natural, completa la frase, ordena palabras y escucha.
- **Feedback inmediato** que explica por qué una frase suena nativa y otra no.
- **Pantalla de sesión completada** con precisión, XP y ritmo.
- **Ava Coach**, **Speaking**, **Notebook** y **Profile** con la misma identidad.
- **Voz neural multiidioma (Edge TTS)**: AvaNeural (en-US) para inglés, voces curadas para los idiomas populares y búsqueda automática de voz para el resto; si no hay voz Edge, el navegador usa su TTS y espeak-ng queda como respaldo. El dictado del micrófono usa el locale BCP-47 del idioma activo.
- **Audio de bienvenida descargado** en `app/static/ava_welcome.mp3` (Edge TTS). Puedes escucharlo desde la intro con “Hear Ava” en inglés.
- **Selector de idioma** con buscador por nombre, nombre nativo, nombre en español, código ISO o alias (p. ej. “ruso”, “bielorruso”, “белорусский”, “ru”, “bel”), además de chips con los idiomas populares.

### Inglés que sí se usa

| Capítulo | Ejemplos reales |
|---|---|
| 01 · Small talk, but make it real | *How's it going? · Can't complain · Catch you later* |
| 02 · Plans, flaking & keeping it casual | *Wanna grab a coffee? · I'm gonna have to bail · play it by ear* |
| 03 · Work talk that sounds native | *I'm swamped · circle back · touch base · I'm on it* |
| 04 · Reacting like an actual human | *That tracks · No way! · Fair enough · That's a bit of a stretch* |
| 05 · Out & about | *Grab a bite · I'm easy · It's on me · split the bill* |
| 06 · Texting & group chats | *omw · brb · ngl · tbh · idk · link up · hit you up* |

Nada de *“I am fine, thank you, and you?”* ni vocabulario aleatorio de examen.
Frases de chats, oficinas, bares, planes y conversaciones reales. Cada explicación aclara el registro.

---

## 🎯 Cómo se progresa

- **18 XP** por sesión perfecta.
- **100 XP** por nivel.
- **Ritmo**: días consecutivos con al menos una sesión.
- **Meta diaria**: 30 XP con barra de progreso.
- Las sesiones se desbloquean en orden.
- Puedes repetir sesiones para mejorar tu porcentaje.
- El progreso se guarda en SQLite (`data/ava.db`).

---

## 🗣️ Speaking y Coach

- **Coach**: conversación libre, roleplays, debates y grammar clinic. En idiomas distintos del inglés, Ava responde y corrige 100 % en el idioma meta.
- **Speaking**: 14 retos B2–C1 curados en inglés; en otros idiomas se generan retos equivalentes en el idioma activo, con grabación desde el micrófono del navegador, transcripción en ese locale y feedback CEFR (task achievement, fluency, vocabulary, grammar).
- Recibes **quick fixes**, un **C1 upgrade**, un **model answer** y una siguiente pregunta.
- Si el micro falla, **Type instead**: mismo feedback, sin enviar audio.
- El audio se procesa en tu navegador; Ava no guarda la grabación. La
  transcripción usa el dictado del navegador (normalmente Google Speech).
- La voz neural usa Edge TTS: el texto de las respuestas se envía al servicio de Microsoft. Si no quieres eso, desactiva la voz en Settings (o usa `AVA_VOICE` con otra voz).

---

## ❓ Soporte de dudas e inquietudes

La landing publicada incluye una sección **Dudas e inquietudes** con preguntas rápidas y chat de soporte. Como GitHub Pages es estático y no puede guardar una API key de NVIDIA sin exponerla, el chat llama al backend local `POST /api/support` (CORS limitado al origen de GitHub Pages y a localhost). Ese endpoint usa `AGENT.client` (NVIDIA NIM) con un prompt de soporte, límite de tasa y sin exponer claves ni prompts. Si Ava local no está corriendo, la web muestra el enlace para abrir un issue en GitHub.

---

## 🧠 Stack

- **Cerebro:** NVIDIA NIM (`nvidia/nemotron-3-ultra-550b-a55b`) con fallbacks.
- **Contenido:** currículo curado en `core/lessons.py` (inglés, 72 ejercicios), test en `core/placement.py`, retos en `core/tutor.py`; catálogo mundial en `core/languages.json` + `core/languages.py` y generación/caché multilingüe en `core/curriculum.py`.
- **Interfaz:** HTML/CSS/JS sin build; tema neón en `theme-neon.css`.
- **Ventana nativa:** PySide6 + Qt WebEngine.
- **API local:** HTTP + SSE con la librería estándar.
- **Audio:** `parecord`/`arecord` + SpeechRecognition vendorizado; voz con espeak-ng.
- **Datos:** SQLite para chat, cuaderno, progreso de sesiones y speaking.

Ava solo tiene herramientas de coaching: búsqueda web, cuaderno y voz.
**No ejecuta comandos ni toca archivos.**

---

## ⌨️ CLI

```bash
cd ~/ava
./ava.sh
./ava.sh "Give me a C1 speaking challenge about AI."
./ava.sh --nivel C1 --voz
```

Comandos: `/nueva`, `/cuaderno`, `/olvida`, `/progreso`, `/voz`, `/modelo`, `/modelos`,
`/tokens`, `/limpia`, `/salir`.

---

## ⚙️ Configuración

`.env`:

```ini
NVIDIA_API_KEY=nvapi-...
NVIDIA_BASE_URL=https://integrate.api.nvidia.com/v1
AVA_MODEL=nvidia/nemotron-3-ultra-550b-a55b
AVA_LEARNER_LEVEL=B2
# AVA_LEARNER_LANGUAGE=eng   # opcional: código ISO 639-3/639-1 o nombre (por defecto eng)
# AVA_FALLBACKS=...
# AVA_MAX_STEPS=20
# AVA_TIMEOUT=120
# AVA_MAX_TOKENS=8192
```

El perfil y el resultado del test se guardan en `data/app_settings.json`.

---

## 🔒 Seguridad y privacidad

### Escudo activo

- **Credenciales:** `NVIDIA_API_KEY` se redacta de logs, errores y respuestas
  (`nvapi-…`, `Bearer …`, asignaciones `*.KEY=…`, tokens en query). Se elimina
  del entorno del proceso tras cargarla y los subprocesos reciben un entorno
  saneado sin variables de API keys/tokens/contraseñas.
- **Token de la app:** aleatorio por arranque (`secrets.token_urlsafe`), exigido
  en **todas** las rutas `/api/*` (incluidos GET), salvo `/api/health` y el
  soporte público con su propia validación. Comparación en tiempo constante.
- **Navegador:** CSP con nonce para el script inline del token, `X-Content-Type-Options`,
  `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer`, `Permissions-Policy`,
  COOP/CORP, `no-store` en la API y sin cachear el HTML en el service worker.
- **Red:** validación de `Host` contra DNS rebinding, validación de `Origin`
  (CSRF) en escrituras, CORS limitado al origen de soporte, y **bloqueo de bind
  fuera de loopback** salvo `AVA_ALLOW_REMOTE=1`. `NVIDIA_BASE_URL` debe ser HTTPS
  salvo loopback.
- **Robo de datos:** `.env` en `chmod 600` (se ignoran enlaces simbólicos y
  claves no permitidas: solo `NVIDIA_API_KEY`, `NVIDIA_BASE_URL`, `NO_COLOR` y
  `AVA_*`), `data/` en `700`, `ava.db`/ajustes/subidas en `600`, directorio de
  subidas en `700`, escritura atómica de ajustes y `umask 077`.
- **Abuso:** rate limiting por IP en peticiones generales, rutas de IA, subidas,
  modelos y soporte; límites de cuerpo/JSON (solo `application/json`, sin
  `Transfer-Encoding`), rechazo de cuerpos grandes y errores de subida.
- **SSRF:** `fetch_url`/descargas de herramientas solo permiten `http(s)` a
  direcciones públicas (bloquea loopback, LAN, link-local, metadata y
  credenciales en URL), revalidando cada redirección y limitando el tamaño.
- **Landing GitHub Pages:** CSP por meta, sesión en `sessionStorage` (se limpia
  la sesión antigua de `localStorage`), bloqueo temporal tras 5 intentos
  fallidos, PBKDF2-SHA256 con sal por usuario y render escapado.
- **Docker:** `read_only`, `/tmp` en tmpfs `noexec,nosuid`, `cap_drop: ALL`,
  `no-new-privileges`, usuario no root y puerto publicado en `127.0.0.1` por defecto.
- **Auditoría:** `GET /api/security` (requiere token) y tarjeta **Escudo de
  seguridad** en Settings muestran las comprobaciones sin exponer secretos.
- `.env` está en `chmod 600` y fuera de git.
- La llave con la que se montó esto se compartió en un chat: **rótala** en
  <https://build.nvidia.com> y actualiza `.env`.
- La grabación se hace en tu navegador y Ava no guarda el audio.
- Ava no ejecuta shell ni modifica archivos en modo tutor.

Pruebas del escudo:

```bash
python3 -m unittest discover -s tests -v
```

---

## 📁 Estructura

```
ava/
├── app/
│   ├── server.py          # API + SSE + lecciones + placement + speaking
│   ├── desktop.py         # ventana nativa PySide6/Qt WebEngine
│   ├── static/
│   │   ├── index.html
│   │   ├── styles.css
│   │   ├── theme-studio.css
│   │   ├── theme-neon.css  # capa neón + onboarding
│   │   ├── app.js          # chat, sesiones, placement, speaking, progreso
│   │   └── icon-*.png
│   └── Ava.desktop
├── core/
│   ├── lessons.py         # currículo curado de inglés (6 capítulos, 18 sesiones, 72 ejercicios)
│   ├── placement.py       # test de nivel de 10 preguntas (inglés)
│   ├── languages.py       # catálogo ISO 639-3 (7.923 idiomas), búsqueda, alias, voces
│   ├── languages.json     # catálogo compacto [alpha3, nombre, alpha2]
│   ├── curriculum.py      # generación + validación + caché de contenido multilingüe
│   ├── agent.py           # Ava coach (inmersión total en el idioma meta)
│   ├── tutor.py           # retos y evaluación CEFR
│   ├── stt.py             # grabación + transcripción
│   ├── memory.py          # SQLite: chat, cuaderno, sesiones, speaking
│   ├── security.py        # escudo: redacción, permisos, Host/Origin, SSRF, rate limit, auditoría
│   ├── llm.py             # NVIDIA NIM con fallbacks
│   ├── tools.py           # herramientas filtradas a coaching
│   ├── voice.py           # Edge TTS AvaNeural + espeak de respaldo
│   └── config.py
├── vendor/                # SpeechRecognition + edge-tts
├── voices/                # (reservado para muestras/modelos locales)
├── docs/placement.png
├── docs/screenshot.png
├── docs/lesson.png
├── ava.py
├── app.sh                 # lanzador nativo
├── web.sh                 # lanzador web (navegador)
├── install_app.sh
├── ava.sh
├── Dockerfile
├── docker-compose.yml
├── tests/                 # pruebas unitarias del escudo de seguridad
├── data/
├── .env
└── README.md
```

## Requisitos

- Python 3.10+, `requests` (`pip install -r requirements.txt`).
- **PySide6** con Qt WebEngine para la ventana nativa; si falta, `app.sh` abre el navegador.
- `ffplay` (ffmpeg) para reproducir la voz, `parecord`/`arecord` para el micro, `flac`/`ffmpeg` para audio.
- `edge-tts` y SpeechRecognition ya están vendorizados. `espeak-ng` funciona como respaldo.

---

Hecha para que dejes de traducir en tu cabeza y empieces a sonar natural. 🎓
