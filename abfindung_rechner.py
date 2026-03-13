#!/usr/bin/env python3
"""
Abfindungsrechner mit Fünftelregelung und Progressionsvorbehalt (Deutschland)

Berechnet die Einkommensteuerbelastung einer Abfindung unter Berücksichtigung
der Fünftelregelung (§ 34 EStG) und des Progressionsvorbehalts für ALG1 (§ 32b EStG).

HINWEIS: Dieses Skript dient ausschließlich der allgemeinen Information und stellt
keine steuerliche Beratung dar. Alle Angaben ohne Gewähr. Für verbindliche
Berechnungen wenden Sie sich an einen Steuerberater.

Steuerparameter basieren auf dem Steuerjahr 2025 (§ 32a EStG).
Für 2026/2027 sind ggf. aktualisierte Grundfreibeträge zu verwenden.
"""

from dataclasses import dataclass
from typing import Optional


# ─── Einkommensteuer-Parameter 2025 (§ 32a EStG) ───────────────────────────
GRUNDFREIBETRAG = 12_084  # Grundfreibetrag 2025 in EUR
ZONE2_OBERGRENZE = 17_430
ZONE3_OBERGRENZE = 68_430
ZONE4_OBERGRENZE = 277_825
SOLIDARITAETSZUSCHLAG_FREIGRENZE = 18_130  # Freigrenze Soli 2025
SOLIDARITAETSZUSCHLAG_SATZ = 0.055  # 5,5 %
KIRCHENSTEUER_SATZ_BW = 0.08  # 8 % in Baden-Württemberg


def einkommensteuer(zvE: float) -> float:
    """
    Berechnet die tarifliche Einkommensteuer nach § 32a EStG (2025).

    Args:
        zvE: Zu versteuerndes Einkommen in EUR

    Returns:
        Einkommensteuer in EUR (gerundet auf ganze EUR)
    """
    zvE = max(0.0, zvE)

    if zvE <= GRUNDFREIBETRAG:
        return 0.0
    elif zvE <= ZONE2_OBERGRENZE:
        y = (zvE - GRUNDFREIBETRAG) / 10_000
        est = (979.18 * y + 1_400) * y
    elif zvE <= ZONE3_OBERGRENZE:
        z = (zvE - ZONE2_OBERGRENZE) / 10_000
        est = (192.59 * z + 2_397) * z + 966
    elif zvE <= ZONE4_OBERGRENZE:
        est = 0.42 * zvE - 10_602
    else:
        est = 0.45 * zvE - 18_936

    return round(est)


def solidaritaetszuschlag(est: float) -> float:
    """
    Berechnet den Solidaritätszuschlag auf die Einkommensteuer.

    Der Soli entfällt für Singles mit ESt ≤ 18.130 € (2025).
    Oberhalb der Freigrenze gibt es eine Milderungszone.

    Args:
        est: Einkommensteuer in EUR

    Returns:
        Solidaritätszuschlag in EUR
    """
    if est <= SOLIDARITAETSZUSCHLAG_FREIGRENZE:
        return 0.0
    soli = est * SOLIDARITAETSZUSCHLAG_SATZ
    return round(soli, 2)


def kirchensteuer(est: float, kirchenmitglied: bool = False,
                  satz: float = KIRCHENSTEUER_SATZ_BW) -> float:
    """
    Berechnet die Kirchensteuer (optional).

    Args:
        est: Einkommensteuer in EUR
        kirchenmitglied: True, wenn Kirchensteuerpflicht besteht
        satz: Kirchensteuersatz (Standard: 8 % für Baden-Württemberg)

    Returns:
        Kirchensteuer in EUR (0 wenn kein Kirchenmitglied)
    """
    if not kirchenmitglied:
        return 0.0
    return round(est * satz, 2)


def progressionsvorbehalt_steuersatz(zvE_ohne_alg1: float,
                                      alg1_betrag: float) -> float:
    """
    Berechnet den erhöhten Steuersatz durch den Progressionsvorbehalt (§ 32b EStG).

    Args:
        zvE_ohne_alg1: Zu versteuerndes Einkommen ohne ALG1 in EUR
        alg1_betrag: Jahresbetrag ALG1 in EUR

    Returns:
        Effektiver Steuersatz (als Dezimalzahl, z.B. 0.25 = 25 %)
    """
    zvE_fiktiv = zvE_ohne_alg1 + alg1_betrag
    est_fiktiv = einkommensteuer(zvE_fiktiv)

    if zvE_fiktiv <= 0:
        return 0.0

    effektiver_satz = est_fiktiv / zvE_fiktiv
    return effektiver_satz


