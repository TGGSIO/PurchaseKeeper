"""Faux Ship24, faux Discord et faux Ollama : un vrai petit serveur HTTP local pour les tests.

- Ship24 : GET/POST /public/v1/trackers, GET /public/v1/trackers/{id}/results, avec vérification de la clé ;
- Discord : POST /api/webhooks/... (les messages reçus sont gardés dans `messages_discord`) ;
- Ollama : GET /api/tags, POST /api/show et POST /api/chat (réponse en un bloc ou morceau par morceau) ;
  répond d'après `juger` (fonction fournie par un test d'estimation), sinon d'après le faux modèle.
"""

from __future__ import annotations

import json
import threading
import time
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from socketserver import TCPServer

from .faux_modele import FauxModele


class _Serveur(ThreadingHTTPServer):
    def server_bind(self) -> None:
        """Sans chercher le nom de l'ordinateur sur le réseau : macOS demanderait l'accès au réseau local."""
        TCPServer.server_bind(self)
        self.server_name, self.server_port = self.server_address[:2]


class FauxServices:
    def __init__(self, cle_ship24: str = "cle-valide"):
        self.cle_ship24 = cle_ship24
        self.suivis: list[dict] = []                 # suivis Ship24 existants
        self.statuts: dict[str, str] = {}            # numéro de suivi -> statut renvoyé
        self.quota_epuise = False
        self.messages_discord: list[str] = []
        self.discord_en_panne = False
        self.modeles_ollama = ["gemma3:4b", "llama3.2:3b"]
        self.juger = None                            # fonction(texte de la demande) -> texte JSON de réponse
        self.modele = FauxModele()                   # sinon, le faux modèle répond aux demandes de l'IA locale
        self.vision = True                           # le modèle « sait » lire les images
        self.lenteur = 0.0                           # pause entre deux morceaux de réponse (essais d'annulation)
        self.demandes_ollama: list[dict] = []
        self.requetes: list[tuple[str, str]] = []
        services = self

        class Traitement(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def log_message(self, *arguments):
                pass

            def _json(self, code: int, donnees) -> None:
                corps = json.dumps(donnees).encode("utf-8")
                self.send_response(code)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(corps)))
                self.end_headers()
                self.wfile.write(corps)

            def _flux(self, reponse: str) -> None:
                """Réponse d'Ollama morceau par morceau (comme la vraie : une ligne JSON par morceau)."""
                self.send_response(200)
                self.send_header("Content-Type", "application/x-ndjson")
                self.send_header("Transfer-Encoding", "chunked")
                self.end_headers()
                taille = max(1, len(reponse) // 6 + 1)
                morceaux = [reponse[i:i + taille] for i in range(0, len(reponse), taille)] or [""]
                try:
                    for numero, morceau in enumerate(morceaux):
                        fin = numero == len(morceaux) - 1
                        ligne = json.dumps({"message": {"role": "assistant", "content": morceau}, "done": fin}) + "\n"
                        donnees = ligne.encode("utf-8")
                        self.wfile.write(f"{len(donnees):X}\r\n".encode() + donnees + b"\r\n")
                        self.wfile.flush()
                        if services.lenteur and not fin:
                            time.sleep(services.lenteur)
                    self.wfile.write(b"0\r\n\r\n")
                    self.wfile.flush()
                except OSError:
                    pass                       # l'appli a raccroché (bouton « Annuler »)

            def _corps(self) -> dict:
                longueur = int(self.headers.get("Content-Length") or 0)
                try:
                    return json.loads(self.rfile.read(longueur) or b"{}")
                except ValueError:
                    return {}

            def _cle_valide(self) -> bool:
                if self.headers.get("Authorization") == f"Bearer {services.cle_ship24}":
                    return True
                self._json(401, {"errors": [{"code": "unauthorized", "message": "Invalid API key"}]})
                return False

            def do_GET(self):
                chemin = self.path.split("?")[0]
                services.requetes.append(("GET", self.path))
                if chemin == "/api/tags":
                    return self._json(200, {"models": [{"name": m} for m in services.modeles_ollama]})
                if not chemin.startswith("/public/v1/trackers"):
                    return self._json(404, {})
                if not self._cle_valide():
                    return
                if chemin == "/public/v1/trackers":
                    return self._json(200, {"data": {"trackers": list(reversed(services.suivis))}})
                identifiant = chemin.split("/")[4]
                suivi = next((s for s in services.suivis if s["trackerId"] == identifiant), None)
                if suivi is None:
                    return self._json(404, {"errors": [{"code": "tracker_not_found"}]})
                statut = services.statuts.get(suivi["trackingNumber"], "pending")
                self._json(200, {"data": {"trackings": [{
                    "tracker": suivi, "shipment": {"statusMilestone": statut},
                    "events": [] if statut == "pending" else [{
                        "status": f"Statut {statut}", "occurrenceDatetime": "2026-11-16T10:00:00",
                        "location": "Lyon", "statusMilestone": statut, "courierCode": "colissimo"}]}]}})

            def do_POST(self):
                chemin = self.path.split("?")[0]
                services.requetes.append(("POST", chemin))
                corps = self._corps()
                if chemin.startswith("/api/webhooks/"):
                    if services.discord_en_panne:
                        return self._json(500, {})
                    services.messages_discord.append(corps.get("content", ""))
                    self.send_response(204)
                    self.send_header("Content-Length", "0")
                    self.end_headers()
                    return
                if chemin == "/api/show":
                    if corps.get("model") not in services.modeles_ollama:
                        return self._json(404, {"error": f"model '{corps.get('model')}' not found"})
                    capacites = ["completion"] + (["vision"] if services.vision else [])
                    return self._json(200, {"capabilities": capacites, "details": {"family": "gemma3"}})
                if chemin == "/api/chat":
                    services.demandes_ollama.append(corps)
                    if corps.get("model") not in services.modeles_ollama:
                        return self._json(404, {"error": f"model '{corps.get('model')}' not found, try pulling it first"})
                    if services.juger is not None:
                        reponse = services.juger(corps["messages"][-1]["content"])
                    else:
                        reponse = services.modele.repondre(corps)
                    if not corps.get("stream", True):
                        return self._json(200, {"message": {"role": "assistant", "content": reponse}, "done": True})
                    return self._flux(reponse)
                if chemin == "/public/v1/trackers":
                    if not self._cle_valide():
                        return
                    if services.quota_epuise:
                        return self._json(403, {"errors": [{"code": "quota_limit_reached"}]})
                    suivi = {"trackerId": f"trk-{len(services.suivis) + 1}",
                             "trackingNumber": corps.get("trackingNumber", ""),
                             "createdAt": datetime.now().strftime("%Y-%m-%dT%H:%M:%S.000Z")}
                    services.suivis.append(suivi)
                    return self._json(201, {"data": {"tracker": suivi}})
                self._json(404, {})

        self._serveur = _Serveur(("127.0.0.1", 0), Traitement)
        self._serveur.handle_error = lambda *arguments: None    # client qui raccroche : sans importance ici
        self.url = f"http://127.0.0.1:{self._serveur.server_address[1]}"
        self.webhook = f"{self.url}/api/webhooks/123456789012345678/abc-DEF_123"
        threading.Thread(target=self._serveur.serve_forever, daemon=True).start()

    def ajouter_suivis(self, nombre: int, mois: str) -> None:
        """Suivis déjà créés chez Ship24 (par exemple par un autre outil) pendant le mois « AAAA-MM »."""
        for _ in range(nombre):
            self.suivis.append({"trackerId": f"trk-{len(self.suivis) + 1}", "trackingNumber": f"X{len(self.suivis)}",
                                "createdAt": f"{mois}-05T08:00:00.000Z"})

    def arreter(self) -> None:
        self._serveur.shutdown()
        self._serveur.server_close()
