"""Badge d'inscription en PDF (format A7, pour porte-badge) et envoi par e-mail."""
import io
import logging

from django.conf import settings
from django.core.mail import EmailMessage, get_connection
from django.utils import timezone
from PIL import Image
from reportlab.lib.colors import HexColor
from reportlab.lib.units import mm
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.pdfgen import canvas

logger = logging.getLogger(__name__)

VERT, OR, OR_FONCE = HexColor('#12352B'), HexColor('#C9A24B'), HexColor('#7A5C17')
IVOIRE, TEXTE = HexColor('#FAF6EE'), HexColor('#3E5A50')
LARGEUR, HAUTEUR = 74 * mm, 105 * mm


def _centrer(c, texte, y, police, taille, taille_min, couleur, largeur=LARGEUR - 10 * mm):
    """Texte centré, réduit puis abrégé pour ne jamais dépasser du badge."""
    while taille > taille_min and stringWidth(texte, police, taille) > largeur:
        taille -= .5
    if stringWidth(texte, police, taille) > largeur:
        while stringWidth(texte + '…', police, taille) > largeur:
            texte = texte[:-1].rstrip()
        texte += '…'
    c.setFillColor(couleur)
    c.setFont(police, taille)
    c.drawCentredString(LARGEUR / 2, y, texte)


def _image(champ):
    """Image prête à dessiner, ou None si le fichier manque ou est illisible."""
    if not champ:
        return None
    try:
        with champ.storage.open(champ.name) as fichier, Image.open(fichier) as image:
            return ImageReader(image.convert('RGBA' if image.mode in ('RGBA', 'LA', 'P') else 'RGB'))
    except (OSError, ValueError, SyntaxError):
        logger.warning('Image de badge illisible : %s', champ.name)
        return None


def generer_badge(inscription):
    """Contenu PDF du badge."""
    en = inscription.langue == 'en'

    def t(fr, anglais):
        return anglais if en else fr

    tampon = io.BytesIO()
    c = canvas.Canvas(tampon, pagesize=(LARGEUR, HAUTEUR))
    c.setTitle(f"{t('Badge', 'Badge')} {inscription.numero}")
    c.setAuthor('Académie Makkah')
    c.setFillColor(IVOIRE)
    c.rect(0, 0, LARGEUR, HAUTEUR, stroke=0, fill=1)

    # En-tête
    c.setFillColor(VERT)
    c.rect(0, HAUTEUR - 23 * mm, LARGEUR, 23 * mm, stroke=0, fill=1)
    c.setFillColor(OR)
    c.rect(0, HAUTEUR - 24.2 * mm, LARGEUR, 1.2 * mm, stroke=0, fill=1)
    _centrer(c, 'Académie Makkah', HAUTEUR - 11.5 * mm, 'Times-Bold', 19, 12, IVOIRE)
    _centrer(c, t("BADGE D'INSCRIPTION", 'ENROLMENT BADGE'), HAUTEUR - 18 * mm, 'Helvetica-Bold', 7.5, 6, OR)
    # Photo
    l_photo, h_photo = 28 * mm, 35 * mm
    x, y = (LARGEUR - l_photo) / 2, HAUTEUR - 63 * mm
    photo = _image(inscription.photo)
    if photo:
        c.drawImage(photo, x, y, l_photo, h_photo, mask='auto')
    else:
        _centrer(c, (inscription.prenom[:1] + inscription.nom[:1]).upper(), y + 14 * mm, 'Times-Bold', 30, 20, OR_FONCE)
    c.setStrokeColor(OR)
    c.setLineWidth(1.5)
    c.rect(x, y, l_photo, h_photo, stroke=1, fill=0)

    # Identité
    _centrer(c, inscription.prenom, HAUTEUR - 70 * mm, 'Times-Bold', 14, 8, VERT)
    _centrer(c, inscription.nom.upper(), HAUTEUR - 76 * mm, 'Times-Bold', 14, 8, VERT)
    public = {
        'ENFANT': t('Cours enfants', "Children's courses"), 'FEMME': t('Cours femmes', "Women's courses"),
    }[inscription.public]
    modalite = {
        'EN_LIGNE': t('En ligne', 'Online'), 'PRESENTIEL': t('En présentiel', 'In person'),
    }[inscription.modalite]
    details = f"{public} · {modalite}"
    if inscription.heures:
        details += f" · {inscription.heures} {t('heures', 'hours')}"
    _centrer(c, details, HAUTEUR - (80 if inscription.matieres else 82) * mm, 'Helvetica', 8, 6, TEXTE)
    if inscription.matieres:
        _centrer(c, inscription.cours_choisis_langue, HAUTEUR - 83.3 * mm, 'Helvetica', 7.5, 5, TEXTE)
    _centrer(c, f"N° {inscription.numero}" if not en else f"No. {inscription.numero}",
             HAUTEUR - 88 * mm, 'Helvetica-Bold', 10, 7, OR_FONCE)
    date = timezone.localtime(inscription.cree_le).strftime('%d/%m/%Y')
    _centrer(c, t(f'Inscription du {date}', f'Enrolled on {date}'), HAUTEUR - 92.5 * mm, 'Helvetica', 6.5, 6, TEXTE)

    # Pied
    c.setFillColor(VERT)
    c.rect(0, 0, LARGEUR, 9 * mm, stroke=0, fill=1)
    _centrer(c, '+224 627 65 01 70 · academiemakkah@gmail.com', 3.5 * mm, 'Helvetica', 7, 5, IVOIRE)
    c.showPage()
    c.save()
    return tampon.getvalue()


def nom_fichier(inscription):
    return f'badge-{inscription.numero}.pdf'


def envoyer_badge(inscription, url_badge, pdf=None):
    """Envoie le badge en pièce jointe. Renvoie False sans jamais bloquer l'inscription."""
    if not inscription.email or not settings.EMAIL_ACTIF:
        return False
    if inscription.langue == 'en':
        sujet = f'Your enrolment badge – {inscription.numero}'
        corps = (
            f"Assalamu alaykum,\n\n{inscription.nom_complet} is enrolled at Académie Makkah "
            f"under number {inscription.numero}. The badge is attached as a PDF.\n\n"
            f"You can also download it again here:\n{url_badge}\n\n"
            "This link is personal: do not share it.\n\nAcadémie Makkah\n+224 627 65 01 70"
        )
    else:
        sujet = f"Votre badge d'inscription – {inscription.numero}"
        corps = (
            f"Assalamou alaykoum,\n\nL'inscription de {inscription.nom_complet} à l'Académie Makkah est "
            f"enregistrée sous le numéro {inscription.numero}. Le badge est joint à ce message en PDF.\n\n"
            f"Vous pouvez aussi le télécharger à nouveau ici :\n{url_badge}\n\n"
            "Ce lien est personnel : ne le partagez pas.\n\nAcadémie Makkah\n+224 627 65 01 70"
        )
    try:
        message = EmailMessage(sujet, corps, to=[inscription.email], connection=get_connection(timeout=15))
        message.attach(nom_fichier(inscription), pdf or generer_badge(inscription), 'application/pdf')
        message.send()
    except Exception:  # serveur d'e-mail en panne : le badge reste téléchargeable
        logger.exception("Envoi du badge %s impossible", inscription.numero)
        return False
    inscription.badge_envoye_le = timezone.now()
    inscription.save(update_fields=['badge_envoye_le'])
    return True
