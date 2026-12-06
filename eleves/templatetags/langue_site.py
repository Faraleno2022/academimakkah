"""Textes bilingues (français / anglais) de la page d'accueil publique.

La page d'accueil existe en deux langues : « / » en français et « /en/ » en
anglais. La vue place ``langue`` ('fr' ou 'en') dans le contexte ; les autres
pages n'en ont pas et restent en français.

Les deux versions d'un texte sont écrites côte à côte dans le gabarit, sans
fichier de traduction à compiler :

    {% load langue_site %}
    {% tr "Nos cours" "Our courses" %}

Le texte choisi est échappé comme toute variable de gabarit.
"""
from django import template

register = template.Library()


@register.simple_tag(takes_context=True)
def tr(context, fr, en):
    """Renvoie ``en`` sur la version anglaise de la page, ``fr`` sinon."""
    return en if context.get('langue') == 'en' else fr
