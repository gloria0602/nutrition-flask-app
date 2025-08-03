# Food allergy tracker- API Flask

Application de suivi des allergies alimentaires avec analyse predictive.

## Fonctionnalites
-Gestion utilisateur (inscription/connexion)
-Enregistrementdes consommations
-Detection d'allergies potentielles
-statistiques personnalisees
-Recherche avancee

##Prerequis
-Python 3.8+
-PostgreSQL
-enironnement virtuel

##Installation

```bash
# Cloner le depot 
git clone [repo_url]
cd food-allergy-tracker


##creer l'environnement virtuel 
pyhon-m venv venv 
source venv/bin/activate #Linux/Mac

#Installer les dependances
pip install -r requirements.txt

#configurer la base de donnees
export DATABASE_URL="postgresql:// user:passworld@localhost:5432/food_allergy_db"
#ou definir dans un fichier .env

#Initialisaer la base de donnees
flask --app main.py db init
flask --app main.py db migrate
flask --app main.py db upgrade

LANCEMENT 
flask --app main.py run --port 5000 --debug


ENDPOINTS API

Authentification

METHODES              |                 ENDPOINT                   |      DESCRIPTION   
________________________________________________________________________________________
POST                  |         /register                           | creation de compte
________________________________________________________________________________________
POST                  |          /login                             | connexion
_________________________________________________________________________________________
GET                   |          /logout                            |  deconnexion
_________________________________________________________________________________________



PLATS

METHODES              |                            ENDPOINT           |        DESCRIPTION
_________________________________________________________________________________________________
GET                   |                     /foods                    | liste de tous les plats
_________________________________________________________________________________________________
GET                   |        /food/<id>                             | detail d'un plat      
_________________________________________________________________________________________________
POST                  |   /add_food/<id>                              | ajouter un nouveau plat
_________________________________________________________________________________________________
POST                  |   <edit_food/<id>                             |modifier un plat existant
__________________________________________________________________________________________________
POST                  | /delete_food/<id>                             | supprimer un plat
__________________________________________________________________________________________________


CONSOMMATIONS
 
METHODE               |               ENDPOINT                         | DESCRIPTION
__________________________________________________________________________________________________________
POST                  |  /consume_food/<id>                            | Enregistrer une consommation
__________________________________________________________________________________________________________
GET                   |  /my_consumptions                              | historique des consommations
__________________________________________________________________________________________________________
GET                   |  /my_allergies                                 | Allergies potentielles detectees
___________________________________________________________________________________________________________



TESTS 

les routes incluent une gestion d'erreurs complete :
. codes HTTP apropries (200,400,401,404,500)
. messages d'erreur descriptifs 
. Rollback automatique des transactions 




# nutrition-flask-app
