from flask_sqlalchemy import SQLAlchemy
import json

db = SQLAlchemy()

class CoachStances(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    coach_id = db.Column(db.String(50), nullable=False)
    course_id = db.Column(db.String(50), nullable=False)
    # This stores the 'Trained' coordinates and angles
    angles_data = db.Column(db.JSON) 
    xyz_data = db.Column(db.JSON)
    created_at = db.Column(db.DateTime, default=db.func.current_timestamp())
