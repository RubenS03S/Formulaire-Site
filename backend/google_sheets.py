import os
import json
from datetime import datetime
import requests
from typing import Dict, Any

class GoogleSheetsService:
    def __init__(self):
        # URL du Google Apps Script pour votre formulaire
        self.webhook_url = "https://script.google.com/macros/s/AKfycbzO7p8lWK6YH1DyxQ7VFUO-b7r4-cXiDMAYWqFgQSsNqvPkS3cSF5HFCl1-kc-YtLrQkA/exec"
        
    def submit_form_data(self, form_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Envoie les données du formulaire vers Google Sheets
        """
        try:
            # Préparer les données à envoyer
            payload = {
                'nom': form_data.get('name', ''),
                'numero': form_data.get('phone', ''),
                'disponibilite': form_data.get('callHours', ''),
                'ville': form_data.get('address', ''),
                'message': form_data.get('message', ''),
                'timestamp': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            }
            
            # Envoyer les données via POST
            response = requests.post(
                self.webhook_url,
                json=payload,
                headers={'Content-Type': 'application/json'},
                timeout=10
            )
            
            if response.status_code == 200:
                return {
                    'success': True,
                    'message': 'Données envoyées vers Google Sheets avec succès'
                }
            else:
                return {
                    'success': False,
                    'message': f'Erreur HTTP: {response.status_code}'
                }
                
        except requests.exceptions.Timeout:
            return {
                'success': False,
                'message': 'Timeout lors de l\'envoi vers Google Sheets'
            }
        except requests.exceptions.RequestException as e:
            return {
                'success': False,
                'message': f'Erreur de connexion: {str(e)}'
            }
        except Exception as e:
            return {
                'success': False,
                'message': f'Erreur inattendue: {str(e)}'
            }

# Instance globale du service
sheets_service = GoogleSheetsService()