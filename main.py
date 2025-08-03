from flask import Flask, request, session, jsonify
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime
import os
from urllib.parse import urlparse

# Configuration de l'application
app = Flask(__name__)
app.config['SECRET_KEY'] = '1234soleil'

# Configuration PostgreSQL
DATABASE_URL = os.environ.get('DATABASE_URL', 'postgresql://gloria:123456789@localhost:5432/food_allergy_db')
if DATABASE_URL.startswith("postgres://"):
    DATABASE_URL = DATABASE_URL.replace("postgres://", "postgresql://", 1)

app.config['SQLALCHEMY_DATABASE_URI'] = DATABASE_URL
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['SQLALCHEMY_ENGINE_OPTIONS'] = {
    'pool_pre_ping': True,
    'pool_recycle': 300,
}

db = SQLAlchemy(app)

# === MODÈLES DE BASE DE DONNÉES ===

class User(db.Model):
    __tablename__ = 'users'
    
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False, index=True)
    email = db.Column(db.String(120), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    date_created = db.Column(db.DateTime, default=datetime.utcnow)
    is_active = db.Column(db.Boolean, default=True)
    
    # Relations
    food_consumptions = db.relationship('FoodConsumption', backref='user', lazy=True, cascade='all, delete-orphan')
    
    def set_password(self, password):
        self.password_hash = generate_password_hash(password)
    
    def check_password(self, password):
        return check_password_hash(self.password_hash, password)
    
    def to_dict(self):
        return {
            'id': self.id,
            'username': self.username,
            'email': self.email,
            'date_created': self.date_created.isoformat(),
            'is_active': self.is_active
        }

class Food(db.Model):
    __tablename__ = 'foods'
    
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False, index=True)
    description = db.Column(db.Text)
    cuisine_type = db.Column(db.String(50), default='Italian', index=True)
    preparation_time = db.Column(db.Integer)  # en minutes
    difficulty_level = db.Column(db.String(20), index=True)  # Easy, Medium, Hard
    calories_per_serving = db.Column(db.Integer)
    date_added = db.Column(db.DateTime, default=datetime.utcnow)
    
    # Relations
    ingredients = db.relationship('Ingredient', backref='food', lazy=True, cascade='all, delete-orphan')
    images = db.relationship('Image', backref='food', lazy=True, cascade='all, delete-orphan')
    consumptions = db.relationship('FoodConsumption', backref='food', lazy=True, cascade='all, delete-orphan')
    
    def to_dict(self, include_ingredients=False):
        result = {
            'id': self.id,
            'name': self.name,
            'description': self.description,
            'cuisine_type': self.cuisine_type,
            'preparation_time': self.preparation_time,
            'difficulty_level': self.difficulty_level,
            'calories_per_serving': self.calories_per_serving,
            'date_added': self.date_added.isoformat()
        }
        
        if include_ingredients:
            result['ingredients'] = [ingredient.to_dict() for ingredient in self.ingredients]
        
        return result

class Ingredient(db.Model):
    __tablename__ = 'ingredients'
    
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False, index=True)
    quantity = db.Column(db.String(50))
    unit = db.Column(db.String(20))
    allergen_risk = db.Column(db.String(20), default='Low', index=True)  # Low, Medium, High
    nutritional_value = db.Column(db.String(100))
    
    # Clé étrangère
    food_id = db.Column(db.Integer, db.ForeignKey('foods.id'), nullable=False)
    
    def to_dict(self):
        return {
            'id': self.id,
            'name': self.name,
            'quantity': self.quantity,
            'unit': self.unit,
            'allergen_risk': self.allergen_risk,
            'nutritional_value': self.nutritional_value
        }

class Image(db.Model):
    __tablename__ = 'images'
    
    id = db.Column(db.Integer, primary_key=True)
    filename = db.Column(db.String(255), nullable=False)
    url = db.Column(db.String(500))
    alt_text = db.Column(db.String(200))
    is_primary = db.Column(db.Boolean, default=False)
    upload_date = db.Column(db.DateTime, default=datetime.utcnow)
    
    # Clé étrangère
    food_id = db.Column(db.Integer, db.ForeignKey('foods.id'), nullable=False)

