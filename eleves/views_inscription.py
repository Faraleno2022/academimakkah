"""Inscription publique avec badge PDF, et suivi des inscriptions par l'académie."""
import logging
import uuid
from datetime import timedelta

from django.conf import settings
from django.contrib import messages
from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.core.files.base import ContentFile
from django.core.paginator import Paginator
from django.db import IntegrityError, transaction
from django.http import FileResponse, Http404, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone, translation
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.debug import sensitive_post_parameters
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from utilisateurs.utils import filter_by_user_school
from .badge_inscription import envoyer_badge, generer_badge, nom_fichier
from .forms_inscription import AffecterInscriptionForm, InscriptionForm
from .import_eleves import _annee_scolaire_courante
from .models import Classe, Ecole, Eleve, HistoriqueEleve, Responsable
from .models_inscription import InscriptionEnLigne
from .services_collecte import cle_nom
from .suivi_listes import classes_visibles
from .views_collecte import gestion_requise

logger = logging.getLogger(__name__)

ENVOIS_PAR_HEURE_ET_IP = 30
ENVOIS_PAR_HEURE = 300
# Classe d'accueil par public : code matricule (repère stable si l'académie la
# renomme) et nom initial.
CLASSES_ACCUEIL = {'ENFANT': ('ENF', 'INSCRIPTIONS ENFANTS'), 'FEMME': ('FEM', 'INSCRIPTIONS FEMMES')}


def ecole_du_site():
    """École à laquelle rattacher les inscriptions du site."""
    ecoles = list(Ecole.objects.filter(nom__icontains='makkah')[:2]) or list(Ecole.objects.all()[:2])
    return ecoles[0] if len(ecoles) == 1 else None


def trop_d_envois(request):
    ip = request.META.get('HTTP_X_REAL_IP') or request.META.get('REMOTE_ADDR', '')
    cle = f'inscription_{ip.strip()}'
    cache.add(cle, 0, 3600)
    try:
        nombre = cache.incr(cle)
    except ValueError:
        nombre = 1
    return nombre > ENVOIS_PAR_HEURE_ET_IP or InscriptionEnLigne.objects.filter(
        cree_le__gte=timezone.now() - timedelta(hours=1)).count() >= ENVOIS_PAR_HEURE


def prive(response):
    """Pages liées à une personne : ni cache, ni indexation, ni fuite du lien."""
    response['Cache-Control'] = 'private, no-store, max-age=0'
    response['Referrer-Policy'] = 'same-origin'
    response['X-Robots-Tag'] = 'noindex, nofollow'
    return response


def liens_langue():
    return {'url_langue_fr': reverse('inscription'), 'url_langue_en': reverse('inscription_en')}


@never_cache
@require_http_methods(['GET', 'POST'])
@csrf_protect
@sensitive_post_parameters()
def inscription(request, langue='fr'):
    with translation.override(langue):
        form, erreur, status = InscriptionForm(langue=langue), '', 200
        if request.method == 'POST':
            form = InscriptionForm(request.POST, request.FILES, langue=langue)
            if form.is_valid():
                if form.cleaned_data['site_web']:
                    return redirect('home_en' if langue == 'en' else 'home')
                existante = InscriptionEnLigne.objects.filter(token=form.cleaned_data['token']).first()
                if existante and all(
                    getattr(existante, champ) == form.cleaned_data[champ]
                    for champ in ('prenom', 'nom', 'date_naissance')
                ):
                    return redirect('inscription_confirmee', token=existante.token)
                if existante:  # retour arrière puis inscription d'une autre personne
                    form.cleaned_data['token'] = uuid.uuid4()
                if trop_d_envois(request):
                    erreur = form.texte(
                        "Trop d'inscriptions rapprochées. Réessayez dans une heure ou écrivez-nous sur WhatsApp.",
                        'Too many enrolments in a short time. Try again in an hour or message us on WhatsApp.')
                    status = 429
                else:
                    try:
                        with transaction.atomic():
                            nouvelle = form.save(ecole=ecole_du_site())
                    except IntegrityError:  # même formulaire reçu au même instant
                        nouvelle = get_object_or_404(InscriptionEnLigne, token=form.cleaned_data['token'])
                    else:
                        creer_eleve_automatique(nouvelle)
                        envoyer_badge(nouvelle, request.build_absolute_uri(
                            reverse('inscription_badge', args=[nouvelle.token])))
                    return redirect('inscription_confirmee', token=nouvelle.token)
            else:
                status = 400
        return render(request, 'public/inscription.html', {
            'langue': langue, 'form': form, 'erreur': erreur, 'email_actif': settings.EMAIL_ACTIF,
            'programmes': InscriptionEnLigne.PROGRAMMES, 'formules': form.formules(), **liens_langue(),
        }, status=status)


