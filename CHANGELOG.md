# Änderungen

## 0.6.5 – 02.01.2027

- Behoben: Arbeitszahlen, Betriebsprotokoll, Mitschnitt und die letzten guten Zählerstände wurden nur beim sauberen Beenden von Home Assistant gespeichert. Nach einem Stromausfall oder Absturz fehlte alles seit dem letzten Start. Jetzt werden sie laufend gespeichert, es fehlen höchstens die letzten 5 bis 10 Minuten.
- Sicherheit: Einstellungen, deren Adresse oder Faktor du unter „Diagnose“ umgestellt hast, lassen sich nicht mehr schreiben. Sonst könnte ein Wert im falschen Register der Wärmepumpe landen.
- Meldet der Stromzähler eine unsinnige Zahl („nan“), zählt das wie kein Messwert.

## 0.6.4 – 29.12.2026

- Die Meldung „Kühlpumpe M17 in Betrieb, während die Wärmepumpe heizt“ entfällt. Das Signal ist dauernd an und zeigt sehr wahrscheinlich keine laufende Kühlpumpe.
- Der Stromverbrauch-Zähler der Wärmepumpe (Register 334–336) ist jetzt als gerechnet gekennzeichnet. Er kann deutlich unter dem echten Verbrauch liegen; der Abgleich mit dem eigenen Stromzähler erklärt das.
- Effizienz: Mit eigenem Stromzähler steht dabei, dass die „Arbeitszahl gesamt“ den gerechneten Strom nutzt und ob sie dadurch vermutlich zu gut oder zu schlecht aussieht.

## 0.6.3 – 27.12.2026

- Behoben: In der iPhone-App verschwand der Kopf mit Titel und Menüknopf beim Scrollen hinter der Statusleiste. Er bleibt jetzt darunter stehen.

## 0.6.2 – 22.12.2026

- Zwei bisher unbekannte Ausgänge haben einen Namen: „Ausgang 53“ heißt jetzt „Mischer M22 zu“, „Ausgang 55 (Abtauen)“ heißt „Düsenringheizung“. Entitäts-ID und Verlauf bleiben.
- Neu ist „Mischer M22 auf“. Beide Entitäten des Mischers sind standardmäßig aus, weil er nur in kurzen Impulsen fährt.
- Hinweise zu 4-Wege-Ventil, Zirkulationspumpe M24, Mischer M21 und M27 nach zwölf Tagen Mitschnitt ergänzt. Alle Zuordnungen gelten weiter als ungeprüft, bis sie am Display bestätigt sind.

## 0.6.1 – 22.12.2026

- Wärmemengen, Stromverbrauch und Laufzeiten sind gegen Lesefehler geschützt. Liefert der WPM kurz 0, einen kleineren Stand oder einen unmöglichen Sprung, bleibt der letzte gute Stand stehen. Vorher zählte die Statistik so etwas als Rücksetzen und danach den ganzen Stand noch einmal.
- Bleibt ein abgelehnter Stand 10 min lang stimmig (etwa nach einem Tausch des Reglers), gilt er. Zähler, die 0 zeigen (etwa eine nie benutzte Laufzeit), sind nach dem Update einmalig bis zu 10 min ohne neuen Wert.
- Die Diagnose-Datei zeigt die guten und die gerade abgelehnten Stände.

## 0.6.0 – 22.12.2026

- Neue Sensoren „Stromzähler Leistung“ (W) und „Stromzähler Verbrauch gesamt“ (kWh), sobald unter Konfigurieren ein eigener Stromzähler oder eine Stromklemme hinterlegt ist. Der Verbrauch läuft durch, auch wenn sich der Zähler der Klemme jeden Monat auf 0 zurücksetzt, und passt so ins Energie-Dashboard. Kurze Lesefehler zählen nicht mit.
- Umzug der Template-Sensoren „Luftwärmepumpe Power Total“ und „Luftwärmepumpe Energy Total“: Sind sie aus der YAML entfernt, bietet die Integration unter Reparaturen an, ihre IDs samt Verlauf und Statistik zu übernehmen. Dashboards, Automationen und Energie-Dashboard laufen weiter.
- Nach dem Speichern der Optionen lädt sich die Integration neu, damit neue Sensoren gleich erscheinen.

## 0.5.2 – 22.12.2026