def steuer_mit_progressionsvorbehalt(zvE_ohne_alg1: float,
                                      alg1_betrag: float) -> float:
    """
    Berechnet die Einkommensteuer auf zvE unter Berücksichtigung
    des Progressionsvorbehalts durch ALG1.

    Args:
        zvE_ohne_alg1: Zu versteuerndes Einkommen ohne ALG1 in EUR
        alg1_betrag: Jahresbetrag ALG1 in EUR

    Returns:
        Einkommensteuer in EUR
    """
    if alg1_betrag <= 0:
        return einkommensteuer(zvE_ohne_alg1)

    eff_satz = progressionsvorbehalt_steuersatz(zvE_ohne_alg1, alg1_betrag)
    return round(eff_satz * zvE_ohne_alg1)


def fuenftelregelung(regulaeres_zvE: float,
                     abfindung: float,
                     alg1_betrag: float = 0.0,
                     kirchenmitglied: bool = False) -> dict:
    """
    Berechnet die Steuer auf eine Abfindung unter Anwendung der
    Fünftelregelung (§ 34 EStG) und berücksichtigt den Progressionsvorbehalt
    durch ALG1 (§ 32b EStG).

    Formel: Steuer(Abfindung) = 5 × [T(W + A/5) − T(W)]

    Args:
        regulaeres_zvE: Reguläres zu versteuerndes Einkommen ohne Abfindung
                        (nach Werbungskosten, Sonderausgaben etc.) in EUR
        abfindung: Abfindungsbetrag in EUR
        alg1_betrag: ALG1-Jahresbetrag (steuerfrei, aber Progressionsvorbehalt)
        kirchenmitglied: True, wenn Kirchensteuerpflicht besteht

    Returns:
        Dictionary mit detaillierten Berechnungsergebnissen
    """
    W = regulaeres_zvE
    A = abfindung

    # Steuer auf reguläres Einkommen (mit Progressionsvorbehalt wenn ALG1)
    T_W = steuer_mit_progressionsvorbehalt(W, alg1_betrag)

    # Steuer auf reguläres Einkommen + 1/5 der Abfindung (mit Progressionsvorbehalt)
    T_W_plus_A5 = steuer_mit_progressionsvorbehalt(W + A / 5, alg1_betrag)

    # Steuer auf Abfindung nach Fünftelregelung
    steuer_abfindung_fuenftel = 5 * (T_W_plus_A5 - T_W)
    steuer_abfindung_fuenftel = max(0.0, steuer_abfindung_fuenftel)

    # Gesamtsteuer (regulär + Abfindung)
    gesamtsteuer_fuenftel = T_W + steuer_abfindung_fuenftel

    # Vergleich: Steuer OHNE Fünftelregelung
    steuer_ohne_fuenftel = steuer_mit_progressionsvorbehalt(W + A, alg1_betrag)

    # Steuerersparnis durch Fünftelregelung
    ersparnis = steuer_ohne_fuenftel - gesamtsteuer_fuenftel

    # Solidaritätszuschlag
    soli_fuenftel = solidaritaetszuschlag(gesamtsteuer_fuenftel)
    soli_ohne_fuenftel = solidaritaetszuschlag(steuer_ohne_fuenftel)

    # Kirchensteuer (optional)
    kist_fuenftel = kirchensteuer(gesamtsteuer_fuenftel, kirchenmitglied)
    kist_ohne_fuenftel = kirchensteuer(steuer_ohne_fuenftel, kirchenmitglied)

    # Effektive Steuerquote auf Abfindung
    eff_quote_fuenftel = (steuer_abfindung_fuenftel / A * 100) if A > 0 else 0
    eff_quote_ohne_fuenftel = ((steuer_ohne_fuenftel - T_W) / A * 100) if A > 0 else 0

    return {
        "eingaben": {
            "regulaeres_zvE": W,
            "abfindung": A,
            "alg1_betrag": alg1_betrag,
            "kirchenmitglied": kirchenmitglied,
        },
        "mit_fuenftelregelung": {
            "steuer_auf_regulaeres_einkommen": T_W,
            "steuer_auf_abfindung": steuer_abfindung_fuenftel,
            "gesamtsteuer": gesamtsteuer_fuenftel,
            "solidaritaetszuschlag": soli_fuenftel,
            "kirchensteuer": kist_fuenftel,
            "gesamtbelastung": gesamtsteuer_fuenftel + soli_fuenftel + kist_fuenftel,
            "eff_steuerquote_abfindung_pct": round(eff_quote_fuenftel, 1),
        },
        "ohne_fuenftelregelung": {
            "gesamtsteuer": steuer_ohne_fuenftel,
            "solidaritaetszuschlag": soli_ohne_fuenftel,
            "kirchensteuer": kist_ohne_fuenftel,
            "gesamtbelastung": steuer_ohne_fuenftel + soli_ohne_fuenftel + kist_ohne_fuenftel,
            "eff_steuerquote_abfindung_pct": round(eff_quote_ohne_fuenftel, 1),
        },
        "vorteil_fuenftelregelung": {
            "ersparnis_einkommensteuer": round(ersparnis),
            "ersparnis_gesamt": round(
                (steuer_ohne_fuenftel + soli_ohne_fuenftel + kist_ohne_fuenftel) -
                (gesamtsteuer_fuenftel + soli_fuenftel + kist_fuenftel)
            ),
        },
    }


