import React, { useEffect, useRef, useState } from "react";
import {
  BookOpen,
  Check,
  ChefHat,
  Clock3,
  Globe2,
  Heart,
  Sparkles,
  Users,
  X,
} from "lucide-react";
import { Recipe, Profile, State, toggle } from "./types";

export function Photo({ r }: { r: Recipe }) {
  const [failed, setFailed] = useState(false);
  if (!r.image || failed)
    return (
      <div className="placeholder">
        <ChefHat size={54} strokeWidth={1.3} />
      </div>
    );
  return (
    <img
      loading="lazy"
      className="food"
      src={r.image}
      alt=""
      referrerPolicy="no-referrer"
      onError={() => setFailed(true)}
    />
  );
}

export function Meta({ r, demo }: { r: Recipe; demo: boolean }) {
  const Source =
    r.source === "ai" ? Sparkles : r.source === "web" ? Globe2 : BookOpen;
  return (
    <div className="meta">
      <span>
        <Clock3 />
        {r.minutes ? r.minutes + " min" : "Tid saknas"}
      </span>
      {!!r.servings && (
        <span>
          <Users />
          {r.servings} port.
        </span>
      )}
      <span>
        <Source />
        {demo
          ? "Demo"
          : r.source === "ai"
            ? "AI"
            : r.source === "web"
              ? "Webben"
              : "Mealie"}
      </span>
    </div>
  );
}

export function Modal({
  title,
  children,
  close,
}: {
  title: string;
  children: React.ReactNode;
  close: () => void;
}) {
  const ref = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    const el = ref.current!;
    el.showModal();
    document.body.style.overflow = "hidden";
    return () => {
      el.close();
      document.body.style.overflow = "";
    };
  }, []);
  return (
    <dialog
      ref={ref}
      aria-labelledby="modal-heading"
      onCancel={(e) => {
        e.preventDefault();
        close();
      }}
      onClick={(e) => {
        if (e.target === ref.current) close();
      }}
    >
      <div className="sheet">
        <div className="sheet-head">
          <h2 id="modal-heading">{title}</h2>
          <button className="icon" aria-label="Stäng" onClick={close}>
            <X />
          </button>
        </div>
        {children}
      </div>
    </dialog>
  );
}

export function ProfileForm({
  state,
  save,
}: {
  state: State;
  save: (p: Profile) => void;
}) {
  const [p, set] = useState(state.profile);
  const [filter, search] = useState("");
  const [terms, edit] = useState({
    likes: p.likes.join(", "),
    dislikes: p.dislikes.join(", "),
    blocked: p.blocked.join(", "),
  });
  const parse = (v: string) =>
    v
      .split(",")
      .map((x) => x.trim())
      .filter(Boolean);
  return (
    <form
      className="profile"
      onSubmit={(e) => {
        e.preventDefault();
        save({
          ...p,
          likes: parse(terms.likes),
          dislikes: parse(terms.dislikes),
          blocked: parse(terms.blocked),
        });
      }}
    >
      <section className="box stack">
        <h2>Familjens smak</h2>
        <p>Separera flera svar med kommatecken.</p>
        {(
          [
            ["likes", "Det här gillar vi", "Italienskt, kyckling, koriander"],
            ["dislikes", "Helst inte", "Stark mat, oliver"],
            ["blocked", "Uteslut alltid", "Exempelvis jordnöt"],
          ] as const
        ).map(([field, label, eg]) => (
          <label key={field}>
            {label}
            <input
              placeholder={eg}
              value={terms[field]}
              onChange={(e) => edit({ ...terms, [field]: e.target.value })}
            />
          </label>
        ))}
        <small>
          Filtret söker efter orden i receptet och kan missa allergener.
          Kontrollera alltid ingredienserna vid allergi.
        </small>
        <label>
          Antal portioner för AI-recept
          <input
            type="number"
            min={1}
            max={50}
            required
            value={p.servings || ""}
            onChange={(e) => set({ ...p, servings: +e.target.value })}
          />
        </label>
        <button className="primary">
          <Check />
          Spara smakprofil
        </button>
      </section>
      <section className="box stack">
        <h2>Våra favoriter</h2>
        <p>
          Markera några rätter ni gärna äter igen. Favoriter i Mealie räknas
          också.
        </p>
        <input
          type="search"
          aria-label="Sök favoriter"
          placeholder="Sök i receptsamlingen"
          value={filter}
          onChange={(e) => search(e.target.value)}
        />
        <div className="fav-list">
          {state.recipes
            .filter((r) => r.name.toLowerCase().includes(filter.toLowerCase()))
            .map((r) => (
              <button
                type="button"
                className="line"
                key={r.id}
                aria-pressed={p.favorites.includes(r.id) || r.favorite}
                disabled={r.favorite}
                onClick={() =>
                  set({ ...p, favorites: toggle(p.favorites, r.id) })
                }
              >
                <Photo key={r.id} r={r} />
                <span>
                  {r.name}
                  {r.favorite && (
                    <small>Favorit i {state.demo ? "demot" : "Mealie"}</small>
                  )}
                </span>
                <Heart
                  fill={
                    p.favorites.includes(r.id) || r.favorite
                      ? "currentColor"
                      : "none"
                  }
                />
              </button>
            ))}
        </div>
      </section>
    </form>
  );
}