- Die Diagnose-Datei reicht jetzt für eine Fehlersuche ohne Rückfragen, auch mit Kamin, Stromzähler und Raumfühlern.
- Dazu gehören jetzt: alle eigenen und gewählten Entitäten mit Werten, der Verlauf der letzten 48 Stunden, Tageswerte der letzten 14 Tage, Automationen, die diese Entitäten benutzen, und Warnungen und Fehler aus dem Protokoll von Home Assistant.
- Gewählte Entitäten, die es nicht mehr gibt, stehen mit ähnlich heißenden Vorschlägen darin.
- Die Datei lässt sich auch herunterladen, wenn die Einrichtung gerade scheitert. Adressen, Zugangsdaten und Standort sind geschwärzt.

## 0.5.1 – 22.12.2026

- Effizienz: Ein Tipp in „Wärme je Tag“ oder in die Temperaturen zeigt die Werte dieses Tages oder dieser Uhrzeit unter dem Diagramm. Ein zweiter Tipp auf dieselbe Stelle nimmt sie weg.

## 0.5.0 – 19.12.2026

- Übersicht: Im Kamin lodert jetzt ein bewegtes Feuer, solange der Kamin an ist. Die Flammen sind groß beim Anheizen, kleiner im Abbrand, und am Ende glüht nur noch die Glut.
- Neue Optionen unter Konfigurieren: „Status der Kaminsteuerung“ (etwa Spartherm S-Thermatik NEO über esphome-thermatik) und „Abgastemperatur des Kamins“. Unter dem Kamin stehen dann Status und Abgastemperatur, etwa „Abbrand · 184 °C“; „Nicht gezündet“ und „Überhitzt“ in Rot. Ohne Status richtet sich das Feuer nach der Abgastemperatur, ohne beides wie bisher nach „Sperre Regenerativ“.

## 0.4.1 – 18.12.2026

- Übersicht kompakter: Die Kopfzeile ist kürzer und passt in eine Zeile, etwa „Pause, nichts zu tun.“ Die Schilder darunter sind kürzer, damit sie in eine Zeile passen: „Verdichter an/aus“, der Betriebsmodus und „SG“ für Smart Grid (etwa „SG Hardware“). Antippen zeigt weiter den vollen Namen und den Verlauf.
- Anlagenmodell: Warmwasser- und Kamin-Speicher sind gleich groß. Der Kamin-Speicher speist jetzt in den Vorlauf zur Heizung, statt in den Rücklauf des Heizkörpers.

## 0.4.0 – 17.12.2026

- Übersicht: Die Anlage ist jetzt ein plastisches Modell mit allen Teilen: Außengerät, Hauswand, Warmwasserspeicher, Kamin-Speicher, Kamin und Heizkörper. Leitungen, durch die gerade Wärme fließt, sind farbig und bewegen sich. Wenn der Kamin den Speicher heizt, brennt das Feuer. Ist der Heizstab an, glüht er im Warmwasserspeicher. Werte antippen öffnet wie bisher den Verlauf.
- Einstellungen: Themen als eigene Reiter (Warmwasser, Heizung, Betrieb, Party und Urlaub, Verlauf) statt einer langen Liste.

## 0.3.1 – 17.12.2026

- Panel: Die Reiter stehen jetzt unten als schwebende Leiste wie in MOVA Cockpit und Portier. Jeder Reiter hat ein Symbol, der gewählte zeigt dazu seinen Namen in Gold.

## 0.3.0 – 17.12.2026

- Panel im neuen Design „Anthrazit & Gold“ wie MOVA Cockpit, Portier und Raumklima: dunkel als Normalfall, hell, wenn Home Assistant hell eingestellt ist.
- Oben in der Übersicht ein plastisches Bild des Außengeräts: Der Lüfter dreht, wenn der Verdichter läuft, beim Abtauen liegt Reif am Gitter, bei einer Störung leuchtet die Lampe rot.
- Reiter als Leiste mit goldener Markierung, Kennwerte als Kacheln, Knöpfe und Schilder rund.

## 0.2.1 – 12.12.2026

- Betriebsprotokoll: merkt sich je Stunde und Tag, wie lange Smart Grid, Betriebsmodus und Sperre extern in welchem Stand waren, und die mittlere Parallelverschiebung und den Heizkurvenendpunkt.
- Export für KI: neuer Abschnitt „Einstellungen je Tag“ und eine Spalte „Smart Grid“ in den Stundenwerten. So sieht die KI, wie oft etwa der Energy Hub auf „verstärkt“ schaltet und was das an Rücklauf-Soll, Wärme und Strom bringt.