class FoodConsumption(db.Model):
    __tablename__ = 'food_consumptions'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    food_id = db.Column(db.Integer, db.ForeignKey('foods.id'), nullable=False)
    consumption_date = db.Column(db.DateTime, default=datetime.utcnow, index=True)
    had_reaction = db.Column(db.Boolean, default=False, index=True)
    reaction_severity = db.Column(db.String(20))  # Mild, Moderate, Severe
    notes = db.Column(db.Text)
    
    def to_dict(self):
        return {
            'id': self.id,
            'user_id': self.user_id,
            'food_id': self.food_id,
            'consumption_date': self.consumption_date.isoformat(),
            'had_reaction': self.had_reaction,
            'reaction_severity': self.reaction_severity,
            'notes': self.notes
        }

# === FONCTIONS UTILITAIRES ===

def get_potential_allergies(user_id):
    """Calcule les allergies potentielles basées sur le ratio de réactions"""
    try:
        query = db.session.query(
            Food.name,
            db.func.count(FoodConsumption.id).label('total_consumptions'),
            db.func.sum(db.case((FoodConsumption.had_reaction == True, 1), else_=0)).label('reactions')
        ).join(FoodConsumption).filter(
            FoodConsumption.user_id == user_id
        ).group_by(Food.id, Food.name)
        
        consumptions = query.all()
        
        allergies = []
        for consumption in consumptions:
            if consumption.total_consumptions > 0:
                ratio = float(consumption.reactions) / float(consumption.total_consumptions)
                if ratio > 0.3:
                    allergies.append({
                        'food_name': consumption.name,
                        'reaction_ratio': round(ratio, 2),
                        'total_consumptions': consumption.total_consumptions,
                        'reactions': consumption.reactions
                    })
        
        return sorted(allergies, key=lambda x: x['reaction_ratio'], reverse=True)
    except Exception as e:
        print(f"Erreur dans get_potential_allergies: {str(e)}")
        return []

