"""Inscription en ligne des apprenants, depuis le site public.

Une inscription est acceptée dès sa réception et donne droit à un badge PDF.
Le dossier élève est créé aussitôt dans la classe d'accueil du public concerné ;
l'académie transfère ensuite l'apprenant(e) dans sa classe définitive.
"""
import uuid

from django.conf import settings
from django.db import models
from django.utils import timezone


def chemin_photo(instance, nom_fichier):
    # Nom imprévisible : le dossier media est servi sans contrôle d'accès.
    return f'inscriptions/photos/{uuid.uuid4().hex}.jpg'


class InscriptionEnLigne(models.Model):
    class Public(models.TextChoices):
        ENFANT = 'ENFANT', 'Enfant'
        FEMME = 'FEMME', 'Femme'

    class Modalite(models.TextChoices):
        EN_LIGNE = 'EN_LIGNE', 'En ligne'
        PRESENTIEL = 'PRESENTIEL', 'En présentiel'

    # Cours au choix (français, anglais) et programme de chaque public.
    MATIERES = {
        'CORAN': ('Coran', 'Quran'), 'SIRA': ('Sîra', 'Seerah'), 'HADITH': ('Hadith', 'Hadith'),
        'ARABE': ('Langue arabe', 'Arabic language'), 'FIQH': ('Fiqh', 'Fiqh'),
        'TARBIYA': ('Tarbiya (éducation)', 'Tarbiya (education)'),
    }
    PROGRAMMES = {
        'ENFANT': ('CORAN', 'SIRA', 'HADITH', 'ARABE', 'FIQH'),
        'FEMME': ('CORAN', 'TARBIYA', 'FIQH', 'SIRA'),
    }

    @staticmethod
    def calculer_formule(public, modalite, nombre):
        """(heures, montant, devise) pour un nombre de cours, selon les tarifs de l'accueil.

        Un cours vaut 4 heures. Enfants en présentiel : forfait, sans volume d'heures.
        Femmes : formules de 8 ou 16 heures seulement, arrondies à la formule supérieure.
        """
        if public == 'FEMME':
            return (8, 100_000, 'GNF') if nombre <= 2 else (16, 200_000, 'GNF')
        if modalite == 'PRESENTIEL':
            return None, 200_000, 'GNF'
        return 4 * nombre, 10 * nombre, 'EUR'

    @staticmethod
    def ecrire_tarif(montant, devise, anglais=False):
        if montant is None:
            return ''
        nombre = f'{montant:,}' if anglais else f'{montant:,}'.replace(',', ' ')
        return f"{nombre} {'€' if devise == 'EUR' else devise}"

    token = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    ecole = models.ForeignKey(
        'eleves.Ecole', on_delete=models.SET_NULL, null=True, blank=True,
        related_name='inscriptions_en_ligne',
    )
    langue = models.CharField(max_length=2, default='fr')
    public = models.CharField(max_length=6, choices=Public.choices)
    prenom = models.CharField(max_length=100)
    nom = models.CharField(max_length=100)
    sexe = models.CharField(max_length=1, choices=[('M', 'Masculin'), ('F', 'Féminin')])
    date_naissance = models.DateField(null=True, blank=True)
    photo = models.ImageField(upload_to=chemin_photo)
    modalite = models.CharField(max_length=10, choices=Modalite.choices)
    heures = models.PositiveSmallIntegerField(null=True, blank=True)  # vide : forfait
    # Tarif au moment de l'inscription ; vide pour les premières inscriptions.
    montant = models.PositiveIntegerField(null=True, blank=True)
    devise = models.CharField(max_length=3, blank=True)
    # Codes de MATIERES séparés par des virgules ; vide pour les premières inscriptions.
    matieres = models.CharField(max_length=60, blank=True)
    prenom_responsable = models.CharField(max_length=100, blank=True)
    nom_responsable = models.CharField(max_length=100, blank=True)
    telephone = models.CharField(max_length=20)
    email = models.EmailField(blank=True)
    badge_envoye_le = models.DateTimeField(null=True, blank=True)
    eleve = models.ForeignKey('eleves.Eleve', on_delete=models.SET_NULL, null=True, blank=True)
    traite_par = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
    )
    cree_le = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        verbose_name = 'Inscription en ligne'
        verbose_name_plural = 'Inscriptions en ligne'
        ordering = ['-cree_le', '-pk']

    def __str__(self):
        return f'{self.numero} - {self.nom_complet}'

    @property
    def nom_complet(self):
        return f'{self.prenom} {self.nom}'

    def _libelles_matieres(self, anglais):
        return ', '.join(self.MATIERES[c][anglais] for c in self.matieres.split(',') if c in self.MATIERES)

    @property
    def cours_choisis(self):
        return self._libelles_matieres(False)

    @property
    def cours_choisis_langue(self):
        """Dans la langue choisie par l'apprenant(e), pour le badge et la confirmation."""
        return self._libelles_matieres(self.langue == 'en')

    @property
    def tarif(self):
        return self.ecrire_tarif(self.montant, self.devise)

    @property
    def tarif_langue(self):
        return self.ecrire_tarif(self.montant, self.devise, self.langue == 'en')

    @property
    def numero(self):
        return f'AM-{timezone.localtime(self.cree_le).year}-{self.pk:04d}'
