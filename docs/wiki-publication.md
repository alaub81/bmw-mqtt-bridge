# LHlab article publication assets

## SEO title

BMW MQTT Bridge mit Docker: CarData in openHAB einbinden

## Meta description and introduction

BMW-Fahrzeugdaten per MQTT in openHAB nutzen: BMW MQTT Bridge mit Docker einrichten,
CarData anmelden, Widgets nutzen sowie Updates, Backup und Fehler beheben.

## Copy-ready article

[lhlab-article.mediawiki](lhlab-article.mediawiki) contains the complete MediaWiki
source for the German LHlab publication. Its opening paragraph can also be used
as the article introduction. Publish after `compose.yml` and `.env.example` are
available on the default branch.

## Article image

[Wide article image](images/bmw-mqtt-bridge-article.png), 1672 × 941 pixels.
Conceptual AI illustration, not a product screenshot.

Alt text: Blauer BMW in einer Garage; Pfeile führen Fahrzeugdaten über eine Cloud
zu einem Heimserver und einem Dashboard mit Akku-, Reichweiten- und Türsymbolen.

Generated with the built-in image generator. Prompt:

> Wide 16:9 editorial hero for a German practical wiki article about BMW CarData MQTT Bridge with Docker and openHAB. A modern blue BMW-style electric sedan in a home garage, an abstract cloud sending telemetry through a small home server to a tablet dashboard displaying simple battery, range and door-status icons. Direction exclusively car to cloud to server to dashboard, no remote control arrows. Restrained polished technical illustration, crisp lighting, blue and warm white palette, readable at thumbnail size. No text, logos, license plate details, personal information, solar panels or inverters. Conceptual illustration, not a screenshot.

The exact generation prompt is retained in the local review archive.

## Widget screenshots

[Overview](images/openhab-demo.jpg) and [expanded details](images/openhab-demo-details.jpg)
show the actual widgets with entirely fictional values in a disposable openHAB.

The article follows a practical installation, operation, backup and troubleshooting
structure inspired by [the LHlab backup guide](https://lhlab.wiki/wiki/Docker_Backup_und_Restore_-_eine_kleine_Anleitung).
The supplied Portwatcher URL could not be retrieved during review; its text was
not used as a source for bridge features.