@require_GET
def inscription_confirmee(request, token):
    objet = get_object_or_404(InscriptionEnLigne, token=token)
    return prive(render(request, 'public/inscription_confirmee.html', {
        'inscription': objet, 'langue': objet.langue, **liens_langue(),
    }))


def reponse_badge(objet):
    response = HttpResponse(generer_badge(objet), content_type='application/pdf')
    response['Content-Disposition'] = f'attachment; filename="{nom_fichier(objet)}"'
    return prive(response)


@require_GET
def inscription_badge(request, token):
    return reponse_badge(get_object_or_404(InscriptionEnLigne, token=token))


# --- Suivi par l'académie ---------------------------------------------------

def inscriptions_visibles(user):
    return filter_by_user_school(
        InscriptionEnLigne.objects.select_related('eleve__classe'), user, 'ecole')


@gestion_requise
@require_GET
def liste_inscriptions(request):
    inscriptions = inscriptions_visibles(request.user)
    statut = request.GET.get('statut', 'nouvelles')
    if statut == 'nouvelles':
        inscriptions = inscriptions.filter(eleve__isnull=True)
    elif statut != 'toutes':
        raise Http404
    return render(request, 'eleves/inscriptions/liste.html', {
        'page_obj': Paginator(inscriptions, 25).get_page(request.GET.get('page')),
        'classes': classes_visibles(request), 'statut_selectionne': statut,
    })


@gestion_requise
@require_GET
def photo_inscription(request, pk):
    objet = get_object_or_404(inscriptions_visibles(request.user), pk=pk)
    try:
        return prive(FileResponse(objet.photo.open('rb'), content_type='image/jpeg'))
    except OSError:
        raise Http404


@gestion_requise
@require_GET
def badge_inscription(request, pk):
    return reponse_badge(get_object_or_404(inscriptions_visibles(request.user), pk=pk))


@gestion_requise
@require_POST
def supprimer_inscription(request, pk):
    objet = get_object_or_404(inscriptions_visibles(request.user), pk=pk)
    numero, photo = objet.numero, objet.photo
    objet.delete()
    photo.delete(save=False)
    messages.success(request, f'Inscription {numero} et sa photo supprimées.')
    return redirect('eleves:liste_inscriptions')


@gestion_requise
@require_POST
def affecter_inscription(request, pk):
    get_object_or_404(inscriptions_visibles(request.user), pk=pk)
    form = AffecterInscriptionForm(request.POST, classes=classes_visibles(request))
    if not form.is_valid():
        messages.error(request, 'Choisissez une classe.')
        return redirect('eleves:liste_inscriptions')
    try:
        eleve = creer_eleve(pk, request.user, **form.cleaned_data)
    except ValidationError as exc:
        messages.error(request, exc.messages[0])
    except IntegrityError:
        messages.error(request, "Une création simultanée empêche l'attribution du matricule. Réessayez.")
    else:
        if eleve:
            messages.success(request, f'Dossier élève créé : {eleve.matricule} – {eleve.nom_complet}.')
        else:
            messages.info(request, 'Cette inscription a déjà un dossier élève.')
    return redirect('eleves:liste_inscriptions')