def abfindung_berechnen(brutto_monatsgehalt: float,
                        beschaeftigungsjahre: float,
                        faktor: float = 0.86) -> float:
    """
    Berechnet die Abfindungshöhe nach der Standardformel.

    Args:
        brutto_monatsgehalt: Bruttomonatsgehalt in EUR
        beschaeftigungsjahre: Anzahl der Beschäftigungsjahre
        faktor: Abfindungsfaktor (Standard: 0,86)

    Returns:
        Abfindungsbetrag in EUR
    """
    return brutto_monatsgehalt * beschaeftigungsjahre * faktor


@dataclass
class Szenario:
    """Konfiguration für ein Berechnungsszenario."""
    name: str
    brutto_monatsgehalt: float
    beschaeftigungsjahre: float
    abfindungsfaktor: float
    sonstige_einkuenfte_folgejahr: float  # z.B. Teilzeitjob, Kapitaleinkünfte
    alg1_monatlich: float
    alg1_monate: int
    kirchenmitglied: bool = False
    werbungskosten: float = 1_230.0  # Arbeitnehmer-Pauschbetrag 2025


def szenario_berechnen(s: Szenario) -> dict:
    """
    Berechnet das vollständige Steuerszenario für eine Kündigung mit Abfindung.

    Args:
        s: Szenario-Objekt mit allen Eingabeparametern

    Returns:
        Dictionary mit vollständiger Auswertung
    """
    abfindung = abfindung_berechnen(
        s.brutto_monatsgehalt, s.beschaeftigungsjahre, s.abfindungsfaktor
    )
    alg1_jahrlich = s.alg1_monatlich * s.alg1_monate

    # Reguläres zvE im Folgejahr (sonstige Einkünfte abzgl. Werbungskosten)
    regulaeres_zvE = max(
        0,
        s.sonstige_einkuenfte_folgejahr - s.werbungskosten
    )

    ergebnis = fuenftelregelung(
        regulaeres_zvE=regulaeres_zvE,
        abfindung=abfindung,
        alg1_betrag=alg1_jahrlich,
        kirchenmitglied=s.kirchenmitglied,
    )

    ergebnis["szenario_name"] = s.name
    ergebnis["abfindungsbetrag_brutto"] = abfindung
    ergebnis["alg1_jahresbetrag"] = alg1_jahrlich

    mf = ergebnis["mit_fuenftelregelung"]
    soli_anteil_abfindung = (
        mf["solidaritaetszuschlag"] * mf["steuer_auf_abfindung"] / mf["gesamtsteuer"]
        if mf["gesamtsteuer"] > 0 else 0
    )
    ergebnis["netto_abfindung_nach_steuern"] = round(
        abfindung - mf["steuer_auf_abfindung"] - soli_anteil_abfindung
    )

    return ergebnis


