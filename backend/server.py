from fastapi import FastAPI, APIRouter, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from dotenv import load_dotenv
from motor.motor_asyncio import AsyncIOMotorClient
import os
import logging
from pathlib import Path
from pydantic import BaseModel, Field, validator
from typing import List, Optional
import uuid
from datetime import datetime
from google_sheets import sheets_service

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / '.env')

# MongoDB connection
mongo_url = os.environ['MONGO_URL']
client = AsyncIOMotorClient(mongo_url)
db = client[os.environ['DB_NAME']]

# Create the main app without a prefix
app = FastAPI()

# Create a router with the /api prefix
api_router = APIRouter(prefix="/api")

# Models
class StatusCheck(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    client_name: str
    timestamp: datetime = Field(default_factory=datetime.utcnow)

class StatusCheckCreate(BaseModel):
    client_name: str

class ContactFormData(BaseModel):
    name: str = Field(..., min_length=2, max_length=100)
    phone: str = Field(..., min_length=10, max_length=15)
    address: str = Field(..., min_length=2, max_length=200)
    callHours: Optional[str] = None
    message: Optional[str] = Field(None, max_length=1000)
    
    @validator('phone')
    def validate_phone(cls, v):
        # Validation basique du numéro de téléphone français
        phone_cleaned = ''.join(filter(str.isdigit, v))
        if len(phone_cleaned) < 10:
            raise ValueError('Numéro de téléphone invalide')
        return v
    
    @validator('name')
    def validate_name(cls, v):
        if not v.strip():
            raise ValueError('Le nom est requis')
        return v.strip()

class ContactResponse(BaseModel):
    success: bool
    message: str
    form_id: Optional[str] = None

# Routes existantes
@api_router.get("/")
async def root():
    return {"message": "SR Rénovation API - Service actif"}

@api_router.post("/status", response_model=StatusCheck)
async def create_status_check(input: StatusCheckCreate):
    status_dict = input.dict()
    status_obj = StatusCheck(**status_dict)
    _ = await db.status_checks.insert_one(status_obj.dict())
    return status_obj

@api_router.get("/status", response_model=List[StatusCheck])
async def get_status_checks():
    status_checks = await db.status_checks.find().to_list(1000)
    return [StatusCheck(**status_check) for status_check in status_checks]

# Nouvelle route pour le formulaire de contact
@api_router.post("/contact", response_model=ContactResponse)
async def submit_contact_form(form_data: ContactFormData):
    """
    Soumet un formulaire de contact et l'envoie vers Google Sheets
    """
    try:
        # Préparer les données pour MongoDB
        contact_data = {
            "id": str(uuid.uuid4()),
            "name": form_data.name,
            "phone": form_data.phone,
            "address": form_data.address,
            "callHours": form_data.callHours,
            "message": form_data.message,
            "timestamp": datetime.utcnow(),
            "status": "nouveau"
        }
        
        # Sauvegarder en base de données
        await db.contacts.insert_one(contact_data)
        
        # Envoyer vers Google Sheets
        sheets_result = sheets_service.submit_form_data(form_data.dict())
        
        if sheets_result['success']:
            return ContactResponse(
                success=True,
                message="Votre demande a été envoyée avec succès. Nous vous contacterons rapidement !",
                form_id=contact_data["id"]
            )
        else:
            # Même si Google Sheets échoue, on garde la donnée en base
            return ContactResponse(
                success=True,
                message="Votre demande a été reçue. Nous vous contacterons rapidement !",
                form_id=contact_data["id"]
            )
            
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logging.error(f"Erreur lors de la soumission du formulaire: {e}")
        raise HTTPException(
            status_code=500, 
            detail="Erreur lors de l'envoi de votre demande. Veuillez réessayer."
        )

@api_router.get("/contacts")
async def get_contacts():
    """
    Récupère tous les contacts (pour admin)
    """
    try:
        contacts = await db.contacts.find().sort("timestamp", -1).to_list(100)
        return {"contacts": contacts}
    except Exception as e:
        logging.error(f"Erreur lors de la récupération des contacts: {e}")
        raise HTTPException(status_code=500, detail="Erreur serveur")

# Include the router in the main app
app.include_router(api_router)

app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

@app.on_event("shutdown")
async def shutdown_db_client():
    client.close()