import { useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import {
  ArrowRight,
  ArrowLeftRight,
  BookOpen,
  CalendarDays,
  Check,
  ChevronLeft,
  ChevronRight,
  ClipboardCheck,
  Compass,
  Heart,
  LoaderCircle,
  LockKeyhole,
  LockKeyholeOpen,
  Plus,
  RefreshCw,
  Search,
  Settings2,
  Sparkles,
  Trash2,
  X,
} from "lucide-react";
import "@fontsource-variable/dm-sans/index.css";
import "@fontsource-variable/fraunces/index.css";
import "./styles.css";
import {
  State,
  Recipe,
  Panel,
  Suggestions,
  Profile,
  Vote,
  add,
  api,
  asDate,
  iso,
  shortDate,
  toggle,
  weekday,
  weekNumber,
} from "./types";
import { Photo, Meta, ProfileForm, Settings, Modal, Herbs } from "./ui";

const pages = [
  { name: "Veckan", icon: CalendarDays },
  { name: "Rätt för oss", icon: Compass },
  { name: "Smakprofil", icon: Heart },
];
const today = iso(new Date());
const promptHint = "T.ex. kyckling, max 30 min och gärna matlådor";
function App() {
  const [state, set] = useState<State>();
  const [page, show] = useState(0);
  const [panel, open] = useState<Panel | null>(null);
  const [busy, wait] = useState("");
  const [notice, tell] = useState("");
  const [selected, select] = useState<string[]>([]);
  const [prompt, write] = useState("");
  const [options, offer] = useState<Recipe[]>([]);
  const [searched, mark] = useState(false);
  const [target, pick] = useState(today);
  const [vote, rate] = useState<Vote>({ rating: "", comment: "" });
  const [filter, search] = useState("");
  const [warning, warn] = useState("");
  const [previous, back] = useState<Panel | null>(null);
  async function run(label: string, fn: () => Promise<void>) {
    wait(label);
    tell("");
    try {
      await fn();
    } catch (err) {
      tell(err instanceof Error ? err.message : "Försök igen.");
    } finally {
      wait("");
    }
  }
  async function load(date: string, refresh = false) {
    const next = await api<State>(
      "state?start=" + date + "&refresh=" + refresh,
    );
    set(next);
    if (!state && !next.profile.ready) show(2);
  }
  useEffect(() => {
    void run("Hämtar middagar", () => load(today, true));
  }, []);
  function go(n: number) {
    show(n);
    write("");
    offer([]);
    mark(false);
    warn("");
    search("");
    open(null);
    tell("");
    window.scrollTo(0, 0);
  }
  function close() {
    if (busy) return;
    tell("");
    if (panel?.kind === "detail" && previous) {
      open(previous);
      back(null);
    } else open(null);
  }
  useEffect(() => {
    if (!notice || panel) return;
    const timer = setTimeout(() => tell(""), 9000);
    return () => clearTimeout(timer);
  }, [notice, panel]);
  const toast = notice && (
    <div className="toast" role="status">
      {notice}
      <button
        className="icon"
        aria-label="Stäng meddelande"
        onClick={() => tell("")}
      >
        <X />
      </button>
    </div>
  );
  const loader = busy && (
    <div className="loading" role="status">
      <LoaderCircle className="animate-spin" />
      {busy}…
    </div>
  );
  if (!state)
    return (
      <main className="startup">
        <img src="/tomat.svg" width="56" alt="" />
        <h1>Rätt åt oss</h1>
        {loader || (
          <>
            <p>{notice}</p>
            <button className="primary" onClick={() => location.reload()}>
              Försök igen
            </button>
          </>
        )}
      </main>
    );
  const { week, recipes, profile, demo, feedback } = state;
  const monday = week[0].date,
    sunday = week[6].date;
  const drafts = week.filter((d) => d.draft);
  const editable = week.filter((d) => !d.saved.length && !d.draft?.locked);
  const count = week.filter((d) => d.draft || d.saved.length).length;
  const targetDay = panel?.kind === "choose" ? panel.day : target;
  const changing = panel?.kind === "choose";
  function changeWeek(date: string) {
    void run("Hämtar veckan", () => load(date));
  }
  function choose(day: string) {
    write("");
    offer([]);
    mark(false);
    warn("");
    search("");
    open({ kind: "choose", day });
  }
  function detail(recipe: Recipe, day?: string, candidate = false) {
    back(panel);
    rate(feedback[recipe.id] ?? { rating: "", comment: "" });
    open({ kind: "detail", recipe, day, candidate });
  }
  function confirm(days: string[]) {
    select(days);
    open({ kind: "confirm" });
  }
  function act(path: string, body: unknown, success = "", method = "PUT") {
    void run("Sparar", async () => {
      await api(path, method, body);
      await load(monday);
      open(null);
      back(null);
      tell(success);
    });
  }
  function saveProfile(p: Profile) {
    act("profile", p, "Sparat. Nya förslag tar hänsyn till era val.");
  }
  function draft(day: string, id?: string, lock = false) {
    void run("Uppdaterar veckan", async () => {
      await api("draft", "PUT", { day, recipe_id: id, toggle_lock: lock });
      await load(day);
      if (page !== 0) go(0);
      else open(null);
    });
  }
  function suggest(whole: boolean) {
    void run(whole ? "Planerar veckan" : "Letar efter middagar", async () => {
      const result = await api<Suggestions>("suggest", "POST", {
        day: whole ? monday : targetDay,
        prompt,
        whole,
      });
      if (whole) {
        await load(monday);
        open(null);
        tell(
          result.warnings.join(" ") ||
            "Nytt veckoförslag klart. Välj vilka dagar du vill spara.",
        );
      } else {
        offer(result.options);
        mark(true);
        warn(result.warnings.join(" "));
      }
    });
  }
  function save() {
    void run("Sparar middagar", async () => {
      const payload = drafts
        .filter((d) => selected.includes(d.date))
        .map((d) => ({ day: d.date, recipe_id: d.draft!.recipe.id }));
      const result = await api<{ warnings: string[] }>("save", "POST", payload);
      await load(monday, true);
      open(null);
      tell(
        result.warnings.join(" ") ||
          (demo
            ? "Sparat i demokalendern."
            : "Middagarna är sparade i Mealie."),
      );
    });
  }
  const info = panel?.kind === "detail" ? panel : null;
  const recipe = info?.recipe;
  const active = info?.day && week.find((d) => d.date === info.day);
  const candidates = searched
    ? options
    : recipes.filter(
        (r) =>
          r.name.toLowerCase().includes(filter.toLowerCase()) &&
          (!profile.blocked.length ||
            (r.ingredients.length > 0 &&
              !profile.blocked.some((word) =>
                [r.name, ...r.ingredients, ...r.tags, ...r.steps]
                  .join(" ")
                  .toLowerCase()
                  .includes(word.toLowerCase()),
              ))),
      );
  const picker = (
    <div className="stack">
      {!changing && (
        <label>
          Vilken dag vill du planera?
          <input
            type="date"
            value={target}
            onChange={(e) => {
              pick(e.target.value);
              mark(false);
            }}
          />
        </label>
      )}
      <form
        className="stack"
        onSubmit={(e) => {
          e.preventDefault();
          suggest(false);
        }}
      >
        <label>
          Vad är ni sugna på?
          <textarea
            rows={2}
            placeholder={promptHint}
            maxLength={600}
            value={prompt}
            onChange={(e) => write(e.target.value)}
          />
        </label>
        <button className="primary" disabled={!targetDay}>
          <Sparkles />
          Ge mig förslag
        </button>
      </form>
      {warning && <p role="status">{warning}</p>}
      <div className="flex items-center justify-between gap-2">
        <h3>{searched ? "Förslag för er" : "Receptsamlingen"}</h3>
        {searched && (
          <button
            className="textbtn"
            onClick={() => {
              mark(false);
              warn("");
            }}
          >
            Visa alla recept
          </button>
        )}
      </div>
      {!searched && (
        <div className="search">
          <Search />
          <input
            placeholder="Sök recept"
            type="search"
            value={filter}
            onChange={(e) => search(e.target.value)}
          />
        </div>
      )}
      {!candidates.length && (
        <p>
          Inga träffar. Prova andra önskemål eller uppdatera receptsamlingen i
          inställningarna.
        </p>
      )}
      <div className="results">
        {candidates.map((r) => (
          <button
            key={r.id}
            className="line"
            disabled={!targetDay}
            onClick={() => detail(r, targetDay, true)}
          >
            <Photo r={r} />
            <span>
              {r.name}
              <small>
                {r.minutes ? r.minutes + " min · " : ""}
                {demo
                  ? "Demo"
                  : r.source === "web"
                    ? "Webben"
                    : r.source === "ai"
                      ? "AI"
                      : "Mealie"}
              </small>
              {r.reason && <small>{r.reason}</small>}
            </span>
            <ChevronRight />
          </button>
        ))}
      </div>
    </div>
  );
  const dateRange =
    (asDate(monday).getMonth() === asDate(sunday).getMonth()
      ? asDate(monday).getDate()
      : shortDate(monday)) +
    "–" +
    asDate(sunday).toLocaleDateString("sv-SE", {
      day: "numeric",
      month: "long",
      year: "numeric",
    });
  return (
    <>
      <header>
        <div className="wrap top">
          <button className="brand" onClick={() => go(0)}>
            <img alt="" src="/tomat.svg" />
            Rätt åt oss
          </button>
          <nav>
            {pages.map(({ name, icon: Icon }, i) => (
              <button
                key={name}
                onClick={() => go(i)}
                aria-current={page === i ? "page" : undefined}
              >
                <Icon />
                {name}
              </button>
            ))}
          </nav>
          <div className="status">
            <button
              className="badge"
              onClick={() => open({ kind: "settings" })}
            >
              <i className={demo ? "demo" : ""} />
              {demo ? "Demoläge" : "Mealie"}
            </button>
            <button
              className="icon"
              aria-label="Inställningar"
              onClick={() => open({ kind: "settings" })}
            >
              <Settings2 />
            </button>
          </div>
        </div>
      </header>
      <main className="wrap">
        {page === 0 ? (
          <>
            <div className="intro">
              <div>
                <h1>
                  Veckans middagar
                  <svg viewBox="0 0 34 36" aria-hidden="true">
                    <path
                      d="M5 19 9 5M14 24 26 12M18 32 31 30"
                      stroke="currentColor"
                      strokeWidth="3.5"
                      strokeLinecap="round"
                    />
                  </svg>
                </h1>
                <div className="week-controls">
                  <button
                    className="icon"
                    aria-label="Föregående vecka"
                    onClick={() => changeWeek(add(monday, -7))}
                  >
                    <ChevronLeft />
                  </button>
                  <span>Vecka {weekNumber(monday)}</span>
                  <button
                    className="icon"
                    aria-label="Nästa vecka"
                    onClick={() => changeWeek(add(monday, 7))}
                  >
                    <ChevronRight />
                  </button>
                  <span className="range">{dateRange}</span>
                </div>
              </div>
              <div className="actions">
                <button
                  className="secondary"
                  disabled={!drafts.length}
                  onClick={() => confirm(drafts.map((d) => d.date))}
                >
                  <ClipboardCheck />
                  {demo ? "Spara vecka" : "Spara i Mealie"}
                </button>
                <button
                  className="primary"
                  disabled={!editable.length}
                  onClick={() => {
                    write("");
                    open({ kind: "plan" });
                  }}
                >
                  <Sparkles />
                  Planera veckan
                </button>
              </div>
            </div>
            {!(today >= monday && today <= sunday) && (
              <button
                className="textbtn mb-4"
                onClick={() => changeWeek(today)}
              >
                Till den här veckan
              </button>
            )}
            <div className="days">
              {week.map(({ date, saved, draft: d }) => {
                const r = saved[0] ?? d?.recipe;
                const day = weekday(date);
                return (
                  <article
                    className={
                      "card" +
                      (r ? "" : " empty") +
                      (date === today ? " today" : "")
                    }
                    key={date}
                  >
                    <div className="cardhead">
                      <div>
                        <strong>{day}</strong>
                        <span>{shortDate(date)}</span>
                        {today === date && <b>Idag</b>}
                      </div>
                      {d && (
                        <div className="tools">
                          {!d.locked && (
                            <button
                              className="icon"
                              title={"Byt middag på " + day.toLowerCase()}
                              onClick={() => choose(date)}
                            >
                              <ArrowLeftRight />
                            </button>
                          )}
                          <button
                            className={"icon" + (d.locked ? " locked" : "")}
                            title={
                              (d.locked ? "Lås upp " : "Lås ") +
                              day.toLowerCase()
                            }
                            onClick={() => draft(date, undefined, true)}
                          >
                            {d.locked ? <LockKeyhole /> : <LockKeyholeOpen />}
                          </button>
                        </div>
                      )}
                      {!!saved.length && (
                        <span className="saved">
                          <Check />
                          Sparad
                        </span>
                      )}
                    </div>
                    {r ? (
                      <button className="meal" onClick={() => detail(r, date)}>
                        <div className="image">
                          <Photo key={r.id} r={r} />
                          {(r.favorite ||
                            profile.favorites.includes(r.id) ||
                            feedback[r.id]?.rating === "Favorit") && (
                            <span className="fav">
                              <Heart fill="currentColor" />
                            </span>
                          )}
                        </div>
                        <div className="caption">
                          <h3>{r.name}</h3>
                          <Meta r={r} demo={demo} />
                        </div>
                      </button>
                    ) : (
                      <button
                        className="emptybutton"
                        onClick={() => choose(date)}
                      >
                        <span>
                          <Plus />
                        </span>
                        Välj middag
                      </button>
                    )}
                    {saved.slice(1).map((s) => (
                      <button
                        className="textbtn mx-4 mb-3"
                        key={s.id}
                        onClick={() => detail(s, date)}
                      >
                        + {s.name}
                      </button>
                    ))}
                  </article>
                );
              })}
              <section className="summary">
                <Herbs />
                <BookOpen size={26} />
                <h2>Veckans meny</h2>
                <p>{count} av 7 middagar valda</p>
                <div className="meter">
                  {week.map((d) => (
                    <span
                      key={d.date}
                      className={d.draft || d.saved.length ? "filled" : ""}
                    />
                  ))}
                </div>
                <button
                  disabled={!editable.length}
                  onClick={() =>
                    choose(
                      editable.find((d) => !d.draft)?.date ?? editable[0].date,
                    )
                  }
                >
                  Hitta inspiration <ArrowRight />
                </button>
              </section>
            </div>
          </>
        ) : page === 1 ? (
          <section className="discover">
            <h1>Rätt för oss</h1>
            <p className="mt-2 mb-6">Hitta en middag som passar just er.</p>
            <div className="box">{picker}</div>
          </section>
        ) : (
          <>
            <h1 className="mb-6">Smakprofil</h1>
            {!profile.ready && (
              <p className="mb-5">
                Börja med att välja några favoriter och berätta vad ni gillar.
              </p>
            )}
            <ProfileForm
              key={JSON.stringify(profile)}
              state={state}
              save={saveProfile}
            />
          </>
        )}
      </main>
      {panel && (
        <Modal
          key={panel.kind}
          title={
            panel.kind === "settings"
              ? "Inställningar"
              : panel.kind === "confirm"
                ? "Spara middagar"
                : panel.kind === "plan"
                  ? "Planera veckan"
                  : panel.kind === "choose"
                    ? weekday(panel.day) + " " + shortDate(panel.day)
                    : (recipe?.name ?? "Recept")
          }
          close={close}
        >
          {panel.kind === "settings" && (
            <Settings
              state={state}
              save={saveProfile}
              refresh={() =>
                void run("Hämtar recept", async () => {
                  await load(monday, true);
                  open(null);
                  tell("Recept och kalender uppdaterade.");
                })
              }
            />
          )}
          {panel.kind === "choose" && picker}
          {panel.kind === "plan" && (
            <div className="stack">
              <p>
                Du får nya förslag för {editable.length} dagar. Låsta förslag
                och sparade middagar ligger kvar.
              </p>
              <label>
                Önskemål för veckan
                <textarea
                  rows={3}
                  value={prompt}
                  onChange={(e) => write(e.target.value)}
                  maxLength={600}
                  placeholder="T.ex. snabba vardagsrätter med mycket grönsaker"
                />
              </label>
              <small>
                {state.ai
                  ? "En hel vecka innehåller normalt fem egna och två nya recept om båda källorna är valda."
                  : "Vi utgår från " +
                    (demo ? "demorecepten." : "era recept i Mealie.")}
              </small>
              <button className="primary" onClick={() => suggest(true)}>
                <Sparkles />
                Skapa veckoförslag
              </button>
            </div>
          )}
          {panel.kind === "confirm" && (
            <div className="stack">
              <p>
                {demo
                  ? "Middagarna sparas bara i demokalendern."
                  : "Nya recept importeras och valda datum bokas i Mealie. Kontrollera ingredienserna innan du sparar."}
              </p>
              <div>
                {drafts.map((d) => (
                  <label className="check confirm" key={d.date}>
                    <input
                      type="checkbox"
                      checked={selected.includes(d.date)}
                      onChange={() => select(toggle(selected, d.date))}
                    />
                    <span>
                      <small>
                        {weekday(d.date)} {shortDate(d.date)}
                      </small>
                      {d.draft!.recipe.name}
                    </span>
                  </label>
                ))}
              </div>
              <button
                className="primary"
                disabled={!selected.length}
                onClick={save}
              >
                <Check />
                Spara {selected.length}{" "}
                {selected.length === 1 ? "middag" : "middagar"}
              </button>
            </div>
          )}
          {info && recipe && (
            <div className="stack detail">
              <div className="image">
                <Photo r={recipe} />
              </div>
              <Meta r={recipe} demo={demo} />
              {recipe.reason && <p>{recipe.reason}</p>}
              {/^https?:\/\//i.test(recipe.url) && (
                <a target="_blank" rel="noreferrer" href={recipe.url}>
                  Öppna originalreceptet ↗
                </a>
              )}
              {info.candidate &&
                info.day &&
                feedback[recipe.id]?.rating !== "Aldrig igen" && (
                  <button
                    className="primary"
                    onClick={() => draft(info.day!, recipe.id)}
                  >
                    <Plus />
                    Välj till {weekday(info.day).toLowerCase()}{" "}
                    {shortDate(info.day)}
                  </button>
                )}
              {!info.candidate && active && active.draft && (
                <div className="flex flex-wrap gap-2">
                  <button
                    className="primary grow"
                    onClick={() => confirm([active.date])}
                  >
                    <Check />
                    Spara middag
                  </button>
                  {!active.draft.locked && (
                    <>
                      <button
                        className="secondary"
                        onClick={() => choose(active.date)}
                      >
                        <RefreshCw />
                        Byt
                      </button>
                      <button
                        className="icon"
                        aria-label="Ta bort förslag"
                        onClick={() => draft(active.date)}
                      >
                        <Trash2 />
                      </button>
                    </>
                  )}
                </div>
              )}
              {!!recipe.ingredients.length && (
                <>
                  <h3>Ingredienser</h3>
                  <ul>
                    {recipe.ingredients.map((s, i) => (
                      <li key={i}>{s}</li>
                    ))}
                  </ul>
                </>
              )}
              {!!recipe.steps.length && (
                <>
                  <h3>Gör så här</h3>
                  <ol>
                    {recipe.steps.map((s, i) => (
                      <li key={i}>{s}</li>
                    ))}
                  </ol>
                </>
              )}
              {recipes.some((r) => r.id === recipe.id) && (
                <>
                  <h3>Vad tyckte ni?</h3>
                  <div className="flex flex-wrap gap-2">
                    {["Favorit", "Gott", "Sådär", "Aldrig igen"].map((v) => (
                      <button
                        key={v}
                        className="chip"
                        aria-pressed={vote.rating === v}
                        onClick={() => rate({ ...vote, rating: v })}
                      >
                        {v}
                      </button>
                    ))}
                  </div>
                  <input
                    aria-label="Kommentar"
                    placeholder="En kommentar (valfritt)"
                    maxLength={500}
                    value={vote.comment}
                    onChange={(e) => rate({ ...vote, comment: e.target.value })}
                  />
                  <button
                    className="secondary"
                    disabled={!vote.rating}
                    onClick={() =>
                      act("feedback/" + recipe.id, vote, "Omdömet är sparat.")
                    }
                  >
                    Spara omdöme
                  </button>
                </>
              )}
            </div>
          )}
          {toast}
          {loader}
        </Modal>
      )}
      {!panel && (
        <>
          {toast}
          {loader}
        </>
      )}
    </>
  );
}
createRoot(document.getElementById("root")!).render(<App />);