def init_italian_foods():
    """Initialise la base de données avec des plats italiens"""
    if Food.query.first():
        return  # Données déjà initialisées
    
    italian_foods = [
        {
            'name': 'Spaghetti Carbonara',
            'description': 'Pâtes traditionnelles romaines avec œufs, fromage et pancetta',
            'preparation_time': 25,
            'difficulty_level': 'Medium',
            'calories_per_serving': 520,
            'ingredients': [
                {'name': 'Spaghetti', 'quantity': '400', 'unit': 'g', 'allergen_risk': 'Medium'},
                {'name': 'Pancetta', 'quantity': '200', 'unit': 'g', 'allergen_risk': 'Low'},
                {'name': 'Œufs', 'quantity': '4', 'unit': 'pièces', 'allergen_risk': 'High'},
                {'name': 'Parmesan', 'quantity': '100', 'unit': 'g', 'allergen_risk': 'High'},
                {'name': 'Poivre noir', 'quantity': '2', 'unit': 'cuillères à café', 'allergen_risk': 'Low'}
            ]
        },
        {
            'name': 'Pizza Margherita',
            'description': 'Pizza classique avec tomates, mozzarella et basilic',
            'preparation_time': 90,
            'difficulty_level': 'Medium',
            'calories_per_serving': 350,
            'ingredients': [
                {'name': 'Farine', 'quantity': '500', 'unit': 'g', 'allergen_risk': 'Medium'},
                {'name': 'Tomates pelées', 'quantity': '400', 'unit': 'g', 'allergen_risk': 'Low'},
                {'name': 'Mozzarella', 'quantity': '250', 'unit': 'g', 'allergen_risk': 'High'},
                {'name': 'Basilic frais', 'quantity': '20', 'unit': 'g', 'allergen_risk': 'Low'},
                {'name': 'Huile d\'olive', 'quantity': '3', 'unit': 'cuillères à soupe', 'allergen_risk': 'Low'}
            ]
        },
        {
            'name': 'Risotto ai Funghi',
            'description': 'Risotto crémeux aux champignons porcini',
            'preparation_time': 45,
            'difficulty_level': 'Hard',
            'calories_per_serving': 420,
            'ingredients': [
                {'name': 'Riz Arborio', 'quantity': '300', 'unit': 'g', 'allergen_risk': 'Low'},
                {'name': 'Champignons porcini', 'quantity': '200', 'unit': 'g', 'allergen_risk': 'Low'},
                {'name': 'Bouillon de légumes', 'quantity': '1', 'unit': 'litre', 'allergen_risk': 'Low'},
                {'name': 'Vin blanc', 'quantity': '100', 'unit': 'ml', 'allergen_risk': 'Low'},
                {'name': 'Parmesan râpé', 'quantity': '80', 'unit': 'g', 'allergen_risk': 'High'}
            ]
        },
        {
            'name': 'Osso Buco',
            'description': 'Jarret de veau braisé à la milanaise',
            'preparation_time': 120,
            'difficulty_level': 'Hard',
            'calories_per_serving': 480,
            'ingredients': [
                {'name': 'Jarret de veau', 'quantity': '1.2', 'unit': 'kg', 'allergen_risk': 'Low'},
                {'name': 'Tomates concassées', 'quantity': '400', 'unit': 'g', 'allergen_risk': 'Low'},
                {'name': 'Vin blanc sec', 'quantity': '200', 'unit': 'ml', 'allergen_risk': 'Low'},
                {'name': 'Carotte', 'quantity': '2', 'unit': 'pièces', 'allergen_risk': 'Low'},
                {'name': 'Céleri', 'quantity': '2', 'unit': 'branches', 'allergen_risk': 'Low'}
            ]
        },
        {
            'name': 'Tiramisu',
            'description': 'Dessert italien au café et mascarpone',
            'preparation_time': 30,
            'difficulty_level': 'Easy',
            'calories_per_serving': 380,
            'ingredients': [
                {'name': 'Mascarpone', 'quantity': '500', 'unit': 'g', 'allergen_risk': 'High'},
                {'name': 'Biscuits savoiardi', 'quantity': '200', 'unit': 'g', 'allergen_risk': 'Medium'},
                {'name': 'Café fort', 'quantity': '300', 'unit': 'ml', 'allergen_risk': 'Low'},
                {'name': 'Œufs', 'quantity': '3', 'unit': 'pièces', 'allergen_risk': 'High'},
                {'name': 'Cacao en poudre', 'quantity': '20', 'unit': 'g', 'allergen_risk': 'Low'}
            ]
        },
        {
            'name': 'Penne all\'Arrabbiata',
            'description': 'Pâtes épicées à la sauce tomate et piment',
            'preparation_time': 20,
            'difficulty_level': 'Easy',
            'calories_per_serving': 320,
            'ingredients': [
                {'name': 'Penne', 'quantity': '400', 'unit': 'g', 'allergen_risk': 'Medium'},
                {'name': 'Tomates pelées', 'quantity': '400', 'unit': 'g', 'allergen_risk': 'Low'},
                {'name': 'Piment rouge', 'quantity': '2', 'unit': 'pièces', 'allergen_risk': 'Low'},
                {'name': 'Ail', 'quantity': '3', 'unit': 'gousses', 'allergen_risk': 'Low'},
                {'name': 'Persil', 'quantity': '30', 'unit': 'g', 'allergen_risk': 'Low'}
            ]
        }
    ]
    
    try:
        for food_data in italian_foods:
            food = Food(
                name=food_data['name'],
                description=food_data['description'],
                cuisine_type='Italian',
                preparation_time=food_data['preparation_time'],
                difficulty_level=food_data['difficulty_level'],
                calories_per_serving=food_data['calories_per_serving']
            )
            db.session.add(food)
            db.session.flush()
            
            for ing_data in food_data['ingredients']:
                ingredient = Ingredient(
                    name=ing_data['name'],
                    quantity=ing_data['quantity'],
                    unit=ing_data['unit'],
                    allergen_risk=ing_data.get('allergen_risk', 'Low'),
                    food_id=food.id
                )
                db.session.add(ingredient)
        
        db.session.commit()
        print("Base de données initialisée avec des plats italiens!")
    except Exception as e:
        db.session.rollback()
        print(f"Erreur lors de l'initialisation: {str(e)}")

# === ROUTES D'AUTHENTIFICATION ===

