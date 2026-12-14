# Intégration dans le CRM Facturation V2 (Flask)

Ce module lie **chaque stagiaire** (`dossiers`) à une enveloppe de signature vérifiable par QR code.

## 1. Copier le module

Copiez le dossier `integration/crm/` à la racine de votre projet CRM (à côté de `app.py`).

```
votre-crm/
├── app.py
├── integration/
│   └── crm/
│       ├── __init__.py
│       ├── qr_verification.py
│       ├── signature_service.py
│       └── signature_blueprint.py
```

## 2. Installer les dépendances

```bash
pip install -r integration/crm/requirements.txt
```

## 3. Pré-requis et contrats d'intégration

Le module est volontairement petit, mais il suppose les contrats suivants côté CRM :

- `get_db()` retourne une connexion SQLite avec accès par nom de colonne (`sqlite3.Row`).
- Les tables CRM existantes exposent au minimum :
  - `dossiers.id`, `dossiers.participant`, `dossiers.titre_formation`, `dossiers.organisme_id`
  - `organismes.id`, `organismes.nom`, `organismes.gerant`
- `OUTPUT_FOLDER` est un dossier accessible en écriture pour les PNG `qr-{envelope_id}.png`.
- `code_qr_data_dir` est optionnel. Quand il pointe vers `code-qr/data/envelopes/`,
  les JSON publics sont exportés automatiquement lors du scellement ou de la régénération QR.
- Les routes sont enregistrées sans préfixe (`/api/signature/...` et `/verify`) ; vérifiez
  qu'elles ne doublonnent pas des routes existantes du CRM.

`register_signature_module()` crée automatiquement les tables techniques
`signature_envelopes` et `signature_signataires` au démarrage.

## 4. Brancher dans `app.py`

Ajoutez **avant** `if __name__ == '__main__':` :

```python
# --- Vérification QR / signatures électroniques ---
from integration.crm import register_signature_module

CODE_QR_DATA = os.path.join(BASE_DIR, '..', 'code-qr', 'data', 'envelopes')
# Chemin vers le dépôt code-qr (sync JSON pour GitHub Pages).
# Adaptez si besoin, ou mettez None pour désactiver l'export fichier.

signature_service = register_signature_module(
    app,
    get_db=get_db,
    output_folder=OUTPUT_FOLDER,
    verif_base_url='https://verifsign.github.io/code-qr/',  # ou votre domaine
    format_date_fr=format_date_fr,
    code_qr_data_dir=CODE_QR_DATA,
)
```

Si `verif_base_url` est omis, la valeur vient de `VERIF_BASE_URL`, puis du défaut
`https://verifsign.github.io/code-qr/`.

## 5. Workflow pour chaque stagiaire

### Étape A — Créer l'enveloppe (liée au dossier CRM)

```http
POST /api/signature/enveloppe
Content-Type: application/json

{
  "dossier_id": 42,
  "intitule_document": "Dossier d'audit — NEGOCIATION ET DIGITALISATION DE LA RELATION CLIENT (BTS)",
  "generate_qr": false
}
```

Réponse : `{ "envelope_id": "A7B7434617A74", ... }`

Les champs sont pré-remplis depuis le CRM :
- `dossiers.participant` → bénéficiaire
- `dossiers.titre_formation` → document
- `organismes.nom` → organisme

Contraintes :
- Une seule enveloppe active est autorisée par `dossier_id` tant qu'une enveloppe précédente
  n'a pas le statut `Terminé`.
- `generate_qr: true` peut générer un premier QR, mais le QR final est généralement produit
  après le scellement afin d'inclure le statut et, si disponible, l'empreinte SHA-256.

### Étape B — Enregistrer chaque signature (horodatage RÉEL)

Quand le gérant signe :

```http
POST /api/signature/enveloppe/A7B7434617A74/signer
{
  "nom": "SITBON RICHARD",
  "role": "Gérant — DATA FORMA",
  "email": "dataforma.direction@gmail.com"
}
```

Quand le stagiaire signe :

```http
POST /api/signature/enveloppe/A7B7434617A74/signer
{
  "nom": "BAPTISTE BLETEAU",
  "role": "Stagiaire",
  "email": "BLETEAU.BAPTISTE@HOTMAIL.COM"
}
```

**Important** : ne passez pas `signe_le` sauf pour réimporter des données historiques.
Sans `signe_le`, le CRM enregistre `datetime.now()` au moment exact de l'appel API.
Une enveloppe déjà scellée (`statut = "Terminé"`) refuse les nouvelles signatures.

### Étape C — Sceller + générer le QR

Après toutes les signatures, avec le PDF à hacher :

```http
POST /api/signature/enveloppe/A7B7434617A74/sceller
{
  "pdf_path": "/chemin/vers/attestation_finale.pdf",
  "generate_qr": true
}
```

Réponse :
```json
{
  "url": "https://verifsign.github.io/code-qr/?id=A7B7434617A74",
  "qr_filename": "qr-A7B7434617A74.png",
  "hash_pdf": "aa2cdef5a92cdd62a82cdbcfa72cda3ca62cd8a9a52cd716a42cd583a32cd3f0"
}
```

Insérez `output/qr-A7B7434617A74.png` dans votre PDF d'attestation.
Si `pdf_path` est absent ou inaccessible, l'enveloppe est tout de même marquée `Terminé`,
mais `hash_pdf` reste vide.

### Étape D — Scan

