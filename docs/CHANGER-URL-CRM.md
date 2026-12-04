# Migrer les QR vers verifsign

La page verifsign n'accepte que les QR qui pointent vers un identifiant serveur :

```
https://verifsign.github.io/code-qr/?id=A7B7434617A74
```

Les anciens liens `#d=...` embarquaient toutes les données de signature dans l'URL. Ils ne sont plus acceptés, car n'importe qui pouvait modifier ces données et produire une page affichant une signature comme vérifiée.

## Remplacement à faire dans votre CRM

Cherchez dans le code qui génère l'attestation / le QR :

```javascript
// AVANT
const VERIF_URL = "https://didohss93-gif.github.io/signelecverif/";
```

```javascript
// APRÈS
const VERIF_URL = "https://verifsign.github.io/code-qr/";
```

Construisez ensuite l'URL avec l'identifiant d'enveloppe stocké côté CRM :

```javascript
const url = VERIF_URL + "?id=" + encodeURIComponent(envelopeId);
```

Le CRM doit aussi exporter la fiche de vérification fiable dans `data/envelopes/{envelopeId}.json`, ou exposer une API configurée côté page.

## Python (si votre CRM utilise Python pour le QR)

```python
from integration.crm.qr_verification import build_verification_url

VERIF_URL = "https://verifsign.github.io/code-qr/"
url = build_verification_url(VERIF_URL, {"id": envelope_id})
```

## Vérification

Après déploiement GitHub Pages sur `verifsign/code-qr`, testez :

https://verifsign.github.io/code-qr/?id=A7B7434617A74

Vous devez voir la fiche stockée pour l'identifiant `A7B7434617A74`.

## Déploiement GitHub Pages (verifsign)

1. Merger ce dépôt sur `main`
2. GitHub → repo `verifsign/code-qr` → **Settings → Pages**
3. Source : branche `main`, dossier `/ (root)`
4. Attendre 1–2 min → l'URL `https://verifsign.github.io/code-qr/` est active

## Anciens PDF déjà imprimés

Les PDF déjà générés avec des liens `#d=...` doivent être régénérés avec des liens `?id=...` pour être vérifiables sur la nouvelle page.
