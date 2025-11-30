"""
Authentication endpoints
"""
from fastapi import APIRouter, Depends, HTTPException, status, Query
from fastapi.responses import RedirectResponse
from fastapi.security import OAuth2PasswordRequestForm
from datetime import timedelta

from app.core.config import settings
from app.core.logging import get_logger
from app.models.user import UserCreate, UserLogin, UserResponse
from app.services.auth import (
    authenticate_user,
    create_user,
    create_access_token,
    get_current_active_user,
    get_user_by_email,
)
from app.services.oauth import (
    get_oauth_authorize_url,
    get_oauth_user_info,
    create_or_update_oauth_user
)

router = APIRouter()
logger = get_logger(__name__)


@router.post("/register", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
async def register(user_data: UserCreate):
    """
    Register a new user
    """
    try:
        # Create user
        user_doc = await create_user(user_data.model_dump())
        
        logger.info(f"User registered: {user_doc['email']}")
        
        # Return user response (without password)
        return UserResponse(
            id=str(user_doc["_id"]),
            email=user_doc["email"],
            username=user_doc["username"],
            full_name=user_doc.get("full_name"),
            is_active=user_doc.get("is_active", True),
            created_at=user_doc["created_at"],
            last_login=user_doc.get("last_login")
        )
    except ValueError as e:
        error_msg = str(e)
        # Provide helpful message if account exists
        if "already exists" in error_msg.lower():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"An account with this email already exists. Please sign in instead."
            )
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=error_msg
        )
    except Exception as e:
        logger.error(f"Registration error: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to register user"
        )


@router.post("/login")
async def login(form_data: OAuth2PasswordRequestForm = Depends()):
    """
    Login and get access token
    Note: OAuth2PasswordRequestForm uses 'username' field but we accept email
    """
    # Try to authenticate with email
    user = await authenticate_user(form_data.username, form_data.password)
    
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    # Create access token
    access_token_expires = timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    access_token = create_access_token(
        data={"sub": str(user["_id"])},
        expires_delta=access_token_expires
    )
    
    logger.info(f"User logged in: {user['email']}")
    
    return {
        "access_token": access_token,
        "token_type": "bearer",
        "user": UserResponse(
            id=str(user["_id"]),
            email=user["email"],
            username=user["username"],
            full_name=user.get("full_name"),
            is_active=user.get("is_active", True),
            created_at=user["created_at"],
            last_login=user.get("last_login")
        )
    }


@router.get("/me", response_model=UserResponse)
async def get_me(current_user: dict = Depends(get_current_active_user)):
    """
    Get current authenticated user
    """
    return UserResponse(
        id=str(current_user["_id"]),
        email=current_user["email"],
        username=current_user["username"],
        full_name=current_user.get("full_name"),
        is_active=current_user.get("is_active", True),
        created_at=current_user["created_at"],
        last_login=current_user.get("last_login")
    )


@router.post("/refresh")
async def refresh_token(current_user: dict = Depends(get_current_active_user)):
    """
    Refresh access token
    """
    access_token_expires = timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    access_token = create_access_token(
        data={"sub": str(current_user["_id"])},
        expires_delta=access_token_expires
    )
    
    return {
        "access_token": access_token,
        "token_type": "bearer"
    }


