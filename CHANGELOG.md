# Änderungen

## 0.2.0 (2026-10-19)

- Die Xinelum-App legt Xinelum selbst als Gerät an, sobald du Home Assistant
  in der App verbindest. Kein Dialog, keine Webadresse, und es klappt auch,
  wenn Home Assistant auf einem Server statt im Heimnetz läuft.
- Die App meldet jeden Zustand und jeden Auslöser in einen geheimen
  Briefkasten (Webhook) der Integration, dazu alle zwei Minuten ein
  Lebenszeichen. Bleibt es sieben Minuten aus, sind die Entitäten nicht
  verfügbar statt eingefroren.
- Gerätetrigger: „Filmstart“, „Pause“, „Abspann Phase 1“ und alle anderen
  Auslöser sind im Automationseditor unter Gerät anklickbar. Dazu gibt es
  das Ereignis `xinelum_ausloeser`.
- Die Werte bleiben über einen Neustart von Home Assistant erhalten, solange
  die App sich zuletzt vor weniger als sieben Minuten gemeldet hat.
- Eine von Hand begonnene Einrichtung erklärt den Weg über die App. Ein Fund
  im Heimnetz fragt nicht mehr nach einer Webadresse. Bestehende Einträge mit
  Webadresse laufen weiter.

## 0.1.0 (2026-10-19)

- Erste öffentliche Fassung: Kinozustand, Film läuft, Bildformat, Spielzeit,
  Konfidenz, Bildsignal und Auslöser direkt aus der Xinelum-App, live über den
  Ereignisstrom, Einrichtung mit einer Webadresse aus der App.