export function Settings({
  state,
  save,
  refresh,
}: {
  state: State;
  save: (p: Profile) => void;
  refresh: () => void;
}) {
  const [p, set] = useState(state.profile);
  return (
    <form
      className="stack"
      onSubmit={(e) => {
        e.preventDefault();
        save(p);
      }}
    >
      <h3>{state.demo ? "Demoläge" : "Ansluten till Mealie"}</h3>
      <p>
        {state.demo
          ? "Alla ändringar sparas lokalt i en separat demo. Ange MEALIE_URL och MEALIE_TOKEN i .env och starta om containern för att använda egna recept."
          : state.recipes.length +
            " recept i biblioteket. Nya recept hämtas vid uppdatering."}
      </p>
      {!!state.skipped.length && (
        <p role="status">
          Kunde inte läsas från Mealie: {state.skipped.join(", ")}. Kontrollera
          recepten där.
        </p>
      )}
      <button type="button" className="secondary" onClick={refresh}>
        Uppdatera recept och kalender
      </button>
      <label>
        Undvik upprepningar i antal dagar
        <input
          type="number"
          min={0}
          max={90}
          required
          value={p.repeat_days}
          onChange={(e) => set({ ...p, repeat_days: +e.target.value })}
        />
      </label>
      <h3>Nya recept</h3>
      <p>
        {state.ai
          ? "Vid nya förslag skickas matpreferenser, upp till åtta favorittitlar och önskemål till OpenAI (" +
            state.model +
            "). API-kostnader kan tillkomma."
          : "Webbsökning och AI kräver Mealie och en OPENAI_API_KEY i .env."}
      </p>
      {(["web", "ai"] as const).map((k) => (
        <label key={k} className="check">
          <input
            type="checkbox"
            disabled={!state.ai}
            checked={state.ai && p[k]}
            onChange={() => set({ ...p, [k]: !p[k] })}
          />
          {k === "web"
            ? "Sök på ICA, Arla och Köket"
            : "Skapa nya recept med AI"}
        </label>
      ))}
      <button className="primary">Spara inställningar</button>
    </form>
  );
}

export function Herbs() {
  return (
    <svg
      className="herbs"
      viewBox="0 0 160 170"
      fill="none"
      stroke="currentColor"
      strokeWidth="2"
      strokeLinecap="round"
      aria-hidden="true"
    >
      <path d="M65 177Q67 96 138 26M82 119Q59 88 60 41M92 93Q118 73 153 83M113 58Q100 36 109 11M73 144Q54 114 20 105" />
      {[
        "M64 85Q25 71 60 28Q73 55 64 85",
        "M81 118Q73 73 91 61Q102 92 81 118",
        "M112 60Q91 37 110 4Q132 35 112 60",
        "M118 51Q118 24 152 14Q146 49 118 51",
        "M92 95Q123 56 158 85Q126 109 92 95",
        "M75 143Q30 151 11 101Q62 102 75 143",
        "M75 141Q90 106 140 118Q113 149 75 141",
      ].map((d) => (
        <path key={d} d={d} />
      ))}
      <path d="M76 141L126 121M124 47l17-18M110 57l-1-39M83 112l8-40M69 137l-43-30M79 130l10-11m12 13 7 3m-75-14-4-10M54 64l9 9M128 81l9 7" />
    </svg>
  );
}