@app.route('/')
def index():
    if 'user_id' in session:
        return jsonify({"message": "User already logged in", "redirect": "/dashboard"})
    return jsonify({"message": "Please login", "redirect": "/login"})

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        try:
            data = request.get_json() if request.is_json else request.form
            username = data.get('username')
            email = data.get('email')
            password = data.get('password')
            
            if not all([username, email, password]):
                return jsonify({"error": "Tous les champs sont requis"}), 400
            
            # Vérifier si l'utilisateur existe déjà
            if User.query.filter_by(username=username).first():
                return jsonify({"error": "Nom d'utilisateur déjà existant"}), 400
            
            if User.query.filter_by(email=email).first():
                return jsonify({"error": "Email déjà existant"}), 400
            
            # Créer nouvel utilisateur
            user = User(username=username, email=email)
            user.set_password(password)
            db.session.add(user)
            db.session.commit()
            
            return jsonify({
                "message": "Inscription réussie!",
                "user": user.to_dict()
            }), 201
            
        except Exception as e:
            db.session.rollback()
            return jsonify({"error": f"Erreur lors de l'inscription: {str(e)}"}), 500
    
    return jsonify({"message": "Use POST method to register"})

@app.route('/login', methods=['POST'])
def login():
    try:
        data = request.get_json() if request.is_json else request.form
        username = data.get('username')
        password = data.get('password')
        
        if not username or not password:
            return jsonify({"error": "Username et password requis"}), 400
        
        user = User.query.filter_by(username=username).first()
        
        if user and user.check_password(password) and user.is_active:
            session['user_id'] = user.id
            session['username'] = user.username
            return jsonify({
                "message": "Connexion réussie!",
                "user": user.to_dict()
            }), 200
        else:
            return jsonify({"error": "Identifiants incorrects"}), 401
            
    except Exception as e:
        return jsonify({"error": f"Erreur lors de la connexion: {str(e)}"}), 500

@app.route('/logout')
def logout():
    session.clear()
    return jsonify({"message": "Déconnexion réussie!"})

# === ROUTES PRINCIPALES ===

@app.route('/dashboard')
def dashboard():
    if 'user_id' not in session:
        return jsonify({"error": "Authentication required"}), 401
    
    try:
        user_id = session['user_id']
        foods = Food.query.all()
        allergies = get_potential_allergies(user_id)
        
        return jsonify({
            "foods": [food.to_dict() for food in foods],
            "allergies": allergies,
            "user": session['username'],
            "total_foods": len(foods),
            "total_allergies": len(allergies)
        })
    except Exception as e:
        return jsonify({"error": f"Erreur dashboard: {str(e)}"}), 500

@app.route('/foods')
def list_foods():
    if 'user_id' not in session:
        return jsonify({"error": "Authentication required"}), 401
    
    try:
        foods = Food.query.all()
        return jsonify({
            "foods": [food.to_dict(include_ingredients=True) for food in foods]
        })
    except Exception as e:
        return jsonify({"error": f"Erreur récupération plats: {str(e)}"}), 500

@app.route('/food/<int:food_id>')
def view_food(food_id):
    if 'user_id' not in session:
        return jsonify({"error": "Authentication required"}), 401
    
    try:
        food = Food.query.get_or_404(food_id)
        return jsonify(food.to_dict(include_ingredients=True))
    except Exception as e:
        return jsonify({"error": f"Erreur récupération plat: {str(e)}"}), 500

@app.route('/add_food', methods=['GET', 'POST'])
def add_food():
    if 'user_id' not in session:
        return jsonify({"error": "Authentication required"}), 401
    
    if request.method == 'POST':
        try:
            data = request.get_json() if request.is_json else request.form
            
            food = Food(
                name=data.get('name'),
                description=data.get('description'),
                cuisine_type=data.get('cuisine_type', 'Italian'),
                preparation_time=int(data.get('preparation_time', 0)),
                difficulty_level=data.get('difficulty_level', 'Medium'),
                calories_per_serving=int(data.get('calories_per_serving', 0))
            )
            db.session.add(food)
            db.session.flush()
            
            # Ajouter les ingrédients
            ingredients_added = []
            if request.is_json and 'ingredients' in data:
                for ing_data in data['ingredients']:
                    if ing_data.get('name'):
                        ingredient = Ingredient(
                            name=ing_data['name'],
                            quantity=ing_data.get('quantity', ''),
                            unit=ing_data.get('unit', ''),
                            allergen_risk=ing_data.get('allergen_risk', 'Low'),
                            food_id=food.id
                        )
                        db.session.add(ingredient)
                        ingredients_added.append(ingredient.to_dict())
            else:
                # Format form data
                ingredient_names = data.getlist('ingredient_name[]') if hasattr(data, 'getlist') else [data.get('ingredient_name[]')]
                ingredient_quantities = data.getlist('ingredient_quantity[]') if hasattr(data, 'getlist') else [data.get('ingredient_quantity[]')]
                ingredient_units = data.getlist('ingredient_unit[]') if hasattr(data, 'getlist') else [data.get('ingredient_unit[]')]
                
                for i, name in enumerate(ingredient_names or []):
                    if name:
                        ingredient = Ingredient(
                            name=name,
                            quantity=ingredient_quantities[i] if i < len(ingredient_quantities or []) else '',
                            unit=ingredient_units[i] if i < len(ingredient_units or []) else '',
                            food_id=food.id
                        )
                        db.session.add(ingredient)
                        ingredients_added.append(ingredient.to_dict())
            
            db.session.commit()
            
            return jsonify({
                "message": "Plat ajouté avec succès!",
                "food": food.to_dict(),
                "ingredients_added": ingredients_added
            }), 201
            
        except Exception as e:
            db.session.rollback()
            return jsonify({"error": f"Erreur lors de l'ajout: {str(e)}"}), 400
    
    return jsonify({"message": "Use POST method to add food"})

