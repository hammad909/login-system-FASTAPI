import os
from dotenv import load_dotenv
from google.oauth2 import id_token
from google.auth.transport import requests


load_dotenv()

def verify_google_token(token: str):
    try:
        idinfo = id_token.verify_oauth2_token(
            token,
            requests.Request(),
            os.getenv("YOUR_GOOGLE_CLIENT_ID")
        )
        return idinfo
    except:
        return None