## 0.2.0 – 11.12.2026

Stabile Version mit allem aus den Betas 0.2.0b1 bis 0.2.0b11 (Einzelheiten darunter):

- Panel mit fünf Reitern: Übersicht, Einstellungen (ändern nach Rückfrage), Effizienz, Diagnose und KI. Werte antippen öffnet den Verlauf in Home Assistant.
- Eigener Stromzähler oder Stromklemme für gemessenen Strom; Leistungszahl und Arbeitszahl heute, 7 Tage, 30 Tage und gesamt.
- Heizleistung und elektrische Leistung zeigen 0 W bei stehendem Verdichter (Rechenwerte des WPM).
- Mitschnitt aller Ein- und Ausgänge je Lage und neue, nach dem Mitschnitt zugeordnete Ausgänge.
- Betriebsprotokoll mit Spreizung, Rücklaufabweichung, Verdichterstarts, Abtauungen, letzter Laufzeit und Pause als Sensoren.
- Export für KI im Panel und als Aktion `dimplex_wpm.export_for_ai`, mit Raumtemperaturen, Beschreibung der Anlage und Zirkulationspumpe aus den Optionen.

## 0.2.0b11 – 11.12.2026

- Panel: Werte antippen öffnet den Dialog von Home Assistant mit dem Verlauf der Entität. Das geht im Anlagenbild, bei den Kennwerten, den Schildern oben, in der Effizienz und bei den Namen unter Einstellungen und Diagnose, auch für Spreizung, Starts und Arbeitszahl.
- Zirkulationspumpe: Unter Konfigurieren lässt sich der Schalter hinterlegen, etwa eine Steckdose, und optional ihr Leistungssensor. Das Betriebsprotokoll zählt dann Laufzeit, Starts und Strom der Pumpe und vergleicht, wie schnell das Warmwasser mit und ohne Zirkulation abkühlt.
- Export für KI: neuer Abschnitt „Zirkulation je Tag“, Spalte „Zirkulation min“ in den Stundenwerten und der Schalter unter „Anlage“ und „Jetzt“.

## 0.2.0b10 – 11.12.2026

- Neue Ausgänge, zugeordnet nach dem Mitschnitt an der Anlage (noch nicht am Display bestätigt): 4-Wege-Ventil (Coil 54), Zirkulationspumpe M24 (58), Mischer Regenerativ M27 zu und auf (73, 74).
- Noch unbekannt, aber als Entität da: Ausgang 53 (kurze Impulse, vermutlich ein Mischer, standardmäßig aus) und Ausgang 55 (nur bei langer Abtauung an).
- Hinweise zu M13, M14, M15, M17 und M21 nach dem Mitschnitt ergänzt: M13, M14 und M15 schalten genau gleich, M17 und M21 zu sind dauernd an.
- Mitschnitt: Zu jeder Runde mit einem Wechsel merkt er sich Außen, Vorlauf, Rücklauf, Rücklauf-Soll, Warmwasser, Kamin-Speicher und die Leistung der Stromklemme. Die Zeitleiste im Diagnose-Download zeigt sie.

## 0.2.0b9 – 09.12.2026

- Neue Sensoren: Spreizung (Vorlauf − Rücklauf, dazu das Mittel heute im Heizbetrieb und bei Warmwasser), Rücklaufabweichung (Rücklauf − Rücklauf-Soll), Verdichterstarts heute (mit Minuten je Start), Abtauungen heute, letzte Laufzeit und letzte Pause.
- Betriebsprotokoll: Die Integration merkt sich je Stunde (8 Tage), Tag (60 Tage) und Außentemperatur, wie die Wärmepumpe gelaufen ist: Laufzeit, Starts, Zeit je Lage, Abtauen, Flanschheizung, Temperaturen, Spreizung im ruhigen Lauf, Wärme und Strom. Dazu die letzten 250 Verdichterläufe und jede Änderung an den Einstellungen mit Quelle (Home Assistant oder am WPM).
- Export für KI: ein Text mit Anlage, allen Einstellungen samt Bereich, Tages-, Stunden- und Außentemperaturwerten, Verdichterläufen, Arbeitszahl und einer Anleitung, damit eine KI konkrete Vorschläge zu Heizkurve, Hysterese, Warmwasser und Takten machen kann.
- Panel: neuer Reiter „KI“ mit Kopieren, Teilen, Herunterladen, Vorschau und Beispielfragen. Übersicht mit Spreizung im Anlagenbild, Starts heute und letztem Lauf. Effizienz mit „Betrieb je Tag“.
- Neue Aktion `dimplex_wpm.export_for_ai` liefert den Export für Automationen (Beispiel in der README).
- Unter Konfigurieren: Raumtemperaturen und eine Beschreibung der Anlage für den Export.
- Die Tageswerte für die Arbeitszahl reichen jetzt 60 statt 31 Tage zurück.
- Panel, Effizienz: Ohne eigenen Stromzähler stand unter der Arbeitszahl ein verirrtes „null“.
- Diagnose-Download mit dem Betriebsprotokoll.