@app.route('/edit_food/<int:food_id>', methods=['GET', 'POST'])
def edit_food(food_id):
    if 'user_id' not in session:
        return jsonify({"error": "Authentication required"}), 401
    
    try:
        food = Food.query.get_or_404(food_id)
        
        if request.method == 'POST':
            data = request.get_json() if request.is_json else request.form
            
            food.name = data.get('name', food.name)
            food.description = data.get('description', food.description)
            food.cuisine_type = data.get('cuisine_type', food.cuisine_type)
            food.preparation_time = int(data.get('preparation_time', food.preparation_time))
            food.difficulty_level = data.get('difficulty_level', food.difficulty_level)
            food.calories_per_serving = int(data.get('calories_per_serving', food.calories_per_serving))
            
            # Supprimer les anciens ingrédients
            Ingredient.query.filter_by(food_id=food.id).delete()
            
            # Ajouter les nouveaux ingrédients
            ingredients_updated = []
            if request.is_json and 'ingredients' in data:
                for ing_data in data['ingredients']:
                    if ing_data.get('name'):
                        ingredient = Ingredient(
                            name=ing_data['name'],
                            quantity=ing_data.get('quantity', ''),
                            unit=ing_data.get('unit', ''),
                            allergen_risk=ing_data.get('allergen_risk', 'Low'),
                            food_id=food.id
                        )
                        db.session.add(ingredient)
                        ingredients_updated.append(ingredient.to_dict())
            else:
                # Format form data
                ingredient_names = data.getlist('ingredient_name[]') if hasattr(data, 'getlist') else [data.get('ingredient_name[]')]
                ingredient_quantities = data.getlist('ingredient_quantity[]') if hasattr(data, 'getlist') else [data.get('ingredient_quantity[]')]
                ingredient_units = data.getlist('ingredient_unit[]') if hasattr(data, 'getlist') else [data.get('ingredient_unit[]')]
                
                for i, name in enumerate(ingredient_names or []):
                    if name:
                        ingredient = Ingredient(
                            name=name,
                            quantity=ingredient_quantities[i] if i < len(ingredient_quantities or []) else '',
                            unit=ingredient_units[i] if i < len(ingredient_units or []) else '',
                            food_id=food.id
                        )
                        db.session.add(ingredient)
                        ingredients_updated.append(ingredient.to_dict())
            
            db.session.commit()
            
            return jsonify({
                "message": "Plat modifié avec succès!",
                "food": food.to_dict(),
                "ingredients_updated": ingredients_updated
            }), 200
        
        # GET method - return current food data
        return jsonify(food.to_dict(include_ingredients=True))
        
    except Exception as e:
        db.session.rollback()
        return jsonify({"error": f"Erreur lors de la modification: {str(e)}"}), 400

@app.route('/delete_food/<int:food_id>', methods=['POST'])
def delete_food(food_id):
    if 'user_id' not in session:
        return jsonify({"error": "Authentication required"}), 401
    
    try:
        food = Food.query.get_or_404(food_id)
        food_name = food.name
        
        db.session.delete(food)
        db.session.commit()
        
        return jsonify({
            "message": "Plat supprimé avec succès!",
            "deleted_food": food_name
        }), 200
    except Exception as e:
        db.session.rollback()
        return jsonify({"error": f"Erreur lors de la suppression: {str(e)}"}), 400