def ergebnis_ausgeben(ergebnis: dict) -> None:
    """Gibt das Berechnungsergebnis formatiert aus."""
    print("\n" + "═" * 65)
    print(f"  SZENARIO: {ergebnis.get('szenario_name', 'Unbekannt')}")
    print("═" * 65)

    e = ergebnis["eingaben"]
    print(f"\n  {'EINGABEN':}")
    print(f"  {'─' * 40}")
    print(f"  Reguläres zvE (Folgejahr):    {e['regulaeres_zvE']:>10,.0f} €")
    print(f"  Abfindungsbetrag:             {ergebnis['abfindungsbetrag_brutto']:>10,.0f} €")
    print(f"  ALG1 (Jahresbetrag):          {ergebnis['alg1_jahresbetrag']:>10,.0f} €")
    print(f"  Kirchenmitglied:              {'Ja' if e['kirchenmitglied'] else 'Nein':>10}")

    mf = ergebnis["mit_fuenftelregelung"]
    of = ergebnis["ohne_fuenftelregelung"]
    vt = ergebnis["vorteil_fuenftelregelung"]

    print(f"\n  {'MIT FÜNFTELREGELUNG':}")
    print(f"  {'─' * 40}")
    print(f"  ESt auf reguläres Einkommen:  {mf['steuer_auf_regulaeres_einkommen']:>10,.0f} €")
    print(f"  ESt auf Abfindung:            {mf['steuer_auf_abfindung']:>10,.0f} €")
    print(f"  Einkommensteuer gesamt:       {mf['gesamtsteuer']:>10,.0f} €")
    print(f"  Solidaritätszuschlag:         {mf['solidaritaetszuschlag']:>10,.0f} €")
    if e['kirchenmitglied']:
        print(f"  Kirchensteuer:                {mf['kirchensteuer']:>10,.0f} €")
    print(f"  GESAMTBELASTUNG:              {mf['gesamtbelastung']:>10,.0f} €")
    print(f"  Eff. Steuerquote Abfindung:   {mf['eff_steuerquote_abfindung_pct']:>9.1f} %")

    print(f"\n  {'OHNE FÜNFTELREGELUNG (Vergleich)':}")
    print(f"  {'─' * 40}")
    print(f"  Einkommensteuer gesamt:       {of['gesamtsteuer']:>10,.0f} €")
    print(f"  Solidaritätszuschlag:         {of['solidaritaetszuschlag']:>10,.0f} €")
    if e['kirchenmitglied']:
        print(f"  Kirchensteuer:                {of['kirchensteuer']:>10,.0f} €")
    print(f"  GESAMTBELASTUNG:              {of['gesamtbelastung']:>10,.0f} €")
    print(f"  Eff. Steuerquote Abfindung:   {of['eff_steuerquote_abfindung_pct']:>9.1f} %")

    print(f"\n  {'VORTEIL FÜNFTELREGELUNG':}")
    print(f"  {'─' * 40}")
    print(f"  Steuerersparnis (gesamt):     {vt['ersparnis_gesamt']:>10,.0f} €")
    print(f"  Netto-Abfindung (ca.):        {ergebnis['netto_abfindung_nach_steuern']:>10,.0f} €")
    print("═" * 65 + "\n")


# ─── Beispielszenarien ──────────────────────────────────────────────────────

SZENARIEN = [
    Szenario(
        name="Facharbeiter AUMOVIO Ulm (Faktor 0,86)",
        brutto_monatsgehalt=4_500,
        beschaeftigungsjahre=8,
        abfindungsfaktor=0.86,
        sonstige_einkuenfte_folgejahr=0,
        alg1_monatlich=2_100,   # ca. 60% Netto-Entgelt
        alg1_monate=12,
        kirchenmitglied=False,
    ),
    Szenario(
        name="Ingenieur AUMOVIO Ulm (Faktor 0,86)",
        brutto_monatsgehalt=6_500,
        beschaeftigungsjahre=12,
        abfindungsfaktor=0.86,
        sonstige_einkuenfte_folgejahr=0,
        alg1_monatlich=2_763,   # ALG1 max 2025
        alg1_monate=12,
        kirchenmitglied=False,
    ),
    Szenario(
        name="Facharbeiter – Vergleich Faktor 0,50 (Minimum)",
        brutto_monatsgehalt=4_500,
        beschaeftigungsjahre=8,
        abfindungsfaktor=0.50,
        sonstige_einkuenfte_folgejahr=0,
        alg1_monatlich=2_100,
        alg1_monate=12,
        kirchenmitglied=False,
    ),
    Szenario(
        name="Facharbeiter – Vergleich Faktor 1,00",
        brutto_monatsgehalt=4_500,
        beschaeftigungsjahre=8,
        abfindungsfaktor=1.00,
        sonstige_einkuenfte_folgejahr=0,
        alg1_monatlich=2_100,
        alg1_monate=12,
        kirchenmitglied=False,
    ),
    Szenario(
        name="Ingenieur – mit Kirchensteuer (Baden-Württemberg)",
        brutto_monatsgehalt=6_500,
        beschaeftigungsjahre=12,
        abfindungsfaktor=0.86,
        sonstige_einkuenfte_folgejahr=0,
        alg1_monatlich=2_763,
        alg1_monate=12,
        kirchenmitglied=True,
    ),
]


