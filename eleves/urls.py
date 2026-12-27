from django.urls import path
from . import views
from . import views_collecte
from .assistant_saisie import assistant_eleve, assistant_eleves_excel, assistant_eleves_importer
from .views_paiements_actifs import actifs_paiements
from .views_repartition import repartir_importes
from .doublons import doublons_eleves
from .views_import import (
    importer_eleves,
    telecharger_template_eleves,
    exporter_eleves_classe,
    exporter_tous_eleves_template,
)
from .views_nouvelle_annee import (
    nouvelle_annee_apercu,
    nouvelle_annee_creer,
    gestion_annees,
    changer_annee_active,
)
from .annulation_annee import annuler_annee

from .views_inscription import (
    affecter_inscription, badge_inscription, liste_inscriptions, photo_inscription, supprimer_inscription,
)

app_name = 'eleves'

urlpatterns = [
    path('collecte/', views_collecte.gestion_collecte, name='gestion_collecte'),
    path('collecte/<int:pk>/', views_collecte.detail_collecte, name='detail_collecte'),
    path('collecte/proposition/<int:pk>/', views_collecte.verifier_proposition, name='verifier_proposition'),
    path('actifs-paiements/', actifs_paiements, name='actifs_paiements'),
    path('importes/repartir/', repartir_importes, name='repartir_importes'),
    path('doublons/', doublons_eleves, name='doublons_eleves'),
    # Liste et recherche des élèves
    path('', views.liste_eleves, name='liste_eleves'),
    path('liste/', views.liste_eleves, name='liste_eleves'),
    
    # Détails d'un élève
    path('<int:eleve_id>/', views.detail_eleve, name='detail_eleve'),
    
    # Gestion des élèves
    path('ajouter/', views.ajouter_eleve, name='ajouter_eleve'),
    path('ajouter/assistant/', assistant_eleve, name='assistant_eleve'),
    path('ajouter/assistant/importer/', assistant_eleves_importer, name='assistant_eleves_importer'),
    path('ajouter/assistant/excel/', assistant_eleves_excel, name='assistant_eleves_excel'),
    path('<int:eleve_id>/modifier/', views.modifier_eleve, name='modifier_eleve'),
    path('<int:eleve_id>/evaluation-accueil/', views.definir_evaluation_accueil, name='definir_evaluation_accueil'),
    path('<int:eleve_id>/supprimer/', views.supprimer_eleve, name='supprimer_eleve'),
    path('supprimer-masse/', views.supprimer_eleves_masse, name='supprimer_eleves_masse'),
    path('transferer-masse/', views.transferer_eleves_masse, name='transferer_eleves_masse'),
    
    # Gestion des classes
    path('classes/', views.gestion_classes, name='gestion_classes'),
    path('classes/<int:classe_id>/modifier-configuration/', views.modifier_classe_configuration, name='modifier_classe_configuration'),
    path('grilles/<int:grille_id>/modifier/', views.modifier_grille_tarifaire, name='modifier_grille_tarifaire'),

    # Nouvelle année scolaire
    path('annees/', gestion_annees, name='gestion_annees'),
    path('annees/changer/', changer_annee_active, name='changer_annee_active'),
    path('annees/<str:annee>/annuler/', annuler_annee, name='annuler_annee'),
    path('nouvelle-annee/', nouvelle_annee_apercu, name='nouvelle_annee_apercu'),
    path('nouvelle-annee/creer/', nouvelle_annee_creer, name='nouvelle_annee_creer'),

    # Création d'école (hors admin)
    path('ecoles/creer/', views.creer_ecole, name='creer_ecole'),
    path('ecoles/creer/confirmation/', views.creer_ecole_confirmation, name='creer_ecole_confirmation'),
    path('ecoles/<int:ecole_id>/configurer/', views.configurer_ecole, name='configurer_ecole'),
    
    # Statistiques
    path('statistiques/', views.statistiques_eleves, name='statistiques_eleves'),
    
    # PDF
    path('<int:eleve_id>/fiche-inscription-pdf/', views.fiche_inscription_pdf, name='fiche_inscription_pdf'),
    path('<int:eleve_id>/ticket-retrait-pdf/', views.generer_ticket_retrait_pdf, name='ticket_retrait_pdf'),
    path('<int:eleve_id>/ticket-bus-pdf/', views.generer_ticket_bus_pdf, name='ticket_bus_pdf'),
    path('<int:eleve_id>/carte-cantine-pdf/', views.generer_ticket_cantine_pdf, name='carte_cantine_pdf'),
    path('<int:eleve_id>/carte-scolaire-pdf/', views.generer_carte_scolaire_pdf, name='carte_scolaire_pdf'),
    path('<int:eleve_id>/carte-scolaire-preview/', views.carte_scolaire_preview, name='carte_scolaire_preview'),
    
    # Génération en masse de tickets par classe
    path('classe/<int:classe_id>/tickets-retrait-pdf/', views.generer_tickets_retrait_classe_pdf, name='tickets_retrait_classe_pdf'),
    path('classe/<int:classe_id>/tickets-bus-pdf/', views.generer_tickets_bus_classe_pdf, name='tickets_bus_classe_pdf'),
    path('classe/<int:classe_id>/cartes-cantine-pdf/', views.generer_tickets_cantine_classe_pdf, name='cartes_cantine_classe_pdf'),
    path('classe/<int:classe_id>/cartes-scolaires-pdf/', views.generer_cartes_classe_pdf, name='cartes_scolaires_classe_pdf'),

    # Exports par classe
    path('export/classe/<int:classe_id>/pdf/', views.export_eleves_classe_pdf, name='export_eleves_classe_pdf'),
    path('export/classe/<int:classe_id>/excel/', views.export_eleves_classe_excel, name='export_eleves_classe_excel'),
    
    # Exports de tous les élèves
    path('export/tous/pdf/', views.export_tous_eleves_pdf, name='export_tous_eleves_pdf'),
    path('export/tous/excel/', views.export_tous_eleves_excel, name='export_tous_eleves_excel'),
    path('export/test-accueil/<str:statut>/pdf/', views.export_evaluation_accueil_pdf, name='export_evaluation_accueil_pdf'),
    path('export/test-accueil/<str:statut>/excel/', views.export_evaluation_accueil_excel, name='export_evaluation_accueil_excel'),
    
    # AJAX
    path('ajax/classes-par-ecole/<int:ecole_id>/', views.ajax_classes_par_ecole, name='ajax_classes_par_ecole'),
    path('ajax/statistiques/', views.ajax_statistiques_eleves, name='ajax_statistiques_eleves'),
    path('ajax/rechercher-responsable-telephone/', views.ajax_rechercher_responsable_telephone, name='ajax_rechercher_responsable_telephone'),
    path('ajax/modifier-telephone-responsable/', views.ajax_modifier_telephone_responsable, name='ajax_modifier_telephone_responsable'),
    
    # Inscriptions reçues du site public
    path('inscriptions/', liste_inscriptions, name='liste_inscriptions'),
    path('inscriptions/<int:pk>/photo/', photo_inscription, name='photo_inscription'),
    path('inscriptions/<int:pk>/badge/', badge_inscription, name='badge_inscription'),
    path('inscriptions/<int:pk>/classe/', affecter_inscription, name='affecter_inscription'),
    path('inscriptions/<int:pk>/supprimer/', supprimer_inscription, name='supprimer_inscription'),

    # Import/Export d'élèves
    path('importer/', importer_eleves, name='importer_eleves'),
    path('template-eleves/', telecharger_template_eleves, name='telecharger_template_eleves'),
    path('exporter/classe/<int:classe_id>/', exporter_eleves_classe, name='exporter_eleves_classe'),
    path('exporter/tous/modele-import/', exporter_tous_eleves_template, name='exporter_tous_eleves_template'),
]
