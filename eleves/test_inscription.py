"""Inscription publique : photo, badge PDF, e-mail et création du dossier élève."""
import io
import shutil
import tempfile
import uuid
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core import mail
from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client, TestCase, override_settings
from django.urls import reverse
from PIL import Image
from pypdf import PdfReader

from paiements.tests.support import MIDDLEWARE_SANS_LICENCE
from .models import Classe, Ecole, Eleve
from .models_inscription import InscriptionEnLigne


def photo(taille=(900, 700), format='JPEG', exif=None):
    tampon = io.BytesIO()
    options = {'exif': exif} if exif else {}
    Image.new('RGB', taille, '#8899aa').save(tampon, format=format, **options)
    return SimpleUploadedFile(f'photo.{format.lower()}', tampon.getvalue(), content_type=f'image/{format.lower()}')


@override_settings(MIDDLEWARE=MIDDLEWARE_SANS_LICENCE, EMAIL_ACTIF=True)
class InscriptionTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.ecole = Ecole.objects.create(nom='Académie Makkah', adresse='Conakry', telephone='+224627650170', directeur='D')
        cls.autre = Ecole.objects.create(nom='Autre école', adresse='Conakry', telephone='+224620111112', directeur='D')
        cls.classe = Classe.objects.create(ecole=cls.ecole, nom='Coran A', niveau='PRIMAIRE_1', annee_scolaire='2026-2027')

    def setUp(self):
        cache.clear()
        media = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, media, ignore_errors=True)
        reglage = override_settings(MEDIA_ROOT=media)
        reglage.enable()
        self.addCleanup(reglage.disable)
        self.url = reverse('inscription')

    def donnees(self, **autres):
        return {
            'token': str(uuid.uuid4()), 'public': 'ENFANT', 'sexe': 'F', 'prenom': 'Aïssatou', 'nom': 'Barry',
            'date_naissance': '2016-05-02', 'photo': photo(), 'modalite': 'EN_LIGNE',
            'matieres': ['CORAN', 'ARABE'],
            'prenom_responsable': 'Mariama', 'nom_responsable': 'Diallo', 'telephone': '627 00 00 00',
            'email': 'parent@example.com', **autres,
        }

    def inscrire(self, **autres):
        reponse = self.client.post(self.url, self.donnees(**autres))
        self.assertEqual(reponse.status_code, 302, getattr(reponse, 'context', None) and reponse.context['form'].errors)
        return InscriptionEnLigne.objects.first()

    def connecter(self, ecole):
        user = get_user_model().objects.create_user(f'u{ecole.pk}', password='test')
        for cle, valeur in dict(ecole=ecole, role='ADMIN', is_validated=True, actif=True, allowed_menus=['eleves']).items():
            setattr(user.profil, cle, valeur)
        user.profil.save()
        client = Client()
        client.force_login(user)
        return client

    def test_inscription_badge_telechargeable_et_envoye(self):
        objet = self.inscrire()
        self.assertEqual((objet.ecole, objet.telephone, objet.heures), (self.ecole, '+224627000000', 8))
        page = self.client.get(reverse('inscription_confirmee', args=[objet.token]))
        self.assertContains(page, objet.numero)
        self.assertContains(page, 'parent@example.com')
        self.assertIn('no-store', page['Cache-Control'])
        badge = self.client.get(reverse('inscription_badge', args=[objet.token]))
        self.assertEqual(badge['Content-Type'], 'application/pdf')
        self.assertIn(f'badge-{objet.numero}.pdf', badge['Content-Disposition'])
        lecteur = PdfReader(io.BytesIO(badge.content))
        self.assertEqual(len(lecteur.pages), 1)
        texte = lecteur.pages[0].extract_text()
        for attendu in ('Aïssatou', 'BARRY', objet.numero, "BADGE D'INSCRIPTION"):
            self.assertIn(attendu, texte)
        self.assertEqual(len(lecteur.pages[0].images), 1)
        self.assertEqual(mail.outbox[0].to, ['parent@example.com'])
        nom, contenu, mime = mail.outbox[0].attachments[0]
        self.assertEqual((nom, mime, contenu[:4]), (f'badge-{objet.numero}.pdf', 'application/pdf', b'%PDF'))
        self.assertEqual(self.client.get(reverse('inscription_badge', args=[uuid.uuid4()])).status_code, 404)

    def test_panne_email_n_empeche_pas_l_inscription(self):
        with patch('eleves.badge_inscription.EmailMessage.send', side_effect=OSError), self.assertLogs('eleves', 'ERROR'):
            objet = self.inscrire()
        self.assertIsNone(objet.badge_envoye_le)
        self.assertContains(self.client.get(reverse('inscription_confirmee', args=[objet.token])), 'téléchargez-le ici')

    def test_photo_redressee_sans_metadonnees(self):
        exif = Image.Exif()
        exif[0x0112] = 6
        exif[0x010F] = 'Marque'
        objet = self.inscrire(photo=photo(exif=exif))
        with Image.open(objet.photo.path) as image:
            self.assertEqual((image.format, image.size, len(image.getexif())), ('JPEG', (720, 900), 0))
        self.assertNotIn('photo', objet.photo.name.rsplit('/')[-1])

    def test_formats_acceptes_et_refuses(self):
        for format in ('PNG', 'WEBP'):
            self.inscrire(photo=photo(format=format))
        for mauvaise in (photo(format='GIF'), SimpleUploadedFile('x.jpg', b'pas une image'), ''):
            self.assertEqual(self.client.post(self.url, self.donnees(photo=mauvaise)).status_code, 400)
        self.assertEqual(InscriptionEnLigne.objects.count(), 2)

    def test_regles_selon_le_public(self):
        femme = self.inscrire(public='FEMME', matieres=['CORAN', 'TARBIYA', 'FIQH'],
                              prenom_responsable='', nom_responsable='')
        self.assertEqual((femme.sexe, femme.heures), ('F', 16))
        reponse = self.client.post(self.url, self.donnees(sexe='', nom_responsable=''))
        self.assertEqual(set(reponse.context['form'].errors), {'sexe', 'nom_responsable'})
        reponse = self.client.post(self.url, self.donnees(public='FEMME', sexe='M', matieres=['CORAN']))
        self.assertEqual(set(reponse.context['form'].errors), {'sexe'})

    def test_choix_des_cours_et_des_heures(self):
        objet = self.inscrire()
        self.assertEqual((objet.heures, objet.cours_choisis), (8, 'Coran, Langue arabe'))
        self.assertContains(self.client.get(reverse('inscription_confirmee', args=[objet.token])), 'Coran, Langue arabe · 8 heures · <strong>20 €</strong>')
        badge = self.client.get(reverse('inscription_badge', args=[objet.token]))
        self.assertIn('Coran, Langue arabe', PdfReader(io.BytesIO(badge.content)).pages[0].extract_text())
        self.assertIn('En ligne · 8 heures · Coran, Langue arabe · 20 €.', objet.eleve.historique.get().description)
        liste = self.connecter(self.ecole).get(reverse('eleves:liste_inscriptions') + '?statut=toutes')
        self.assertContains(liste, 'Coran, Langue arabe')
        for matieres in ([], ['TARBIYA'], ['AUTRE']):
            reponse = self.client.post(self.url, self.donnees(matieres=matieres))
            self.assertEqual(set(reponse.context['form'].errors), {'matieres'})
        # Inscriptions antérieures, sans cours enregistrés
        InscriptionEnLigne.objects.update(matieres='')
        self.assertEqual(self.client.get(reverse('inscription_badge', args=[objet.token])).status_code, 200)

    def test_heures_et_prix_automatiques(self):
        calcul = InscriptionEnLigne.calculer_formule
        self.assertEqual([calcul('ENFANT', 'EN_LIGNE', n)[:2] for n in range(1, 6)],
                         [(4, 10), (8, 20), (12, 30), (16, 40), (20, 50)])
        for mode in ('EN_LIGNE', 'PRESENTIEL'):
            self.assertEqual([calcul('FEMME', mode, n) for n in range(1, 5)],
                             [(8, 100000, 'GNF')] * 2 + [(16, 200000, 'GNF')] * 2)
        objet = self.inscrire(modalite='PRESENTIEL', matieres=['CORAN', 'SIRA', 'HADITH', 'ARABE', 'FIQH'])
        self.assertEqual((objet.heures, objet.tarif), (None, '200 000 GNF'))
        page = self.client.get(reverse('inscription_confirmee', args=[objet.token]))
        self.assertContains(page, '200 000 GNF')
        self.assertNotContains(page, 'None')
        badge = self.client.get(reverse('inscription_badge', args=[objet.token]))
        self.assertNotIn('None', PdfReader(io.BytesIO(badge.content)).pages[0].extract_text())
        reponse = self.client.get(self.url)
        self.assertContains(reponse, 'id="heures"')
        self.assertContains(reponse, 'id="montant"')
        formules = reponse.context['formules']
        self.assertEqual(formules['ENFANT-EN_LIGNE-2'], ['8 heures', '20 €'])
        self.assertEqual(formules['ENFANT-PRESENTIEL-5'], ['Forfait', '200 000 GNF'])
        self.assertEqual(formules['FEMME-EN_LIGNE-3'], ['16 heures', '200 000 GNF'])
        self.assertEqual(self.client.get(reverse('inscription_en')).context['formules']['ENFANT-EN_LIGNE-5'], ['20 hours', '50 €'])

    def test_champ_sexe_pour_tous(self):
        self.assertContains(self.client.get(self.url), 'Sexe *')
        self.assertContains(self.client.get(reverse('inscription_en')), 'Sex *')
        self.assertNotContains(self.client.get(self.url), "enfant est")

    def test_noms_illisibles_sur_le_badge_refuses(self):
        self.assertContains(self.client.post(self.url, self.donnees(prenom='عائشة')), 'lettres latines', status_code=400)
        self.assertEqual(self.inscrire(prenom='Ḥafṣa').prenom, 'Hafsa')

    def test_double_envoi_et_retour_arriere(self):
        token = str(uuid.uuid4())
        self.inscrire(token=token)
        self.inscrire(token=token)
        self.assertEqual(InscriptionEnLigne.objects.count(), 1)
        self.inscrire(token=token, prenom='Fatou')
        self.assertEqual(InscriptionEnLigne.objects.count(), 2)

    def test_robot_et_limite(self):
        self.client.post(self.url, self.donnees(site_web='http://spam'))
        self.assertFalse(InscriptionEnLigne.objects.exists())
        with patch('eleves.views_inscription.ENVOIS_PAR_HEURE_ET_IP', 1):
            self.inscrire()
            self.assertEqual(self.client.post(self.url, self.donnees()).status_code, 429)

    def test_version_anglaise_et_liens_accueil(self):
        self.assertContains(self.client.get('/'), 'href="/inscription/"')
        self.assertContains(self.client.get('/en/'), 'href="/en/inscription/"')
        page = self.client.get(reverse('inscription_en'))
        self.assertContains(page, 'Take a photo')
        self.assertNotContains(page, 'Prendre une photo')
        self.client.post(reverse('inscription_en'), self.donnees())
        objet = InscriptionEnLigne.objects.get()
        badge = self.client.get(reverse('inscription_badge', args=[objet.token]))
        self.assertIn('ENROLMENT BADGE', PdfReader(io.BytesIO(badge.content)).pages[0].extract_text())

    def test_badge_malgre_photo_absente_du_serveur(self):
        objet = self.inscrire()
        objet.photo.storage.delete(objet.photo.name)
        self.assertEqual(self.client.get(reverse('inscription_badge', args=[objet.token])).status_code, 200)

    def test_suivi_reserve_a_l_ecole(self):
        objet = self.inscrire()
        liste = reverse('eleves:liste_inscriptions') + '?statut=toutes'
        self.assertEqual(self.client.get(liste).status_code, 302)
        self.assertNotContains(self.connecter(self.autre).get(liste), objet.numero)
        client = self.connecter(self.ecole)
        self.assertContains(client.get(liste), objet.numero)
        self.assertEqual(client.get(reverse('eleves:photo_inscription', args=[objet.pk]))['Content-Type'], 'image/jpeg')
        self.assertEqual(client.get(reverse('eleves:badge_inscription', args=[objet.pk])).status_code, 200)

    def test_inscription_apparait_dans_la_liste_des_eleves(self):
        self.inscrire()
        self.inscrire(public='FEMME', matieres=['FIQH'], prenom='Kadiatou', nom='Sow')
        enfant, femme = Eleve.objects.get(prenom='AÏSSATOU'), Eleve.objects.get(prenom='KADIATOU')
        self.assertEqual((enfant.classe.nom, femme.classe.nom), ('INSCRIPTIONS ENFANTS', 'INSCRIPTIONS FEMMES'))
        self.assertEqual((enfant.matricule, femme.matricule), ('ENF-001', 'FEM-001'))
        self.assertEqual((enfant.statut, enfant.classe.annee_scolaire), ('ATTENTE_PAIEMENT', '2026-2027'))
        liste = self.connecter(self.ecole).get(reverse('eleves:liste_eleves'))
        self.assertContains(liste, 'ENF-001')
        self.assertContains(liste, 'FEM-001')
        self.assertNotContains(self.connecter(self.autre).get(reverse('eleves:liste_eleves')), 'ENF-001')

    def test_doublon_laisse_a_verifier(self):
        self.inscrire()
        self.assertIsNone(self.inscrire().eleve)
        self.assertEqual(Eleve.objects.count(), 1)
        # Homonyme né un autre jour : autre personne, classe renommée conservée.
        Classe.objects.filter(code_matricule='ENF').update(nom='ACCUEIL')
        self.assertEqual(self.inscrire(date_naissance='2014-01-01').eleve.classe.nom, 'ACCUEIL')

    def test_echec_du_dossier_n_empeche_pas_l_inscription(self):
        with patch('eleves.views_inscription.creer_eleve', side_effect=RuntimeError), self.assertLogs('eleves', 'ERROR'):
            objet = self.inscrire()
        self.assertIsNone(objet.eleve)
        self.assertFalse(Classe.objects.filter(code_matricule='ENF').exists())

    @patch('eleves.views_inscription.creer_eleve_automatique', new=lambda objet: None)
    def test_creation_du_dossier_puis_suppression(self):
        client = self.connecter(self.ecole)
        objet = self.inscrire()
        url = reverse('eleves:affecter_inscription', args=[objet.pk])
        for _ in range(2):
            client.post(url, {'classe': self.classe.pk, 'verrouiller': 'on'})
        eleve = Eleve.objects.get()
        self.assertTrue(eleve.photo and eleve.import_verrouille and eleve.matricule)
        self.assertEqual(eleve.responsable_principal.telephone, '+224627000000')
        self.assertContains(client.get(reverse('eleves:liste_inscriptions') + '?statut=toutes'), eleve.matricule)
        # Homonyme : confirmation demandée
        second = self.inscrire()
        url = reverse('eleves:affecter_inscription', args=[second.pk])
        client.post(url, {'classe': self.classe.pk})
        self.assertEqual(Eleve.objects.count(), 1)
        client.post(url, {'classe': self.classe.pk, 'confirmer_homonyme': 'on'})
        self.assertEqual(Eleve.objects.count(), 2)
        chemin, stockage = objet.photo.name, objet.photo.storage
        client.post(reverse('eleves:supprimer_inscription', args=[objet.pk]))
        self.assertFalse(stockage.exists(chemin))
        eleve.refresh_from_db()
        self.assertTrue(eleve.photo.storage.exists(eleve.photo.name))