def vergleich_faktoren(brutto_monatsgehalt: float,
                       beschaeftigungsjahre: float,
                       alg1_monatlich: float,
                       alg1_monate: int,
                       faktoren: list[float] | None = None) -> None:
    """
    Vergleicht verschiedene Abfindungsfaktoren für ein gegebenes Profil.

    Args:
        brutto_monatsgehalt: Bruttomonatsgehalt in EUR
        beschaeftigungsjahre: Beschäftigungsjahre
        alg1_monatlich: Monatlicher ALG1-Betrag in EUR
        alg1_monate: Anzahl der ALG1-Bezugsmonate
        faktoren: Liste der zu vergleichenden Faktoren
    """
    if faktoren is None:
        faktoren = [0.5, 0.75, 0.86, 1.0, 1.25, 1.5]

    alg1_jahrlich = alg1_monatlich * alg1_monate

    print("\n" + "═" * 80)
    print("  FAKTORVERGLEICH: Abfindung bei verschiedenen Faktoren")
    print(f"  Bruttogehalt: {brutto_monatsgehalt:,.0f} €/Monat | "
          f"Betriebszugehörigkeit: {beschaeftigungsjahre:.0f} Jahre | "
          f"ALG1: {alg1_jahrlich:,.0f} €/Jahr")
    print("═" * 80)
    print(f"  {'Faktor':>8} {'Abfindung':>12} {'ESt+Soli (5tel)':>16} "
          f"{'ESt+Soli (ohne)':>16} {'Ersparnis':>12} {'Netto-ca.':>12}")
    print(f"  {'─' * 76}")

    for faktor in faktoren:
        abf = abfindung_berechnen(brutto_monatsgehalt, beschaeftigungsjahre, faktor)
        res = fuenftelregelung(
            regulaeres_zvE=0,
            abfindung=abf,
            alg1_betrag=alg1_jahrlich,
        )
        mf = res["mit_fuenftelregelung"]
        of = res["ohne_fuenftelregelung"]
        vt = res["vorteil_fuenftelregelung"]

        belastung_fuenftel = mf["gesamtsteuer"] + mf["solidaritaetszuschlag"]
        belastung_ohne = of["gesamtsteuer"] + of["solidaritaetszuschlag"]
        netto = abf - mf["steuer_auf_abfindung"]

        marker = " ◄ 0,86" if abs(faktor - 0.86) < 0.001 else ""
        print(f"  {faktor:>8.2f} {abf:>12,.0f} € {belastung_fuenftel:>14,.0f} € "
              f"{belastung_ohne:>14,.0f} € {vt['ersparnis_gesamt']:>10,.0f} € "
              f"{netto:>10,.0f} €{marker}")

    print("═" * 80 + "\n")


if __name__ == "__main__":
    print("\n" + "█" * 65)
    print("  ABFINDUNGSRECHNER MIT FÜNFTELREGELUNG")
    print("  Steueranalyse: Abfindung + ALG1 + Progressionsvorbehalt")
    print("  Steuerjahr: 2025 (§ 32a EStG)")
    print("█" * 65)

    print("\n⚠ HINWEIS: Keine steuerliche Beratung. Angaben ohne Gewähr.")
    print("  Für verbindliche Berechnungen: Steuerberater konsultieren.\n")

    # Alle Szenarien berechnen und ausgeben
    for szenario in SZENARIEN:
        ergebnis = szenario_berechnen(szenario)
        ergebnis_ausgeben(ergebnis)

    # Faktorvergleich für AUMOVIO Facharbeiter-Profil
    vergleich_faktoren(
        brutto_monatsgehalt=4_500,
        beschaeftigungsjahre=8,
        alg1_monatlich=2_100,
        alg1_monate=12,
    )

    # Faktorvergleich für AUMOVIO Ingenieur-Profil
    vergleich_faktoren(
        brutto_monatsgehalt=6_500,
        beschaeftigungsjahre=12,
        alg1_monatlich=2_763,
        alg1_monate=12,
    )
