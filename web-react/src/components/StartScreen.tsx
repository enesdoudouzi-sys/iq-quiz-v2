import { useState } from "react";
import type { Modus, Sprache } from "../api/types";
import { kategorien, type TextSchluessel } from "../i18n";
import { nameGueltig } from "../quizLogik";

interface Props {
  t: (k: TextSchluessel) => string;
  sprache: Sprache;
  onSprache: (s: Sprache) => void;
  onStart: (name: string, modus: Modus, kategorie: string) => void;
  onHighscores: () => void;
  laedt: boolean;
}

export function StartScreen({ t, sprache, onSprache, onStart, onHighscores, laedt }: Props) {
  const [name, setName] = useState("");
  const [kategorie, setKategorie] = useState("alle");
  const verfuegbareKategorien = kategorien(sprache);
  const ok = nameGueltig(name) && !laedt;

  return (
    <div className="flex flex-col gap-4">
      <h1 className="text-center text-3xl font-bold">🧠 {t("titel")}</h1>
      <p className="-mt-3 text-center text-xs text-gray-300">{t("keinIqTest")}</p>
      <div className="flex gap-2">
        {(["de", "en", "tr"] as const).map((s) => (
          <button key={s} onClick={() => onSprache(s)}
            className={`flex-1 rounded-xl p-2 ${sprache === s ? "bg-accent" : "bg-card"}`}>
            {s.toUpperCase()}
          </button>
        ))}
      </div>
      <input
        aria-label={t("name")}
        className="rounded-xl bg-card p-3 outline-none ring-accent focus:ring-2"
        placeholder={t("name")} maxLength={20} value={name}
        onChange={(e) => setName(e.target.value)}
      />
      <label className="flex flex-col gap-1 text-sm">
        <span>{t("kategorie")}</span>
        <select aria-label={t("kategorie")} value={kategorie} onChange={(e) => setKategorie(e.target.value)}
          className="rounded-xl bg-card p-3 outline-none ring-accent focus:ring-2">
          <option value="alle">{t("alleKategorien")}</option>
          {verfuegbareKategorien.map((eintrag) => (
            <option key={eintrag.wert} value={eintrag.wert}>{eintrag.label}</option>
          ))}
        </select>
      </label>
      <button disabled={!ok} onClick={() => onStart(name.trim(), "normal", kategorie)}
        className="rounded-xl bg-ok p-3 font-bold text-bg disabled:opacity-40">
        {laedt ? t("laedt") : t("start")}
      </button>
      <button disabled={!ok} onClick={() => onStart(name.trim(), "daily", "alle")}
        className="rounded-xl bg-accent p-3 font-bold disabled:opacity-40">
        {t("daily")}
      </button>
      <p className="-mt-3 text-center text-xs text-gray-300">{t("dailyHinweis")}</p>
      <button onClick={onHighscores} className="rounded-xl bg-card p-3">{t("bestenliste")}</button>
    </div>
  );
}
