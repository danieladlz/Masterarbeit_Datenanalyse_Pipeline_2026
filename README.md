# Masterarbeit_Datenanalyse_Pipeline_2026
Code zur Masterarbeit: Entwicklung einer robusten und automatisierten Datenanalyse-Pipeline für medizinische OSSE-Register.

## Projektbeschreibung
Dieses Repository enthält den funktionalen Prototyp einer automatisierten Datenanalyse-Pipeline. Diese wurde im Rahmen einer externen Masterarbeit in der Fachrichtung Medizintechnik an der Technischen Universität Darmstadt (Forschungsgruppe Robust Data Science) in Kooperation mit dem Institut für Medizininformatik der Goethe-Universität Frankfurt entwickelt.

Das Ziel des Projekts ist es, das Open-Source-Registersystem für Seltene Erkrankungen (OSSE) um integrierte Werkzeuge zur statistischen Analyse zu erweitern. Das Prototyp der Datenanalyse-Pipeline ermöglicht medizinischem Fachpersonal eine intuitive, automatisierte und zuverlässige Auswertung ohne tiefgehende Programmierkenntnisse.

## Systemanforderungen & Abhängigkeiten
Um die Reproduzierbarkeit der Ergebnisse zu gewährleisten, sind im Folgenden die exakten Versionen der verwendeten Technologien und Bibliotheken dokumentiert:

* **Programmiersprache:** Python 3.12.3
* **Datenverarbeitung:**
  * Pandas 2.3.1
  * NumPy 1.26.4
* **Frontend & Visualisierung:**
  * Dash 3.3.0
  * Plotly 6.5.0

## Dateistruktur
Das Repository trennt die grafische Benutzeroberfläche von der Datenverarbeitung:

* `app_dash_2026.py`: Das Hauptskript für das Frontend. Es enthält das Layout des Dash-Dashboards und die Callbacks für die Benutzerinteraktion.
* `Datenanalyse_Funktion_2026.py`: Das Backend. Diese objektorientierte Klasse übernimmt das Einlesen der Daten, das Metadaten-Mapping und die Generierung der Plotly-Grafiken.
* `snomed_master_graph.json`: Lokaler Wissensgraph zur semantischen Auflösung und Übersetzung medizinischer SNOMED CT Codes (Diagnosen und Lokalisationen).
* **CSV-Dateien:** Synthetisch generierte Datensätze im OSSE-Long-Format, Patienten- und Episodendaten sowie das zugehörige Data Dictionary und Codebook.
## Installation und Ausführung
1. Klonen Sie dieses Repository auf Ihren lokalen Rechner.
2. Stellen Sie sicher, dass Python (Version 3.12.3) installiert ist.
3. Installieren Sie die benötigten Pakete über Ihr Terminal:
   `pip install dash==3.3.0 plotly==6.5.0 pandas==2.3.1 numpy==1.26.4`
4. Führen Sie die Hauptdatei aus, um den lokalen Server zu starten:
   `python app_dash_2026.py`
5. Öffnen Sie den im Terminal angezeigten lokalen Link (standardmäßig `http://127.0.0.1:8050/`) in Ihrem Webbrowser.

## Zitation
Wenn Sie diesen Code, die methodischen Ansätze oder Teile der Architektur in Ihrer eigenen Forschung verwenden, referenzieren Sie bitte die zugrundeliegende Masterarbeit:

> Dölz Gutiérrez, Daniela (2026). *Entwicklung einer robusten und automatisierten Open-Source Analyse Pipeline für medizinische Registerdaten*. Masterarbeit, Technische Universität Darmstadt.
