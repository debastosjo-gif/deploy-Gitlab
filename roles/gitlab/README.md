# Rôle GitLab CE

Déploiement Omnibus via community.docker 4.7.0 et Docker Compose. Les defaults contiennent les paramètres modifiables ; le groupe gitlab_servers fixe le tag et le digest. La découverte interroge uniquement la première page de Docker Hub (100 résultats), sans sélectionner automatiquement une image.

Tags : versions (découverte), prepare (validation et génération), deploy (préparation, Compose et HTTP), verify (HTTP seul). Le contrôle HTTP /users/sign_in vérifie la disponibilité de la page de connexion, pas toutes les dépendances internes. Le healthcheck natif Docker complète ce contrôle.

Stockage : /opt/gitlab/{config,logs,data}. HTTP 8929, SSH Git 2424. HTTP sans TLS réservé au lab isolé. Prometheus désactivé et paramètres Puma/Sidekiq ajustés pour 8 Gio. Le test du 30 novembre 2026 confirme `ok=9 changed=0 failed=0` avec `gitlab_deployment.actions: []`. Continuer à surveiller les permissions des répertoires gérés par Omnibus ; ne pas appliquer de chmod récursif.

Voir ../../docs/validation.md pour les résultats et limites.
