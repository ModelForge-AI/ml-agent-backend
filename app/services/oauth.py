"""
OAuth service for Google and GitHub authentication
"""
from typing import Optional, Dict, Any
from authlib.integrations.httpx_client import AsyncOAuth2Client
import httpx
from datetime import datetime

from app.core.config import settings
from app.core.database import get_database
from app.core.logging import get_logger
from app.services.auth import create_access_token, get_user_by_email
from bson import ObjectId

logger = get_logger(__name__)


def get_oauth_config(provider: str) -> dict:
    """
    Get OAuth configuration for a provider (evaluated dynamically)
    """
    if provider == "google":
        return {
            "client_id": settings.GOOGLE_CLIENT_ID,
            "client_secret": settings.GOOGLE_CLIENT_SECRET,
            "authorize_url": "https://accounts.google.com/o/oauth2/v2/auth",
            "token_url": "https://oauth2.googleapis.com/token",
            "userinfo_url": "https://www.googleapis.com/oauth2/v2/userinfo",
            "scopes": ["openid", "email", "profile"]
        }
    elif provider == "github":
        return {
            "client_id": settings.GITHUB_CLIENT_ID,
            "client_secret": settings.GITHUB_CLIENT_SECRET,
            "authorize_url": "https://github.com/login/oauth/authorize",
            "token_url": "https://github.com/login/oauth/access_token",
            "userinfo_url": "https://api.github.com/user",
            "email_url": "https://api.github.com/user/emails",
            "scopes": ["user:email", "read:user"]  # Added read:user for better access
        }
    else:
        raise ValueError(f"Unsupported OAuth provider: {provider}")


def get_oauth_authorize_url(provider: str, redirect_uri: str, is_signup: bool = False) -> tuple:
    """
    Generate OAuth authorization URL for the given provider
    Returns: (authorization_url, state)
    
    Args:
        provider: OAuth provider name
        redirect_uri: Callback redirect URI
        is_signup: Whether this is for signup (encoded in state for callback)
    """
    config = get_oauth_config(provider)
    
    if not config["client_id"] or not config["client_secret"]:
        raise ValueError(f"{provider.capitalize()} OAuth not configured. Please set {provider.upper()}_CLIENT_ID and {provider.upper()}_CLIENT_SECRET in your .env file")
    
    oauth_client = AsyncOAuth2Client(
        client_id=config["client_id"],
        client_secret=config["client_secret"],
        scope=config["scopes"]
    )
    
    # Create authorization URL with additional parameters for better security
    auth_params = {
        "redirect_uri": redirect_uri
    }
    
    # For Google, add prompt to show account selection screen
    if provider == "google":
        auth_params["prompt"] = "select_account"
        auth_params["access_type"] = "offline"  # Request refresh token
        auth_params["include_granted_scopes"] = "true"
    
    authorization_url, state = oauth_client.create_authorization_url(
        config["authorize_url"],
        **auth_params
    )
    
    # Encode is_signup in state parameter for callback to retrieve
    # Format: original_state|is_signup:true/false
    encoded_state = f"{state}|is_signup:{'true' if is_signup else 'false'}"
    
    # Replace state in URL with encoded version
    # The state is in the URL as ?state=...
    import re
    authorization_url = re.sub(r'state=[^&]*', f'state={encoded_state}', authorization_url)
    
    # For GitHub, manually add login parameter to show account selection
    # GitHub doesn't support prompt parameter, but we can use login parameter
    if provider == "github":
        # Add login parameter (empty value shows account picker)
        separator = "&" if "?" in authorization_url else "?"
        authorization_url += f"{separator}login="
    
    return authorization_url, encoded_state


