# Hémicycle en direct

Dérouleur en temps réel de l'Assemblée nationale (séance publique et commissions) : amendements avec leur texte et leur objet, avis probable de la commission, rapport de force anticipé, agenda.

- `index.html` : l'application (lit eLiasse toutes les 30 secondes depuis le navigateur).
- `fiches.js` : texte des amendements, rechargé toutes les 15 minutes en semaine par `.github/workflows/refresh.yml` (`code/build_fiches.py`).
- `data.js` : modèle de présence, avis probables et agenda, préparés à partir des données ouvertes de l'Assemblée.

Outil indépendant, non officiel. Sources : eLiasse et data.assemblee-nationale.fr (Licence Ouverte).