def classe_accueil(ecole, public):
    """Classe d'accueil de l'année la plus récente (celle qu'affiche la liste des élèves)."""
    code, nom = CLASSES_ACCUEIL[public]
    annee = (
        Classe.objects.filter(ecole=ecole).order_by('-annee_scolaire')
        .values_list('annee_scolaire', flat=True).first()
    ) or _annee_scolaire_courante()
    classe = Classe.objects.filter(ecole=ecole, annee_scolaire=annee, code_matricule=code).order_by('pk').first()
    return classe or Classe.objects.get_or_create(
        ecole=ecole, nom=nom, annee_scolaire=annee,
        defaults={'niveau': 'PRIMAIRE_1', 'code_matricule': code, 'capacite_max': 500},
    )[0]


def deja_eleve(objet, classe):
    """Même personne déjà dans l'école cette année : même nom, sans date de naissance différente."""
    return any(
        cle_nom(e.nom) == cle_nom(objet.nom) and cle_nom(e.prenom) == cle_nom(objet.prenom)
        and (not e.date_naissance or not objet.date_naissance or e.date_naissance == objet.date_naissance)
        for e in Eleve.objects.filter(
            classe__ecole=classe.ecole, classe__annee_scolaire=classe.annee_scolaire,
        ).only('nom', 'prenom', 'date_naissance')
    )


def creer_eleve_automatique(objet):
    """Fait apparaître l'inscription dans la liste des élèves, verrouillée jusqu'au
    premier paiement. En cas de doublon ou d'erreur, elle reste « Sans dossier »
    dans le suivi des inscriptions, sans jamais bloquer l'apprenant(e)."""
    if not objet.ecole_id:
        logger.warning('Inscription %s sans école : dossier élève à créer à la main', objet.numero)
        return
    try:
        with transaction.atomic():
            classe = classe_accueil(objet.ecole, objet.public)
            if not deja_eleve(objet, classe):
                creer_eleve(objet.pk, None, classe, verrouiller=True, confirmer_homonyme=True)
    except Exception:
        logger.exception("Dossier élève de l'inscription %s non créé", objet.numero)


@transaction.atomic
def creer_eleve(pk, user, classe, verrouiller, confirmer_homonyme):
    """Crée le dossier élève d'une inscription ; None s'il existe déjà."""
    Classe.objects.select_for_update().get(pk=classe.pk)
    objet = InscriptionEnLigne.objects.select_for_update().get(pk=pk)
    if objet.eleve_id:
        return None
    if not confirmer_homonyme and any(
        cle_nom(e.nom) == cle_nom(objet.nom) and cle_nom(e.prenom) == cle_nom(objet.prenom)
        for e in Eleve.objects.filter(classe=classe).only('nom', 'prenom')
    ):
        raise ValidationError(
            f"{objet.nom_complet} : un élève de mêmes prénom et nom existe déjà dans cette classe. "
            "Cochez « Homonyme » pour créer quand même le dossier.")
    responsable = Responsable.objects.create(
        prenom=objet.prenom_responsable or objet.prenom, nom=objet.nom_responsable or objet.nom,
        relation='AUTRE', telephone=objet.telephone, email=objet.email or None, adresse='',
    )
    eleve = Eleve(
        prenom=objet.prenom, nom=objet.nom, sexe=objet.sexe, date_naissance=objet.date_naissance,
        classe=classe, date_inscription=timezone.localtime(objet.cree_le).date(),
        import_verrouille=verrouiller, responsable_principal=responsable, cree_par=user,
    )
    try:
        with objet.photo.open('rb') as photo:
            eleve.photo.save(f'{uuid.uuid4().hex}.jpg', ContentFile(photo.read()), save=False)
    except OSError:
        pass  # fichier absent du serveur : le dossier se crée sans photo
    eleve.save()
    HistoriqueEleve.objects.create(
        eleve=eleve, action='CREATION', utilisateur=user,
        description=(
            f"Dossier créé depuis l'inscription en ligne {objet.numero}. "
            + ' · '.join(filter(None, [
                objet.get_modalite_display(), objet.heures and f'{objet.heures} heures',
                objet.cours_choisis, objet.tarif,
            ])) + '.'
        ),
    )
    objet.eleve, objet.traite_par = eleve, user
    objet.ecole = objet.ecole or classe.ecole
    objet.save(update_fields=['eleve', 'traite_par', 'ecole'])
    return eleve