async def get_oauth_user_info(provider: str, code: str, redirect_uri: str) -> Dict[str, Any]:
    """
    Exchange OAuth code for access token and fetch user info
    """
    config = get_oauth_config(provider)
    
    if not config["client_id"] or not config["client_secret"]:
        raise ValueError(f"{provider.capitalize()} OAuth not configured. Please set {provider.upper()}_CLIENT_ID and {provider.upper()}_CLIENT_SECRET in your .env file")
    
    # Exchange code for token
    async with httpx.AsyncClient() as client:
        if provider == "google":
            token_response = await client.post(
                config["token_url"],
                data={
                    "code": code,
                    "client_id": config["client_id"],
                    "client_secret": config["client_secret"],
                    "redirect_uri": redirect_uri,
                    "grant_type": "authorization_code"
                },
                headers={"Accept": "application/json"}
            )
        else:  # GitHub
            token_response = await client.post(
                config["token_url"],
                data={
                    "code": code,
                    "client_id": config["client_id"],
                    "client_secret": config["client_secret"],
                    "redirect_uri": redirect_uri
                },
                headers={"Accept": "application/json"}
            )
        
        if token_response.status_code != 200:
            logger.error(f"OAuth token exchange failed: {token_response.text}")
            raise ValueError(f"Failed to exchange OAuth code for token")
        
        token_data = token_response.json()
        access_token = token_data.get("access_token")
        
        if not access_token:
            raise ValueError("No access token received from OAuth provider")
        
        # Fetch user info
        if provider == "google":
            user_response = await client.get(
                config["userinfo_url"],
                headers={"Authorization": f"Bearer {access_token}"}
            )
            if user_response.status_code != 200:
                raise ValueError("Failed to fetch user info from Google")
            
            user_data = user_response.json()
            return {
                "email": user_data.get("email"),
                "name": user_data.get("name"),
                "picture": user_data.get("picture"),
                "provider": "google",
                "provider_id": user_data.get("id")
            }
        else:  # GitHub
            # Get user info
            user_response = await client.get(
                config["userinfo_url"],
                headers={"Authorization": f"Bearer {access_token}", "Accept": "application/vnd.github.v3+json"}
            )
            if user_response.status_code != 200:
                raise ValueError("Failed to fetch user info from GitHub")
            
            user_data = user_response.json()
            
            # Get primary email
            email_response = await client.get(
                config["email_url"],
                headers={"Authorization": f"Bearer {access_token}", "Accept": "application/vnd.github.v3+json"}
            )
            
            email = user_data.get("email")
            if email_response.status_code == 200:
                emails = email_response.json()
                # Find primary email
                primary_email = next((e for e in emails if e.get("primary")), emails[0] if emails else None)
                if primary_email:
                    email = primary_email.get("email")
            
            return {
                "email": email,
                "name": user_data.get("name") or user_data.get("login"),
                "picture": user_data.get("avatar_url"),
                "provider": "github",
                "provider_id": str(user_data.get("id"))
            }


async def create_or_update_oauth_user(oauth_data: Dict[str, Any], is_signup: bool = False) -> Dict[str, Any]:
    """
    Create a new user or update existing user from OAuth data
    
    Args:
        oauth_data: OAuth user data from provider
        is_signup: If True, raise error if user already exists (for signup flow)
    
    Raises:
        ValueError: If user already exists during signup
    """
    db = get_database()
    
    email = oauth_data.get("email")
    provider = oauth_data.get("provider")
    provider_id = oauth_data.get("provider_id")
    
    if not email:
        raise ValueError("Email is required for OAuth authentication")
    
    # Check if user exists by email
    existing_user = await get_user_by_email(email)
    
    if existing_user:
        # If this is a signup flow, don't allow duplicate accounts
        if is_signup:
            # Check what auth methods the user has
            has_password = bool(existing_user.get("hashed_password"))
            oauth_providers = existing_user.get("oauth_providers", {})
            has_oauth = bool(oauth_providers)
            
            auth_methods = []
            if has_password:
                auth_methods.append("email/password")
            if "google" in oauth_providers:
                auth_methods.append("Google")
            if "github" in oauth_providers:
                auth_methods.append("GitHub")
            
            methods_str = ", ".join(auth_methods) if auth_methods else "email/password"
            raise ValueError(f"An account with this email already exists. Please sign in using: {methods_str}")
        
        # For login flow, update user and return
        update_data = {
            "last_login": datetime.utcnow(),
            "updated_at": datetime.utcnow()
        }
        
        # Add OAuth provider info if not present
        oauth_providers = existing_user.get("oauth_providers", {})
        if provider not in oauth_providers:
            oauth_providers[provider] = {
                "provider_id": provider_id,
                "connected_at": datetime.utcnow()
            }
            update_data["oauth_providers"] = oauth_providers
        
        # Update avatar if available and not set
        if oauth_data.get("picture") and not existing_user.get("avatar_url"):
            update_data["avatar_url"] = oauth_data.get("picture")
        
        await db.users.update_one(
            {"_id": existing_user["_id"]},
            {"$set": update_data}
        )
        
        existing_user.update(update_data)
        return existing_user
    else:
        # Create new user from OAuth data
        # Generate username from email if name not available
        username_base = oauth_data.get("name") or email.split("@")[0]
        username = username_base.lower().replace(" ", "_")[:50]
        
        # Ensure username is unique
        base_username = username
        counter = 1
        while await db.users.find_one({"username": username}):
            username = f"{base_username}_{counter}"
            counter += 1
        
        user_doc = {
            "email": email,
            "username": username,
            "full_name": oauth_data.get("name"),
            "hashed_password": "",  # OAuth users don't have passwords
            "is_active": True,
            "is_superuser": False,
            "created_at": datetime.utcnow(),
            "updated_at": datetime.utcnow(),
            "last_login": datetime.utcnow(),
            "oauth_providers": {
                provider: {
                    "provider_id": provider_id,
                    "connected_at": datetime.utcnow()
                }
            },
            "avatar_url": oauth_data.get("picture")
        }
        
        result = await db.users.insert_one(user_doc)
        user_doc["_id"] = result.inserted_id
        
        logger.info(f"OAuth user created: {email} via {provider}")
        return user_doc