## 0.2.0b8 – 09.12.2026

- Mitschnitt der Ein- und Ausgänge: Bei jeder Abfrage liest die Integration alle Bits 1–128 und merkt sich, in welcher Lage (Heizen, Pause, Warmwasser, Abtauen, Durchflussüberwachung, Sperre mit Grund) welches Bit wie lange an war. So lassen sich die Ausgänge ohne Blick aufs Display zuordnen, auch die ohne dokumentiertes Bit.
- Panel, Reiter Diagnose: neuer Abschnitt mit einer Tabelle je Bit und Lage in Prozent, Zahl der Wechsel und „Neu beginnen“. Auf dem Handy bleibt die Spalte mit Bit und Name beim seitlichen Wischen stehen.
- Diagnose-Download: Zusammenfassung je Bit und eine Zeitleiste in Ortszeit mit jedem Lagewechsel und Schaltvorgang (die letzten 10.000). Der Mitschnitt übersteht Neustarts.
- Je Abfrage zwei Modbus-Anfragen mehr (Bits in vier Blöcken zu 32 statt zwei).
- Adressen, die der WPM ablehnt, werden beim Zusammenfassen der Anfragen nicht mehr überbrückt. Vorher lief ein solcher Block in jeder Runde auf Einzelanfragen.
- README: Ausgänge nach dem Logbuch vom 09.12. abgeglichen.

## 0.2.0b7 – 09.12.2026

- Panel: Beim Zurückkehren in die App lädt die Seite wieder. Die Verbindung zu Home Assistant ist dann oft kurz weg; das Panel versucht es nach 1, 2, 5 und 10 Sekunden erneut statt erst nach 30, und sobald die Verbindung steht oder die Seite wieder sichtbar wird. Statt „[object Object]“ steht ein lesbarer Fehler da.
- Panel: Springt beim Aktualisieren nicht mehr nach oben. Die Seite wird erst neu aufgebaut und dann in einem Schritt getauscht.

## 0.2.0b6 – 09.12.2026

- Panel: Der Ventilator im Anlagenbild dreht sich bei laufender Wärmepumpe wieder auf der Stelle, statt aus dem Kasten zu wandern.
- Neues Icon: rote Kachel mit Ventilator und Wärmewellen.

## 0.2.0b5 – 09.12.2026

- Heizleistung und elektrische Leistung zeigen 0 W, solange der Verdichter steht. Der WPM rechnet beide nur aus und zeigt im Stillstand weiter einige Hundert Watt; an der Anlage waren es 820 W Strom, während die Stromklemme 50 W maß.
- Leistungszahl aktuell erst nach 10 Minuten Lauf und nicht beim Abtauen. Kurz nach dem Start springt der WPM-Strom früher hoch als eine Stromklemme.
- Diagnose: Die Leistungszahl wird nur noch im ruhigen Lauf geprüft, mit der Stromklemme, wenn eine hinterlegt ist. Die Meldungen „Leistungszahl 0,7“ im Stillstand und „Heizleistung, obwohl der Verdichter steht“ fallen weg.
- Der Abgleich Register 377 gegen die Stromklemme wartet 5 Minuten nach dem Start.
- Anlagenbild: „Strom“ zeigt die Stromklemme, ohne Klemme den WPM-Wert mit „≈“.
- README: neuer Abschnitt „Gemessen oder gerechnet“ mit dem Vergleich an der Anlage und welche Quelle wofür taugt.

## 0.2.0b4 – 09.12.2026