@router.get("/oauth/{provider}/authorize")
async def oauth_authorize(
    provider: str,
    is_signup: bool = Query(False, description="Whether this is for signup (true) or login (false)")
):
    """
    Initiate OAuth flow - redirects to provider's authorization page
    
    Args:
        provider: OAuth provider (google/github)
        is_signup: If True, this is for signup flow (will check for existing accounts)
    """
    try:
        # Validate provider
        if provider not in ["google", "github"]:
            raise HTTPException(
                status_code=400, 
                detail=f"Unsupported OAuth provider: {provider}. Supported providers: google, github"
            )
        
        # Check if OAuth is configured
        if provider == "google":
            if not settings.GOOGLE_CLIENT_ID or not settings.GOOGLE_CLIENT_SECRET:
                logger.warning("Google OAuth not configured - missing credentials")
                raise HTTPException(
                    status_code=400,
                    detail="Google OAuth is not configured. Please set GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET in your .env file."
                )
        elif provider == "github":
            if not settings.GITHUB_CLIENT_ID or not settings.GITHUB_CLIENT_SECRET:
                logger.warning("GitHub OAuth not configured - missing credentials")
                raise HTTPException(
                    status_code=400,
                    detail="GitHub OAuth is not configured. Please set GITHUB_CLIENT_ID and GITHUB_CLIENT_SECRET in your .env file."
                )
        
        # Build redirect URI
        redirect_uri = f"{settings.BACKEND_BASE_URL}{settings.API_V1_PREFIX}/auth/oauth/{provider}/callback"
        
        flow_type = "signup" if is_signup else "login"
        logger.info(f"Initiating OAuth {flow_type} flow for {provider} with redirect_uri: {redirect_uri}")
        
        # Pass is_signup to encode in state parameter
        authorization_url, state = get_oauth_authorize_url(provider, redirect_uri, is_signup=is_signup)
        
        # Note: authorization_url already includes the encoded state parameter with is_signup
        logger.debug(f"OAuth authorization URL generated (state: {state[:30]}..., flow: {flow_type})")
        return RedirectResponse(url=authorization_url)
    except HTTPException:
        raise
    except ValueError as e:
        logger.error(f"OAuth configuration error: {e}")
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"OAuth authorization error: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Failed to initiate OAuth flow")


@router.get("/oauth/{provider}/callback")
async def oauth_callback(
    provider: str,
    code: str = Query(...),
    state: str = Query(None),
    error: str = Query(None)
):
    """
    OAuth callback endpoint - handles the redirect from OAuth provider
    
    Args:
        provider: OAuth provider (google/github)
        code: Authorization code from OAuth provider
        state: State parameter (encoded with is_signup flag)
        error: Error from OAuth provider (if any)
    """
    if error:
        logger.error(f"OAuth error from {provider}: {error}")
        error_msg = "oauth_failed"
        if "access_denied" in error.lower():
            error_msg = "User cancelled OAuth authorization"
        return RedirectResponse(
            url=f"{settings.OAUTH_REDIRECT_BASE_URL}/login?error={error_msg}"
        )
    
    try:
        # Extract is_signup from encoded state parameter
        # Format: original_state|is_signup:true/false
        is_signup = False
        if state and "|is_signup:" in state:
            parts = state.split("|is_signup:")
            original_state = parts[0]
            is_signup_str = parts[1] if len(parts) > 1 else "false"
            is_signup = is_signup_str.lower() == "true"
            logger.debug(f"Extracted is_signup={is_signup} from state parameter")
        
        # Build redirect URI (must match the one used in authorize)
        redirect_uri = f"{settings.BACKEND_BASE_URL}{settings.API_V1_PREFIX}/auth/oauth/{provider}/callback"
        
        # Get user info from OAuth provider
        oauth_data = await get_oauth_user_info(provider, code, redirect_uri)
        
        # Create or update user (with is_signup flag)
        try:
            user = await create_or_update_oauth_user(oauth_data, is_signup=is_signup)
        except ValueError as ve:
            # This is a signup error (account exists)
            error_msg = str(ve).replace(" ", "%20")  # URL encode spaces
            logger.warning(f"OAuth signup blocked - account exists: {oauth_data.get('email')}")
            return RedirectResponse(
                url=f"{settings.OAUTH_REDIRECT_BASE_URL}/register?error={error_msg}"
            )
        
        # Create JWT token
        access_token_expires = timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
        access_token = create_access_token(
            data={"sub": str(user["_id"])},
            expires_delta=access_token_expires
        )
        
        flow_type = "signup" if is_signup else "login"
        logger.info(f"OAuth {flow_type} successful: {user['email']} via {provider}")
        
        # Redirect to frontend with token
        return RedirectResponse(
            url=f"{settings.OAUTH_REDIRECT_BASE_URL}/auth/callback?token={access_token}&provider={provider}"
        )
    except ValueError as e:
        logger.error(f"OAuth callback validation error: {e}")
        error_msg = str(e).replace(" ", "%20")
        redirect_url = f"{settings.OAUTH_REDIRECT_BASE_URL}/register?error={error_msg}" if is_signup else f"{settings.OAUTH_REDIRECT_BASE_URL}/login?error={error_msg}"
        return RedirectResponse(url=redirect_url)
    except Exception as e:
        logger.error(f"OAuth callback error: {e}", exc_info=True)
        return RedirectResponse(
            url=f"{settings.OAUTH_REDIRECT_BASE_URL}/login?error=oauth_failed"
        )

