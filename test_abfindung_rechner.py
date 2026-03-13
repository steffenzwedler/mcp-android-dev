"""
Tests für den Abfindungsrechner (abfindung_rechner.py).

Testet die Kernfunktionen:
- Einkommensteuerberechnung (§ 32a EStG)
- Fünftelregelung (§ 34 EStG)
- Progressionsvorbehalt für ALG1 (§ 32b EStG)
- Abfindungsberechnung
"""

import pytest
from abfindung_rechner import (
    abfindung_berechnen,
    einkommensteuer,
    fuenftelregelung,
    progressionsvorbehalt_steuersatz,
    szenario_berechnen,
    solidaritaetszuschlag,
    kirchensteuer,
    GRUNDFREIBETRAG,
    Szenario,
)


class TestEinkommensteuer:
    """Tests für die Einkommensteuerberechnung nach § 32a EStG."""

    def test_unter_grundfreibetrag_null(self):
        """Einkommen unterhalb des Grundfreibetrags → Steuer = 0."""
        assert einkommensteuer(0) == 0
        assert einkommensteuer(5_000) == 0
        assert einkommensteuer(GRUNDFREIBETRAG) == 0

    def test_zone2_steuer_positiv(self):
        """Einkommen in Zone 2 → positive Steuer."""
        est = einkommensteuer(15_000)
        assert est > 0

    def test_zone3_steuer(self):
        """Einkommen in Zone 3 (hoher Mittelbereich) → plausible Steuer."""
        est = einkommensteuer(40_000)
        assert est > 0
        # Grobe Plausibilitätsprüfung: ca. 7.000–9.000 € für 40.000 € zvE
        assert 6_000 < est < 11_000

    def test_zone4_spitzensteuersatz(self):
        """Einkommen im Spitzensteuersatzbereich (42 %)."""
        zvE = 100_000
        est = einkommensteuer(zvE)
        # 42 % Grenzsteuersatz: ESt ≈ 0.42 × 100.000 - 10.602 = 31.398 €
        expected = 0.42 * zvE - 10_602
        assert abs(est - expected) < 5

    def test_zone5_reichensteuersatz(self):
        """Einkommen im Reichensteuersatzbereich (45 %)."""
        zvE = 300_000
        est = einkommensteuer(zvE)
        # 45 %: ESt ≈ 0.45 × 300.000 - 18.936 = 116.064 €
        expected = 0.45 * zvE - 18_936
        assert abs(est - expected) < 5

    def test_negativer_betrag_wird_null(self):
        """Negatives zvE → Steuer = 0."""
        assert einkommensteuer(-1_000) == 0

    def test_progressiver_anstieg(self):
        """Einkommensteuer steigt progressiv."""
        est_30k = einkommensteuer(30_000)
        est_60k = einkommensteuer(60_000)
        est_90k = einkommensteuer(90_000)
        assert est_30k < est_60k < est_90k
        # Progressivität: Steuer sollte überproportional steigen
        assert (est_60k / 60_000) > (est_30k / 30_000)


class TestSolidaritaetszuschlag:
    """Tests für den Solidaritätszuschlag."""

    def test_unter_freigrenze_kein_soli(self):
        """Unter der Freigrenze kein Solidaritätszuschlag."""
        assert solidaritaetszuschlag(0) == 0
        assert solidaritaetszuschlag(10_000) == 0

    def test_ueber_freigrenze_soli_vorhanden(self):
        """Über der Freigrenze wird Soli berechnet."""
        soli = solidaritaetszuschlag(30_000)
        assert soli > 0
        assert abs(soli - 30_000 * 0.055) < 1


class TestKirchensteuer:
    """Tests für die Kirchensteuerberechnung."""

    def test_kein_kirchenmitglied(self):
        """Kein Kirchenmitglied → keine Kirchensteuer."""
        assert kirchensteuer(10_000, kirchenmitglied=False) == 0

    def test_kirchenmitglied_bw(self):
        """Kirchenmitglied in BW → 8 % der ESt."""
        kist = kirchensteuer(10_000, kirchenmitglied=True, satz=0.08)
        assert abs(kist - 800) < 1

    def test_kirchenmitglied_sonstige(self):
        """Kirchenmitglied in anderen Ländern → 9 % der ESt."""
        kist = kirchensteuer(10_000, kirchenmitglied=True, satz=0.09)
        assert abs(kist - 900) == 0


