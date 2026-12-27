"""Formulaire public d'inscription (français / anglais) et contrôle de la photo."""
import io
import re
import unicodedata
import uuid

from django import forms
from django.core.files.base import ContentFile
from django.utils import timezone
from PIL import Image, ImageOps

from .forms_collecte import styliser
from .models_inscription import InscriptionEnLigne

TAILLE_MAX_PHOTO = 10 * 1024 * 1024
PIXELS_MAX_PHOTO = 60_000_000
DIMENSIONS_PHOTO = (720, 900)


def preparer_photo(fichier):
    """Photo portrait en JPEG, redressée et sans métadonnées (dont la position GPS)."""
    fichier.seek(0)
    with Image.open(fichier) as source:
        if source.format not in ('JPEG', 'MPO', 'PNG', 'WEBP') or source.width * source.height > PIXELS_MAX_PHOTO:
            raise ValueError('Photo non prise en charge')
        image = ImageOps.exif_transpose(source).convert('RGBA')
    image = ImageOps.fit(image, DIMENSIONS_PHOTO, method=Image.Resampling.LANCZOS, centering=(0.5, 0.35))
    fond = Image.new('RGB', image.size, 'white')
    fond.paste(image, mask=image.getchannel('A'))
    sortie = io.BytesIO()
    fond.save(sortie, format='JPEG', quality=88)
    return ContentFile(sortie.getvalue(), name='photo.jpg')


def nettoyer_nom(valeur):
    """Nom sur une ligne, limité aux lettres que les polices du badge savent écrire."""
    resultat = ''
    for lettre in ' '.join(unicodedata.normalize('NFC', valeur).split()):
        try:
            lettre.encode('cp1252')
        except UnicodeEncodeError:
            lettre = unicodedata.normalize('NFKD', lettre)[0]
            lettre.encode('cp1252')
        resultat += lettre
    if not any(c.isalpha() for c in resultat) or re.search(r'[<>{}\[\]\\|=;]', resultat):
        raise ValueError('Nom invalide')
    return resultat


