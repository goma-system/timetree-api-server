import os
from typing import Optional
from fastapi import HTTPException, Header
from firebase_admin import auth, credentials
import firebase_admin

# Import from proper package structure
from timemachine_common import AuthTokenResponse

class FirebaseAuth:
    """Firebase authentication handler with proper error handling and type safety."""
    
    _instance = None
    _initialized = False
    
    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance
    
    def initialize(self) -> None:
        """Initialize Firebase app if not already initialized.
        
        Raises:
            RuntimeError: If Firebase credentials file is not found.
        """
        if self._initialized:
            return
            
        if not firebase_admin._apps:
            cred_path = os.getenv("FIREBASE_CREDENTIALS_PATH", "/app/secrets/firebase-key.json")
            if os.path.exists(cred_path):
                try:
                    cred = credentials.Certificate(cred_path)
                    firebase_admin.initialize_app(cred)
                    self._initialized = True
                except Exception as e:
                    raise RuntimeError(f"Failed to initialize Firebase app: {e}") from e
            else:
                raise RuntimeError(f"Firebase credentials not found at {cred_path}")
    
    async def verify_token(self, authorization: str) -> AuthTokenResponse:
        """Verify Firebase ID token and return user information.
        
        Args:
            authorization: Bearer token from Authorization header
            
        Returns:
            AuthTokenResponse: Verified user information
            
        Raises:
            HTTPException: If token is invalid or verification fails
        """
        if not self._initialized:
            raise HTTPException(
                status_code=500,
                detail="Firebase auth not initialized"
            )
            
        if not authorization or not authorization.startswith("Bearer "):
            raise HTTPException(
                status_code=401, 
                detail="Authorization header must start with 'Bearer '"
            )
        
        token = authorization[7:]  # Remove 'Bearer ' prefix
        if not token.strip():
            raise HTTPException(
                status_code=401,
                detail="Empty token provided"
            )
            
        try:
            decoded_token = auth.verify_id_token(token)
            
            # Ensure required fields are present
            if "uid" not in decoded_token:
                raise HTTPException(
                    status_code=401,
                    detail="Token missing required 'uid' field"
                )

            return AuthTokenResponse(
                uid=decoded_token["uid"],
                email=decoded_token.get("email", ""),
                email_verified=decoded_token.get("email_verified", False),
                name=decoded_token.get("name"),
                picture=decoded_token.get("picture")
            )
        except HTTPException:
            raise  # Re-raise HTTPExceptions as-is
        except Exception as e:
            raise HTTPException(
                status_code=401, 
                detail=f"Token verification failed: {str(e)}"
            ) from e

# Lazy initialization - don't create instance at import time
_firebase_auth: Optional[FirebaseAuth] = None

def get_firebase_auth() -> FirebaseAuth:
    """Get or create Firebase auth instance."""
    global _firebase_auth
    if _firebase_auth is None:
        _firebase_auth = FirebaseAuth()
        _firebase_auth.initialize()
    return _firebase_auth

async def get_current_user(
    authorization: str = Header(..., description="Firebase Bearer token")
) -> AuthTokenResponse:
    auth = get_firebase_auth()
    return await auth.verify_token(authorization)