class TestProgressionsvorbehalt:
    """Tests für den Progressionsvorbehalt (ALG1)."""

    def test_ohne_alg1_kein_progressionsvorbehalt(self):
        """Ohne ALG1 kein erhöhter Steuersatz."""
        satz = progressionsvorbehalt_steuersatz(40_000, 0)
        eff = einkommensteuer(40_000) / 40_000
        assert abs(satz - eff) < 0.01

    def test_mit_alg1_hoeher_steuersatz(self):
        """ALG1 erhöht den effektiven Steuersatz durch Progressionsvorbehalt."""
        satz_ohne = progressionsvorbehalt_steuersatz(30_000, 0)
        satz_mit = progressionsvorbehalt_steuersatz(30_000, 15_000)
        assert satz_mit > satz_ohne

    def test_progressionsvorbehalt_nicht_uebermaessig(self):
        """Effektiver Steuersatz bleibt unter 50 %."""
        satz = progressionsvorbehalt_steuersatz(50_000, 20_000)
        assert satz < 0.50


class TestFuenftelregelung:
    """Tests für die Fünftelregelung nach § 34 EStG."""

    def test_fuenftelregelung_ergibt_weniger_steuer(self):
        """Fünftelregelung führt zu geringerer Steuer als Regelbesteuerung."""
        abfindung = 50_000
        ergebnis = fuenftelregelung(0, abfindung, 0)
        steuer_fuenftel = ergebnis["mit_fuenftelregelung"]["gesamtsteuer"]
        steuer_ohne = ergebnis["ohne_fuenftelregelung"]["gesamtsteuer"]
        assert steuer_fuenftel <= steuer_ohne

    def test_fuenftelregelung_ersparnis_positiv(self):
        """Steuerersparnis durch Fünftelregelung ist positiv."""
        ergebnis = fuenftelregelung(0, 60_000, 0)
        assert ergebnis["vorteil_fuenftelregelung"]["ersparnis_gesamt"] >= 0

    def test_alg1_progressionsvorbehalt_erhoeht_last(self):
        """ALG1-Progressionsvorbehalt erhöht die Steuerlast."""
        ergebnis_ohne_alg1 = fuenftelregelung(0, 60_000, 0)
        ergebnis_mit_alg1 = fuenftelregelung(0, 60_000, 15_000)

        steuer_ohne_alg1 = ergebnis_ohne_alg1["mit_fuenftelregelung"]["gesamtsteuer"]
        steuer_mit_alg1 = ergebnis_mit_alg1["mit_fuenftelregelung"]["gesamtsteuer"]

        assert steuer_mit_alg1 >= steuer_ohne_alg1

    def test_keine_negative_steuer(self):
        """Steuer ist niemals negativ."""
        ergebnis = fuenftelregelung(0, 10_000, 5_000)
        assert ergebnis["mit_fuenftelregelung"]["steuer_auf_abfindung"] >= 0
        assert ergebnis["mit_fuenftelregelung"]["gesamtsteuer"] >= 0

    def test_null_abfindung(self):
        """Null-Abfindung → Steuer auf Abfindung = 0."""
        ergebnis = fuenftelregelung(30_000, 0, 0)
        assert ergebnis["mit_fuenftelregelung"]["steuer_auf_abfindung"] == 0

    def test_ergebnis_struktur_vollstaendig(self):
        """Ergebnis-Dictionary enthält alle erwarteten Schlüssel."""
        ergebnis = fuenftelregelung(20_000, 50_000, 10_000)
        assert "eingaben" in ergebnis
        assert "mit_fuenftelregelung" in ergebnis
        assert "ohne_fuenftelregelung" in ergebnis
        assert "vorteil_fuenftelregelung" in ergebnis

        mf = ergebnis["mit_fuenftelregelung"]
        assert "steuer_auf_regulaeres_einkommen" in mf
        assert "steuer_auf_abfindung" in mf
        assert "gesamtsteuer" in mf
        assert "solidaritaetszuschlag" in mf
        assert "kirchensteuer" in mf
        assert "gesamtbelastung" in mf
        assert "eff_steuerquote_abfindung_pct" in mf

    def test_kirchensteuer_in_berechnung(self):
        """Kirchensteuer wird bei Mitgliedschaft korrekt einbezogen.

        Hinweis: Abfindung muss groß genug sein, damit A/5 > Grundfreibetrag
        und damit Steuer > 0 entsteht (120.000 / 5 = 24.000 > 12.084).
        """
        ergebnis_ohne = fuenftelregelung(0, 120_000, 0, kirchenmitglied=False)
        ergebnis_mit = fuenftelregelung(0, 120_000, 0, kirchenmitglied=True)

        assert ergebnis_ohne["mit_fuenftelregelung"]["kirchensteuer"] == 0
        assert ergebnis_mit["mit_fuenftelregelung"]["kirchensteuer"] > 0
        assert (
            ergebnis_mit["mit_fuenftelregelung"]["gesamtbelastung"]
            > ergebnis_ohne["mit_fuenftelregelung"]["gesamtbelastung"]
        )