class InscriptionForm(forms.ModelForm):
    # Reconnaît un formulaire envoyé deux fois (double clic, réseau lent).
    token = forms.UUIDField(widget=forms.HiddenInput)
    # Champ piège : invisible, seuls les robots le remplissent.
    site_web = forms.CharField(required=False, widget=forms.TextInput(
        attrs={'tabindex': '-1', 'autocomplete': 'off'}))
    matieres = forms.MultipleChoiceField(widget=forms.CheckboxSelectMultiple)

    class Meta:
        model = InscriptionEnLigne
        fields = (
            'public', 'prenom', 'nom', 'sexe', 'date_naissance', 'photo', 'modalite',
            'prenom_responsable', 'nom_responsable', 'telephone', 'email',
        )
        widgets = {
            'date_naissance': forms.DateInput(format='%Y-%m-%d', attrs={'type': 'date'}),
            'photo': forms.FileInput(attrs={'accept': 'image/jpeg,image/png,image/webp'}),
            'telephone': forms.TextInput(attrs={
                'type': 'tel', 'autocomplete': 'tel', 'placeholder': '+224 6XX XX XX XX'}),
            'email': forms.EmailInput(attrs={'autocomplete': 'email'}),
        }

    def __init__(self, *args, langue='fr', **kwargs):
        super().__init__(*args, **kwargs)
        self.langue = langue
        t = self.texte
        self.fields['token'].initial = uuid.uuid4
        libelles = {
            'public': t("L'inscription concerne", 'Who is enrolling?'),
            'prenom': t("Prénom de l'apprenant(e)", "Learner's first name"),
            'nom': t("Nom de l'apprenant(e)", "Learner's last name"),
            'sexe': t('Sexe', 'Sex'),
            'date_naissance': t('Date de naissance', 'Date of birth'),
            'photo': t('Photo', 'Photo'),
            'modalite': t('Mode de cours', 'Course format'),
            'matieres': t('Cours choisis (un ou plusieurs)', 'Chosen courses (one or more)'),
            'prenom_responsable': t('Prénom du parent', "Parent's first name"),
            'nom_responsable': t('Nom du parent', "Parent's last name"),
            'telephone': t('Téléphone / WhatsApp', 'Phone / WhatsApp'),
            'email': t('E-mail', 'Email'),
        }
        for nom, libelle in libelles.items():
            self.fields[nom].label = libelle
        vide = [('', t('Choisir…', 'Select…'))]
        self.fields['public'].choices = vide + [
            ('ENFANT', t('Un enfant', 'A child')), ('FEMME', t('Une femme', 'A woman'))]
        self.fields['sexe'].choices = vide + [('F', t('Féminin', 'Female')), ('M', t('Masculin', 'Male'))]
        self.fields['modalite'].choices = vide + [
            ('EN_LIGNE', t('En ligne', 'Online')), ('PRESENTIEL', t('En présentiel', 'In person'))]
        self.fields['matieres'].choices = [
            (code, t(*libelles)) for code, libelles in InscriptionEnLigne.MATIERES.items()]
        self.fields['matieres'].error_messages['required'] = t(
            'Choisissez au moins un cours.', 'Choose at least one course.')
        styliser(self)
        self.fields['matieres'].widget.attrs['class'] = 'form-check-input'
        for nom, champ in self.fields.items():
            if self.is_bound and nom in self.errors:
                champ.widget.attrs['class'] = champ.widget.attrs.get('class', '') + ' is-invalid'

    def formules(self):
        """Heures et tarif par public, mode et nombre de cours, pour l'affichage immédiat."""
        resultat = {}
        for public, programme in InscriptionEnLigne.PROGRAMMES.items():
            for modalite in InscriptionEnLigne.Modalite.values:
                for nombre in range(1, len(programme) + 1):
                    heures, montant, devise = InscriptionEnLigne.calculer_formule(public, modalite, nombre)
                    resultat[f'{public}-{modalite}-{nombre}'] = ' · '.join(filter(None, [
                        self.texte(f'{nombre} cours', f"{nombre} course{'s' if nombre > 1 else ''}"),
                        heures and self.texte(f'{heures} heures', f'{heures} hours'),
                        InscriptionEnLigne.ecrire_tarif(montant, devise, self.langue == 'en'),
                    ]))
        return resultat

    def texte(self, fr, en):
        return en if self.langue == 'en' else fr

    def _nom(self, champ):
        valeur = self.cleaned_data[champ]
        if not valeur:
            return valeur
        try:
            return nettoyer_nom(valeur)
        except ValueError:
            raise forms.ValidationError(self.texte(
                'Écrivez ce nom en lettres latines (A à Z).', 'Write this name in Latin letters (A to Z).'))

    def clean_prenom(self):
        return self._nom('prenom')

    def clean_nom(self):
        return self._nom('nom')

    def clean_prenom_responsable(self):
        return self._nom('prenom_responsable')

    def clean_nom_responsable(self):
        return self._nom('nom_responsable')

    def clean_date_naissance(self):
        date = self.cleaned_data['date_naissance']
        if date and (date > timezone.localdate() or date.year < 1900):
            raise forms.ValidationError(self.texte(
                'Vérifiez la date de naissance.', 'Check the date of birth.'))
        return date

    def clean_telephone(self):
        telephone = re.sub(r'[\s().-]', '', self.cleaned_data['telephone'])
        if telephone.startswith('00'):
            telephone = '+' + telephone[2:]
        if not re.fullmatch(r'\+?[0-9]{8,15}', telephone):
            raise forms.ValidationError(self.texte(
                "Numéro invalide. Ajoutez l'indicatif du pays, par exemple +224 627 00 00 00.",
                'Invalid number. Include the country code, for example +224 627 00 00 00.'))
        if re.fullmatch(r'6[0-9]{8}', telephone):  # mobile guinéen sans indicatif
            telephone = '+224' + telephone
        return telephone

    def clean_photo(self):
        photo = self.cleaned_data['photo']
        if photo.size > TAILLE_MAX_PHOTO:
            raise forms.ValidationError(self.texte(
                'Photo trop lourde (10 Mo au maximum).', 'Photo too large (10 MB maximum).'))
        try:
            return preparer_photo(photo)
        except (ValueError, OSError, SyntaxError, Image.DecompressionBombError):
            raise forms.ValidationError(self.texte(
                'Photo illisible. Choisissez une image JPEG, PNG ou WebP.',
                'Unreadable photo. Choose a JPEG, PNG or WebP image.'))

    def clean(self):
        donnees = super().clean()
        obligatoire = self.texte('Ce champ est obligatoire.', 'This field is required.')
        public = donnees.get('public')
        if public == 'ENFANT':
            for champ in ('prenom_responsable', 'nom_responsable'):
                if champ not in self.errors and not donnees.get(champ):
                    self.add_error(champ, obligatoire)
        elif public == 'FEMME':
            donnees.update(prenom_responsable='', nom_responsable='')
            if donnees.get('sexe') == 'M':
                self.add_error('sexe', self.texte(
                    'Les cours pour adultes sont réservés aux femmes.', 'Adult courses are for women only.'))
        matieres = donnees.get('matieres')
        if public and matieres and not set(matieres) <= set(InscriptionEnLigne.PROGRAMMES[public]):
            self.add_error('matieres', self.texte(
                "Un des cours choisis n'est pas proposé pour ce public.",
                'One of the chosen courses is not available for this audience.'))
        return donnees

    def save(self, ecole=None):
        inscription = super().save(commit=False)
        inscription.token = self.cleaned_data['token']
        matieres = self.cleaned_data['matieres']
        inscription.matieres = ','.join(matieres)
        # Heures et prix calculés ici : ceux affichés par le navigateur ne font pas foi.
        inscription.heures, inscription.montant, inscription.devise = InscriptionEnLigne.calculer_formule(
            inscription.public, inscription.modalite, len(matieres))
        inscription.langue = self.langue
        inscription.ecole = ecole
        inscription.save()
        return inscription


class AffecterInscriptionForm(forms.Form):
    classe = forms.ModelChoiceField(queryset=None, empty_label='Choisir une classe…')
    verrouiller = forms.BooleanField(required=False)
    confirmer_homonyme = forms.BooleanField(required=False)

    def __init__(self, *args, classes, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['classe'].queryset = classes
