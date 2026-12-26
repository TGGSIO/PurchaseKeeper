"""IA locale (Ollama) : elle PROPOSE, l'appli VÉRIFIE, vous VALIDEZ.

Tout reste sur ce PC. Chaque valeur chiffrée ou datée proposée par le modèle est contrôlée par du
code ordinaire (présence dans le texte source, dates plausibles, totaux cohérents) ; en cas d'erreur,
le modèle est relancé avec la liste des erreurs (2 corrections au plus), puis le champ est marqué
« À VÉRIFIER » au lieu d'être deviné. Rien n'est enregistré sans un clic.
"""