@app.route('/consume_food/<int:food_id>', methods=['POST'])
def consume_food(food_id):
    if 'user_id' not in session:
        return jsonify({"error": "Authentication required"}), 401
    
    try:
        user_id = session['user_id']
        data = request.get_json() if request.is_json else request.form
        
        had_reaction = data.get('had_reaction') in ['true', True, '1', 1]
        reaction_severity = data.get('reaction_severity', '') if had_reaction else None
        notes = data.get('notes', '')
        
        consumption = FoodConsumption(
            user_id=user_id,
            food_id=food_id,
            had_reaction=had_reaction,
            reaction_severity=reaction_severity,
            notes=notes
        )
        
        db.session.add(consumption)
        db.session.commit()
        
        food = Food.query.get(food_id)
        
        return jsonify({
            "message": "Consommation enregistrée!",
            "consumption": consumption.to_dict(),
            "food_name": food.name if food else "Unknown"
        }), 201
        
    except Exception as e:
        db.session.rollback()
        return jsonify({"error": f"Erreur lors de l'enregistrement: {str(e)}"}), 400

@app.route('/my_allergies')
def my_allergies():
    if 'user_id' not in session:
        return jsonify({"error": "Authentication required"}), 401
    
    try:
        user_id = session['user_id']
        allergies = get_potential_allergies(user_id)
        
        return jsonify({
            "user_id": user_id,
            "username": session['username'],
            "potential_allergies": allergies,
            "total_allergies_found": len(allergies)
        })
    except Exception as e:
        return jsonify({"error": f"Erreur récupération allergies: {str(e)}"}), 500

@app.route('/my_consumptions')
def my_consumptions():
    if 'user_id' not in session:
        return jsonify({"error": "Authentication required"}), 401
    
    try:
        user_id = session['user_id']
        consumptions = db.session.query(FoodConsumption).join(Food).filter(
            FoodConsumption.user_id == user_id
        ).order_by(FoodConsumption.consumption_date.desc()).all()
        
        result = []
        for consumption in consumptions:
            consumption_data = consumption.to_dict()
            consumption_data['food_name'] = consumption.food.name
            result.append(consumption_data)
        
        return jsonify({
            "consumptions": result,
            "total_consumptions": len(result)
        })
    except Exception as e:
        return jsonify({"error": f"Erreur récupération consommations: {str(e)}"}), 500

# === INITIALISATION (suite) ===

def create_tables():
    """Crée toutes les tables dans la base de données"""
    try:
        db.create_all()
        print("Tables créées avec succès!")
        init_italian_foods()
    except Exception as e:
        print(f"Erreur lors de la création des tables: {str(e)}")

# === ROUTES D'API SUPPLÉMENTAIRES ===

@app.route('/api/search_foods')
def search_foods():
    """Recherche de plats par nom ou ingrédient"""
    if 'user_id' not in session:
        return jsonify({"error": "Authentication required"}), 401
    
    try:
        query = request.args.get('q', '').strip()
        if not query:
            return jsonify({"foods": [], "message": "Aucun terme de recherche fourni"})
        
        # Recherche par nom de plat
        foods_by_name = Food.query.filter(Food.name.ilike(f'%{query}%')).all()
        
        # Recherche par ingrédient
        foods_by_ingredient = db.session.query(Food).join(Ingredient).filter(
            Ingredient.name.ilike(f'%{query}%')
        ).distinct().all()
        
        # Combiner les résultats et éliminer les doublons
        all_foods = list(set(foods_by_name + foods_by_ingredient))
        
        return jsonify({
            "foods": [food.to_dict(include_ingredients=True) for food in all_foods],
            "total_found": len(all_foods),
            "search_query": query
        })
    except Exception as e:
        return jsonify({"error": f"Erreur lors de la recherche: {str(e)}"}), 500