- Neue Sensoren: Leistungszahl aktuell, Arbeitszahl heute, 7 Tage, 30 Tage und gesamt.
- Mit eigenem Stromzähler rechnen Leistungszahl und Arbeitszahl heute/7/30 Tage mit gemessenem Strom, sonst mit Register 377 bzw. 334–336. Arbeitszahl gesamt nutzt immer Register 334–336 seit Einbau.
- Die Tageswerte speichert die Integration selbst; 7 und 30 Tage füllen sich ab dem Update.
- Die Diagnose-Datei enthält die gemerkten Tageswerte.

## 0.2.0b3 – 08.12.2026

- An der Anlage bestätigt und übernommen: Der Kamin-Speicher (R13) liegt auf Register 25. Eine dafür gespeicherte Adressänderung fällt beim Update weg.
- Register 334–336 heißen jetzt „Stromverbrauch“: Es ist der gesamte Stromverbrauch der Wärmepumpe in kWh (die Entitäts-ID bleibt). Die Arbeitszahl rechnet ohne eigenen Zähler damit.
- Elektrische Leistung (Register 377, Faktor 10) bestätigt.
- Heizleistung (Register 375) wieder mit Faktor 10 wie bei Dimplex; mit 100 ergab sich eine Leistungszahl von 30.
- Vorher/Nachher vergleicht jetzt auch die Ein- und Ausgänge (Bits 1–128). So lassen sich die Ausgänge dem Display zuordnen.
- Ausgänge nach dem Abgleich mit dem Display: M16 heißt jetzt „Erzeugerkreispumpe M16“, M15 „Heizkreispumpe 2 M15“ und ist eingeschaltet. M13, M14 und M17 sind als ungeprüft markiert, weil das Display dazu nichts zeigt.

## 0.2.0b2 – 08.12.2026

- Eigener Stromzähler der Wärmepumpe: unter Konfigurieren Energie (kWh) und Leistung (W) hinterlegen.
- Mit Zähler rechnet die Effizienz die Arbeitszahl mit gemessenem Strom.
- Die Diagnose gleicht ab: Register 377 (elektrische Leistung) gegen die gemessene Leistung, mit Vorschlag für den richtigen Faktor zum Übernehmen, und den Zähler „Umweltenergie“ Tag für Tag gegen den Stromzähler.
- Die Leistungszahl in der Übersicht nutzt die gemessene Leistung.

## 0.2.0b1 – 08.12.2026

- Beta zum Testen an der Anlage.
- Neuer Reiter „Einstellungen“: Warmwasser, Heizung, Betrieb sowie Party und Urlaub mit aktuellem Wert, erlaubtem Bereich und Erklärung hinter dem „i“. Jede Änderung geht erst nach einer Rückfrage an die Wärmepumpe. Darunter die letzten Änderungen aus dem Logbuch.
- Neuer Reiter „Effizienz“: Wärme und Arbeitszahl für heute, 7 und 30 Tage, Wärme je Tag als Balken mit Arbeitszahl, Starts und Laufzeit des Verdichters, Temperaturen der letzten 24 Stunden mit den Laufzeiten des Verdichters.

## 0.1.1 – 08.12.2026

- Eigenes Zeichen (Icon) für Integration und Gerät.
- Das Gerät heißt jetzt „Wärmepumpe“ (aus der Übersetzung). Neue Entitäten heißen deshalb etwa `sensor.warmepumpe_aussentemperatur`; beim Umzug vom YAML-Package bekommen sie weiterhin die alten IDs.
- Optionen: Geänderte Adressen und Faktoren lassen sich unter Einstellungen → Geräte & Dienste → Dimplex Wärmepumpe → Konfigurieren ansehen und zurücksetzen.
- Versionen mit „b“ erscheinen als Beta-Version (in HACS „Beta-Versionen anzeigen“ einschalten).

## 0.1.0 – 08.12.2026

- Erste Version: Dimplex-WPM über Modbus mit Einrichtung in der Oberfläche (Modbus TCP, RTU über TCP, seriell).
- Entitäten für Temperaturen, Leistung, Wärmemengen, Laufzeiten, Status, Sperre, Störung, Ein- und Ausgänge sowie Einstellungen.
- Panel „Wärmepumpe“ mit Übersicht und Diagnose.
- Registeranalyse: Fühlersuche, Vorher/Nachher, Adresse und Faktor je Datenpunkt ändern.
- Umzug vom YAML-Package: alte Entitäts-IDs werden übernommen.
- Schreiben erst nach bestandener Grundprüfung (Softwarestand, Außentemperatur).
