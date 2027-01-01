# 🍅 Rätt åt oss

**Familjens smak. Veckans middagar.** En mobilanpassad middagsplanerare på svenska som arbetar tillsammans med [Mealie](https://mealie.io/). Planera en dag eller en hel vecka, lås favoriter och välj vilka middagar som ska sparas i Mealie.

![Veckovy med exempelrecept](docs/vecka.jpg)

## Prova på två minuter

Docker Compose hämtar den färdiga avbilden `ghcr.io/binbin2000/ratt-at-oss:latest` för Linux på AMD64 eller ARM64. För en ny installation räcker det med Compose-filen och en eventuell `.env`. Kör följande i en ny mapp på hemservern.

```sh
curl -fsSLO https://raw.githubusercontent.com/binbin2000/ratt-at-oss/main/compose.yaml
curl -fsSLO https://raw.githubusercontent.com/binbin2000/ratt-at-oss/main/.env.example
docker compose pull
docker compose up -d
```

**Om GHCR nekar hämtning** kan paketet vara privat även om källkoden är offentlig. Logga i så fall in med `docker login ghcr.io -u DITT_GITHUB_NAMN` och ange en [personlig token av typen classic med läsrättigheten `read:packages`](https://docs.github.com/en/packages/working-with-a-github-packages-registry/working-with-the-container-registry) vid lösenordsfrågan. Kontot måste ha läsrättighet till paketet. Kör sedan de två Docker-kommandona igen. Lägg aldrig GitHub-token i appens `.env`.

Öppna [appen på den här datorn](http://127.0.0.1:8800). Utan inställningar startar en separat demo med tio recept och en lokal kalender. Inga nycklar behövs. Demobilderna hämtas från Unsplash. Om nätverket saknas visas en symbol i stället.

1. Öppna **Smakprofil**, välj några favoriter och skriv vad ni gillar eller vill undvika.
2. Välj **Planera veckan** för att fylla veckan eller **Rätt för oss** för en viss dag. Prova att skriva *pasta utan svamp, max 30 minuter*.
3. Tryck på ett kort för att se receptet. Lås rätter du vill behålla och byt ut andra med pilarna.
4. Välj **Spara vecka** i demot eller **Spara i Mealie** med en anslutning. Kryssa för de dagar du vill spara. Alla andra förslag ligger kvar som utkast.
5. Öppna receptet efter middagen och lämna ett omdöme. **Aldrig igen** tar bort rätten från kommande automatiska förslag. Du kan ändra ditt omdöme i receptsamlingen.

<p>
  <img src="docs/mobil.jpg" width="300" alt="Middagar på mobil">
  <img src="docs/recept.jpg" width="300" alt="Receptkort med ingredienser på mobil">
</p>

## Anslut familjens Mealie

Kopiera `.env.example` till `.env` om du inte redan har en egen konfiguration. Skapa en [API-nyckel i Mealie](https://mealie.io/documentation/getting-started/api-usage/) för en användare som får skapa recept och planera middagar i rätt hushåll. Redigera `.env` lokalt och håll nycklarna hemliga.

| Variabel | Användning |
| --- | --- |
| `MEALIE_URL` | Basadress utan `/api`, exempelvis `http://192.168.1.20:9925`. Adressen måste fungera från containern. |
| `MEALIE_TOKEN` | Användarens API-nyckel utan prefixet Bearer. |
| `OPENAI_API_KEY` | Valfri. Aktiverar sökning på webben och AI-skapade recept. |
| `OPENAI_MODEL` | Standard är `gpt-5.4-mini`. Modellen behöver stöd för webbsökning och strukturerade svar. |
| `BIND_ADDRESS` | Standard är `127.0.0.1`. För mobilåtkomst anger du hemserverns lokala IP-adress. |
| `PORT` | Standard är `8800`. |
| `IMAGE_TAG` | Standard är `latest`. För en specifik version använder du `sha-` följt av hela publicerade Git-commitens SHA. |
| `TZ` | Standard är `Europe/Stockholm`. |

Kör `docker compose up -d` efter ändringar. För mobilåtkomst öppnar du exempelvis `http://192.168.1.20:8800` på samma hemnät. Använd hemserverns riktiga IP-adress. `localhost` inuti appcontainern avser appen själv.

**Använd bara på ett betrott nät.** Appen delar en familjeprofil och har ingen egen inloggning. Alla med åtkomst kan läsa recept, ändra profil, använda anslutna tjänster och skriva till det konfigurerade Mealie-hushållet. Exponera inte porten mot internet.

## Så väljs middagarna

- Mealie står för recept och kalender. Appen läser recept, kategorier, taggar, favoriter och betyg. Första inläsningen kan ta tid. Under **Inställningar** kan du uppdatera biblioteket manuellt.
- Lokal rangordning väger in smakprofil, omdömen, önskemål och de senaste 14 dagarnas planering före veckan. Den lokala sökningen tolkar nyckelord, enkla uteslutningar (*utan svamp och lök*) och tid i minuter eller timmar. Enstaka dagar ger upp till tre alternativ.
- Med båda externa källorna påslagna eftersträvar en tom sjudagarsvecka fem egna recept, ett webbrecept och ett AI-recept. Vid avbrott används egna recept så långt de räcker. Du kan slå av källorna var för sig.
- [OpenAI Responses API](https://developers.openai.com/api/docs/guides/tools-web-search) får matpreferenser, upp till åtta favorittitlar, önskat antal portioner och fritext när externa förslag efterfrågas. Anrop kan kosta pengar. Webbsökningen är begränsad till ICA, Arla och Köket. Mealie förhandsgranskar länkar innan de visas.
- **Kontrollera alltid recept vid allergi.** Filtret matchar ord och kan missa synonymer eller sammansatta ingredienser. Granska även AI-receptens mängder och tillagning.
- Först efter bekräftelse importeras nya recept och varje vald dag bokas som middag. Dagar som redan har middag lämnas ifred. Om importen lyckas men kalendern inte svarar sparas en referens så att du kan försöka igen. Ändra redan sparade middagar i Mealie.

## Uppdatering och publicering

Om du tidigare byggde lokalt, byt till den nya `compose.yaml` i samma projektmapp och behåll `.env`. Projektnamnet, tjänsten och datavolymen är oförändrade. För att hämta en uppdatering kör du följande.

```sh
docker compose pull
docker compose up -d
docker compose ps
```

För att gå tillbaka till en tidigare avbild, sätt `IMAGE_TAG` i `.env` till en tidigare publicerad [tagg i GHCR](https://github.com/users/binbin2000/packages/container/package/ratt-at-oss) och kör samma kommandon. Säkerhetskopiera familjens data inför uppgraderingar.

[GitHub Actions](https://github.com/binbin2000/ratt-at-oss/actions/workflows/ghcr.yml) kör testerna, bygger avbilden och publicerar en tagg för respektive commit. Arbetsflödet hämtar sedan avbilden med Compose och kontrollerar att webbappen och API:t svarar. Bara en godkänd körning på `main` uppdaterar `latest`. Grenar under `preview/` får egna SHA-taggar. Arbetsflödet går även att starta manuellt. GitHubs inbyggda `GITHUB_TOKEN` används för publiceringen.

## Drift och utveckling

Vill du bygga från källkod i ett klonat repo använder du `docker compose -f compose.yaml -f compose.build.yaml up -d --build`. Det ger den lokala avbilden `ratt-at-oss:local` och använder samma data som den vanliga installationen.

Appen består av React, TypeScript och Tailwind CSS samt FastAPI och SQLite i en container. Volymen `family` innehåller profilen, omdömen, utkast, cache och importhistorik. Demot och varje Mealie-adress har separata databaser. Säkerhetskopiera volymen före flytt eller byte av hushåll. `docker compose down` behåller volymen. Visa loggar med `docker compose logs -f app`.

Testad mot Mealie 3.33.0. Du kan kontrollera din egen versions API på `/docs`. Vid anslutningsfel kontrollerar du först adress, nätverk och nyckel. Om en källsida inte går att tolka väljs ett annat recept.

För lokal utveckling behövs Python 3.12 och Node 22. Från projektroten på Linux eller macOS kör du följande.

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r backend/requirements.txt pytest
python -m pytest -q backend/tests
cd frontend
npm ci
npm run build
npx playwright install chromium
npx playwright test
cd ..
python -m uvicorn backend.app.main:app --port 8800
```

Mobiltestet startar ett eget demo-API med tillfällig databas. Vid gränssnittsutveckling kan du även köra `npm run dev` i katalogen `frontend` med backend på port 8800. Docker Compose läser `.env` automatiskt. Vid direktstart av Python används processens miljövariabler.