@app.route('/api/stats')
def user_stats():
    """Statistiques utilisateur"""
    if 'user_id' not in session:
        return jsonify({"error": "Authentication required"}), 401
    
    try:
        user_id = session['user_id']
        
        # Nombre total de consommations
        total_consumptions = FoodConsumption.query.filter_by(user_id=user_id).count()
        
        # Nombre de réactions
        total_reactions = FoodConsumption.query.filter_by(
            user_id=user_id, had_reaction=True
        ).count()
        
        # Plat le plus consommé
        most_consumed = db.session.query(
            Food.name,
            db.func.count(FoodConsumption.id).label('count')
        ).join(FoodConsumption).filter(
            FoodConsumption.user_id == user_id
        ).group_by(Food.id, Food.name).order_by(
            db.func.count(FoodConsumption.id).desc()
        ).first()
        
        # Allergies potentielles
        potential_allergies = get_potential_allergies(user_id)
        
        return jsonify({
            "total_consumptions": total_consumptions,
            "total_reactions": total_reactions,
            "reaction_rate": round((total_reactions / total_consumptions * 100), 2) if total_consumptions > 0 else 0,
            "most_consumed_food": {
                "name": most_consumed.name if most_consumed else "Aucun",
                "count": most_consumed.count if most_consumed else 0
            },
            "potential_allergies_count": len(potential_allergies),
            "user": session['username']
        })
    except Exception as e:
        return jsonify({"error": f"Erreur récupération statistiques: {str(e)}"}), 500

@app.route('/api/ingredients')
def list_ingredients():
    """Liste tous les ingrédients uniques"""
    if 'user_id' not in session:
        return jsonify({"error": "Authentication required"}), 401
    
    try:
        ingredients = db.session.query(
            Ingredient.name,
            db.func.count(Ingredient.id).label('usage_count'),
            db.func.max(Ingredient.allergen_risk).label('max_risk')
        ).group_by(Ingredient.name).order_by(Ingredient.name).all()
        
        return jsonify({
            "ingredients": [
                {
                    "name": ing.name,
                    "usage_count": ing.usage_count,
                    "max_allergen_risk": ing.max_risk
                }
                for ing in ingredients
            ],
            "total_unique_ingredients": len(ingredients)
        })
    except Exception as e:
        return jsonify({"error": f"Erreur récupération ingrédients: {str(e)}"}), 500

@app.route('/api/consumption_history/<int:days>')
def consumption_history(days):
    """Historique des consommations sur X jours"""
    if 'user_id' not in session:
        return jsonify({"error": "Authentication required"}), 401
    
    try:
        user_id = session['user_id']
        from datetime import datetime, timedelta
        
        start_date = datetime.utcnow() - timedelta(days=days)
        
        consumptions = db.session.query(FoodConsumption).join(Food).filter(
            FoodConsumption.user_id == user_id,
            FoodConsumption.consumption_date >= start_date
        ).order_by(FoodConsumption.consumption_date.desc()).all()
        
        result = []
        for consumption in consumptions:
            consumption_data = consumption.to_dict()
            consumption_data['food_name'] = consumption.food.name
            consumption_data['food_cuisine_type'] = consumption.food.cuisine_type
            result.append(consumption_data)
        
        return jsonify({
            "consumptions": result,
            "period_days": days,
            "total_in_period": len(result),
            "reactions_in_period": sum(1 for c in result if c['had_reaction'])
        })
    except Exception as e:
        return jsonify({"error": f"Erreur récupération historique: {str(e)}"}), 500

# === GESTION D'ERREURS ===

@app.errorhandler(404)
def not_found(error):
    return jsonify({"error": "Ressource non trouvée"}), 404

@app.errorhandler(500)
def internal_error(error):
    db.session.rollback()
    return jsonify({"error": "Erreur interne du serveur"}), 500

@app.errorhandler(400)
def bad_request(error):
    return jsonify({"error": "Requête invalide"}), 400

# === POINT D'ENTRÉE ===

if __name__ == '__main__':
    with app.app_context():
        create_tables()
    
    # Mode debug uniquement en développement
    debug_mode = os.environ.get('FLASK_DEBUG', 'False').lower() == 'true'
    port = int(os.environ.get('PORT', 5000))
    
    print(f"🚀 Serveur démarré sur le port {port}")
    print(f"🔧 Mode debug: {debug_mode}")
    print(f"🗄️ Base de données: {app.config['SQLALCHEMY_DATABASE_URI']}")
    
    app.run(
        host='0.0.0.0',
        port=port,
        debug=debug_mode
    )