Le QR ouvre la page (mobile + ordinateur) :
- **GitHub Pages** : `https://verifsign.github.io/code-qr/?id=A7B7434617A74`
- **CRM local** : `http://votre-serveur:5050/verify?id=A7B7434617A74`

La page statique `index.html` supporte aussi :
- `?id=<id>` : charge `data/envelopes/<id>.json`
- `?id=<id>&api=http://localhost:5050` : charge l'API CRM
- `#d=<payload>` : charge un payload embarqué dans l'URL, sans JSON serveur

Le mode `id` est le chemin recommandé pour les QR de production. Le mode `#d=`
affiche un payload autonome fourni par l'URL ; il est pratique pour la migration,
mais ne doit pas être traité comme une source de vérité côté CRM.

## 6. API complète

| Route | Méthode | Description |
|-------|---------|-------------|
| `/api/signature/enveloppe` | POST | Créer enveloppe pour un `dossier_id` |
| `/api/signature/enveloppe/<id>/signer` | POST | Enregistrer une signature |
| `/api/signature/enveloppe/<id>/sceller` | POST | Terminer + SHA-256 + export JSON |
| `/api/signature/enveloppe/<id>/qr` | POST | Régénérer le QR |
| `/api/signature/enveloppe/<id>` | GET | Payload JSON (page de vérification) |
| `/api/signature/dossier/<id>` | GET | Liste des enveloppes d'un stagiaire |
| `/api/signature/enveloppes` | GET | Liste globale (`?statut=Terminé`) |
| `/verify?id=<id>` | GET | Page de vérification hébergée par le CRM |
| `/api/signature/qr/<filename>` | GET | Télécharger le PNG |

Les routes de modification renvoient `{ "success": false, "error": "..." }` avec un
statut HTTP 400 quand l'entrée est invalide. La lecture d'une enveloppe inconnue renvoie 404.

## 7. Exemple Python (génération attestation)

```python
# Après création du dossier stagiaire en base (dossier_id = 42)
svc = signature_service

r = svc.create_for_dossier(42, intitule_document="Dossier d'audit — BTS NDRC")
eid = r['envelope_id']

svc.record_signature(eid, "SITBON RICHARD", "Gérant — DATA FORMA",
                     email="dataforma.direction@gmail.com")
svc.record_signature(eid, "BAPTISTE BLETEAU", "Stagiaire",
                     email="BLETEAU.BAPTISTE@HOTMAIL.COM")

# Générer d'abord le PDF SANS le QR, puis :
svc.seal_envelope(eid, pdf_path="/chemin/attestation_sans_qr.pdf")
qr = svc.generate_qr(eid)
print("URL QR :", qr['url'])
print("PNG    :", qr['qr_path'])
```

## 8. SHA-256 et QR dans le PDF

Le QR est imprimé **dans** le PDF : calculez le hash sur le PDF **avant** d'y insérer le QR,
ou scellez avec le PDF final et indiquez dans l'attestation que l'empreinte porte sur le contenu signé.

## 9. Sync GitHub Pages

Si `code_qr_data_dir` pointe vers `code-qr/data/envelopes/`, chaque scellement exporte
automatiquement `{envelope_id}.json`. Il suffit de commit + push pour mettre à jour la page publique.

## 10. Variables d'environnement

| Variable | Défaut | Usage |
|----------|--------|-------|
| `VERIF_BASE_URL` | `https://verifsign.github.io/code-qr/` | URL encodée dans le QR |

## 11. Exploitation et dépannage

### Vérifier une intégration locale

1. Démarrer le CRM avec le module enregistré.
2. Créer une enveloppe avec `POST /api/signature/enveloppe`.
3. Ajouter une ou plusieurs signatures avec `POST .../signer`.
4. Sceller avec `POST .../sceller` et vérifier que :
   - `output/qr-<id>.png` existe ;
   - `data/envelopes/<id>.json` existe si `code_qr_data_dir` est configuré ;
   - `GET /api/signature/enveloppe/<id>` renvoie un payload avec `id`, `org`, `doc`,
     `beneficiaire`, `statut`, `sha` et `sigs`.
5. Ouvrir `/verify?id=<id>` côté CRM, puis `index.html?id=<id>&api=http://localhost:5050`
   côté page statique.

### Problèmes courants

| Symptôme | Cause probable | Correctif |
|----------|----------------|-----------|
| `Document introuvable` sur GitHub Pages | Le fichier `data/envelopes/<id>.json` n'a pas été exporté ou publié | Vérifier `code_qr_data_dir`, commit/push le JSON, puis réessayer |
| `Document introuvable` avec `?api=` | L'URL d'API est fausse ou l'enveloppe n'existe pas dans le CRM | Tester `GET /api/signature/enveloppe/<id>` directement |
| `tuple indices must be integers` ou erreur d'accès colonne | `get_db()` ne configure pas `row_factory = sqlite3.Row` | Activer `sqlite3.Row` sur la connexion retournée par `get_db()` |
| `Enveloppe active déjà` | Une enveloppe non terminée existe déjà pour ce `dossier_id` | Réutiliser l'enveloppe active ou la sceller avant d'en créer une nouvelle |
| `hash_pdf` vide après scellement | `pdf_path` est absent ou ne pointe pas vers un fichier lisible | Fournir le chemin absolu du PDF à hacher |
| PNG QR manquant | `OUTPUT_FOLDER` n'est pas accessible en écriture ou la dépendance `qrcode` manque | Vérifier les permissions et `pip install -r integration/crm/requirements.txt` |
