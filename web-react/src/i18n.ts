import type { Sprache } from "./api/types";

// Alle Texte der Oberfläche in drei Sprachen. Die Fragen selbst übersetzt der Server.
const TEXTE = {
  de: {
    titel: "IQ Quiz", name: "Dein Name", start: "Quiz starten", daily: "📅 Tagesquiz",
    kategorie: "Kategorie", alleKategorien: "Alle Kategorien",
    keinIqTest: "Unterhaltungsspiel – kein wissenschaftlicher IQ-Test.",
    dailyHinweis: "Das Tagesquiz nutzt für alle dieselben Fragen.",
    bestenliste: "🏆 Bestenliste", laedt: "Lädt…", frage: "Frage", richtig: "✅ Richtig!",
    falsch: "❌ Leider falsch", zeitAus: "⏱ Zeit abgelaufen", weiter: "Weiter",
    nochmal: "Nochmal versuchen – Doppelte Chance!", ergebnis: "Dein Ergebnis",
    eintragen: "In Bestenliste eintragen", gespeichert: "✔ Gespeichert", neu: "Nochmal spielen",
    zurueck: "Zurück", alle: "Gesamt", woche: "Woche", heute: "Heute", leer: "Noch keine Einträge",
    telefon: "Dein Telefonjoker meint:", publikum: "Das Publikum stimmt ab:",
  },
  en: {
    titel: "IQ Quiz", name: "Your name", start: "Start quiz", daily: "📅 Daily quiz",
    kategorie: "Category", alleKategorien: "All categories",
    keinIqTest: "For entertainment only – not a scientific IQ test.",
    dailyHinweis: "The daily quiz uses the same questions for everyone.",
    bestenliste: "🏆 Leaderboard", laedt: "Loading…", frage: "Question", richtig: "✅ Correct!",
    falsch: "❌ Wrong", zeitAus: "⏱ Time's up", weiter: "Next",
    nochmal: "Try again – double chance!", ergebnis: "Your result",
    eintragen: "Add to leaderboard", gespeichert: "✔ Saved", neu: "Play again",
    zurueck: "Back", alle: "All time", woche: "Week", heute: "Today", leer: "No entries yet",
    telefon: "Your phone-a-friend says:", publikum: "The audience votes:",
  },
  tr: {
    titel: "IQ Quiz", name: "Adın", start: "Quiz'i başlat", daily: "📅 Günlük quiz",
    kategorie: "Kategori", alleKategorien: "Tüm kategoriler",
    keinIqTest: "Eğlence amaçlıdır – bilimsel bir IQ testi değildir.",
    dailyHinweis: "Günlük quiz herkes için aynı soruları kullanır.",
    bestenliste: "🏆 Sıralama", laedt: "Yükleniyor…", frage: "Soru", richtig: "✅ Doğru!",
    falsch: "❌ Yanlış", zeitAus: "⏱ Süre doldu", weiter: "Devam",
    nochmal: "Tekrar dene – çift şans!", ergebnis: "Sonucun",
    eintragen: "Sıralamaya ekle", gespeichert: "✔ Kaydedildi", neu: "Tekrar oyna",
    zurueck: "Geri", alle: "Tüm zamanlar", woche: "Hafta", heute: "Bugün", leer: "Henüz kayıt yok",
    telefon: "Telefon jokerin diyor ki:", publikum: "Seyirci oyluyor:",
  },
} satisfies Record<Sprache, Record<string, string>>;

const KATEGORIEN = {
  de: {
    "Allgemeinwissen": "Allgemeinwissen",
    "Deutschland & Europa": "Deutschland & Europa",
    "Essen & Trinken": "Essen & Trinken",
    "Film & TV": "Film & TV",
    "Geographie": "Geographie",
    "Geschichte": "Geschichte",
    "Konzentration": "Konzentration",
    "Kunst & Literatur": "Kunst & Literatur",
    "Körper & Gesundheit": "Körper & Gesundheit",
    "Logik & Zahlenfolgen": "Logik & Zahlenfolgen",
    "Mathematik": "Mathematik",
    "Musik": "Musik",
    "Sport": "Sport",
    "Technik & Computer": "Technik & Computer",
    "Tiere & Natur": "Tiere & Natur",
    "Weltraum": "Weltraum",
    "Wissenschaft": "Wissenschaft",
  },
  en: {
    "Allgemeinwissen": "General knowledge",
    "Deutschland & Europa": "Germany & Europe",
    "Essen & Trinken": "Food & drink",
    "Film & TV": "Film & TV",
    "Geographie": "Geography",
    "Geschichte": "History",
    "Konzentration": "Concentration",
    "Kunst & Literatur": "Arts & literature",
    "Körper & Gesundheit": "Body & health",
    "Logik & Zahlenfolgen": "Logic & number sequences",
    "Mathematik": "Mathematics",
    "Musik": "Music",
    "Sport": "Sports",
    "Technik & Computer": "Technology & computers",
    "Tiere & Natur": "Animals & nature",
    "Weltraum": "Space",
    "Wissenschaft": "Science",
  },
  tr: {
    "Allgemeinwissen": "Genel kültür",
    "Deutschland & Europa": "Almanya ve Avrupa",
    "Essen & Trinken": "Yiyecek ve içecek",
    "Film & TV": "Film ve TV",
    "Geographie": "Coğrafya",
    "Geschichte": "Tarih",
    "Konzentration": "Konsantrasyon",
    "Kunst & Literatur": "Sanat ve edebiyat",
    "Körper & Gesundheit": "Vücut ve sağlık",
    "Logik & Zahlenfolgen": "Mantık ve sayı dizileri",
    "Mathematik": "Matematik",
    "Musik": "Müzik",
    "Sport": "Spor",
    "Technik & Computer": "Teknoloji ve bilgisayar",
    "Tiere & Natur": "Hayvanlar ve doğa",
    "Weltraum": "Uzay",
    "Wissenschaft": "Bilim",
  },
} satisfies Record<Sprache, Record<string, string>>;

export type TextSchluessel = keyof typeof TEXTE.de;

export function texte(sprache: Sprache) {
  return (schluessel: TextSchluessel) => TEXTE[sprache][schluessel];
}

export function kategorien(sprache: Sprache) {
  const labels = KATEGORIEN[sprache] as Record<string, string>;
  return Object.keys(KATEGORIEN.de).map((wert) => ({
    wert,
    label: labels[wert] ?? wert,
  }));
}

export function gespeicherteSprache(): Sprache {
  try {
    const s = localStorage.getItem("iq_lang");
    if (s === "de" || s === "en" || s === "tr") return s;
  } catch { /* privater Modus */ }
  const b = navigator.language.slice(0, 2);
  return b === "tr" ? "tr" : b === "de" ? "de" : "en";
}

export function spracheMerken(s: Sprache) {
  try { localStorage.setItem("iq_lang", s); } catch { /* egal */ }
}
