# extensions.py
from flask_pymongo import PyMongo
from flask_cors import CORS

mongo = PyMongo()

def init_extensions(app):
    CORS(app)
    mongo.init_app(app)