class TestAbfindungBerechnen:
    """Tests für die Abfindungsberechnung."""

    def test_standard_formel(self):
        """Abfindung = Faktor × Gehalt × Jahre."""
        abf = abfindung_berechnen(4_500, 10, 0.86)
        assert abs(abf - 38_700) < 0.01

    def test_gesetzliches_minimum(self):
        """Abfindung mit Faktor 0,5 (gesetzliches Minimum nach § 1a KSchG)."""
        abf = abfindung_berechnen(4_500, 10, 0.5)
        assert abs(abf - 22_500) < 0.01

    def test_faktor_086_hoeher_als_minimum(self):
        """Faktor 0,86 ergibt mehr als das gesetzliche Minimum (0,5)."""
        abf_086 = abfindung_berechnen(4_500, 10, 0.86)
        abf_050 = abfindung_berechnen(4_500, 10, 0.50)
        assert abf_086 > abf_050

    def test_proportional_zu_beschaeftigungsjahren(self):
        """Abfindung steigt linear mit Beschäftigungsjahren."""
        abf_5j = abfindung_berechnen(4_000, 5, 0.86)
        abf_10j = abfindung_berechnen(4_000, 10, 0.86)
        assert abs(abf_10j - 2 * abf_5j) < 0.01


class TestSzenario:
    """Tests für die Szenario-Berechnung."""

    def test_aumovio_facharbeiter_szenario(self):
        """Vollständige Berechnung für AUMOVIO Facharbeiter mit Faktor 0,86."""
        s = Szenario(
            name="Test AUMOVIO",
            brutto_monatsgehalt=4_500,
            beschaeftigungsjahre=8,
            abfindungsfaktor=0.86,
            sonstige_einkuenfte_folgejahr=0,
            alg1_monatlich=2_100,
            alg1_monate=12,
            kirchenmitglied=False,
        )
        ergebnis = szenario_berechnen(s)

        # Abfindung = 0,86 × 4.500 × 8 = 30.960 €
        assert abs(ergebnis["abfindungsbetrag_brutto"] - 30_960) < 1
        # ALG1 = 2.100 × 12 = 25.200 €
        assert abs(ergebnis["alg1_jahresbetrag"] - 25_200) < 1
        # Steuer auf Abfindung muss > 0 sein
        assert ergebnis["mit_fuenftelregelung"]["steuer_auf_abfindung"] > 0
        # Netto-Abfindung muss positiv und kleiner als Brutto sein
        assert 0 < ergebnis["netto_abfindung_nach_steuern"] < ergebnis["abfindungsbetrag_brutto"]

    def test_szenario_name_im_ergebnis(self):
        """Szenarioname wird korrekt ins Ergebnis übernommen."""
        s = Szenario(
            name="Testname",
            brutto_monatsgehalt=5_000,
            beschaeftigungsjahre=10,
            abfindungsfaktor=0.86,
            sonstige_einkuenfte_folgejahr=0,
            alg1_monatlich=2_500,
            alg1_monate=12,
        )
        ergebnis = szenario_berechnen(s)
        assert ergebnis["szenario_name"] == "Testname"
