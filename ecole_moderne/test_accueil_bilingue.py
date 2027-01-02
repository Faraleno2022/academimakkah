"""Page d'accueil publique en français (« / ») et en anglais (« /en/ »)."""
from django.test import TestCase
from django.urls import reverse


class AccueilBilingueTests(TestCase):
    def test_accueil_francais_inchange_avec_lien_vers_l_anglais(self):
        response = self.client.get(reverse('home'))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, '<html lang="fr">')
        self.assertContains(response, 'Nos formules')
        self.assertContains(response, 'Pour les femmes')
        self.assertContains(response, '<li>Histoire du prophète Mohamed (PSL)</li>', count=2)
        self.assertContains(response, '<li>Éducation</li>', count=1)
        # Le bloc « enfants en ligne » garde son libellé.
        self.assertContains(response, '<li>Sîra</li>', count=1)
        self.assertContains(response, 'après Ibn Mas‘ûd, qu')
        self.assertContains(response, 'href="/en/" lang="en" hreflang="en"')
        self.assertContains(response, 'hreflang="en" href="http://testserver/en/"')
        self.assertNotContains(response, 'Our packages')

    def test_boutons_facebook(self):
        lien = 'href="https://web.facebook.com/profile.php?id=61598395855057"'
        for nom, libelle in (
            ('home', 'Suivez-nous sur Facebook'),
            ('home_en', 'Follow us on Facebook'),
        ):
            response = self.client.get(reverse(nom))
            self.assertContains(response, libelle, count=1)
            self.assertContains(response, lien, count=2)  # section contact et pied de page

    def test_logo(self):
        for nom, alt in (
            ('home', "Logo de l'Académie Makkah"), ('home_en', 'Académie Makkah logo'),
        ):
            response = self.client.get(reverse(nom))
            self.assertContains(response, alt, count=1)
            self.assertContains(response, 'images/makkah/logo.png?v=', count=1)
            self.assertContains(response, 'images/makkah/logo-120.png?v=', count=1)  # menu
            self.assertContains(response, 'rel="icon"', count=1)

    def test_tarifs(self):
        response = self.client.get(reverse('home'))
        self.assertContains(response, '100 000 GNF', count=1)
        self.assertContains(response, '200 000 GNF', count=2)
        self.assertContains(response, '&nbsp;€', count=5)  # enfants, en ligne
        self.assertContains(response, '20 heures', count=1)  # en ligne seulement

    def test_accueil_anglais_entierement_traduit(self):
        response = self.client.get(reverse('home_en'))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, '<html lang="en">')
        for texte in (
            'Our packages', 'For children', 'For women', '4 hours', '<li>Education</li>',
            'Six subjects', 'Our team', 'Why choose Académie Makkah?',
            'Reported by Ibn Mas‘ûd', 'Join Académie Makkah', 'Our courses', 'Sign in',
            'All rights reserved.', 'content="en_GB"',
        ):
            self.assertContains(response, texte)
        for texte in (
            'Nos formules', 'Pour les enfants', 'Pour les femmes', 'heures', 'Six matières',
            'Notre équipe', 'Rejoignez', 'Nos cours', 'Connexion', 'Tous droits réservés',
            'pensé pour les enfants', 'En présentiel', 'Espace de gestion',
        ):
            self.assertNotContains(response, texte)
        # Les liens du menu restent sur la version anglaise.
        self.assertContains(response, 'href="/en/#tarifs"')
        self.assertContains(response, 'href="/en/" lang="en" hreflang="en" aria-current="page"')
