"""Vercel FastAPI entry point for the password-protected Tripwise demo."""

import hmac
import logging
import os
from functools import partial
from secrets import token_hex

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.security import HTTPBasic, HTTPBasicCredentials
from starlette.middleware.sessions import SessionMiddleware

from prototype import app as engine
from prototype.hosted_storage import connect

logger = logging.getLogger(__name__)
app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
basic = HTTPBasic(auto_error=False)
session_secret = os.getenv('TRIPWISE_SESSION_SECRET')
password = os.getenv('TRIPWISE_DEMO_PASSWORD')
database_url = os.getenv('DATABASE_URL')
app.add_middleware(SessionMiddleware, secret_key=session_secret or token_hex(32),
                   session_cookie='tripwise_session', https_only=True, same_site='lax')


def authorize(request: Request, credentials: HTTPBasicCredentials | None = Depends(basic)):
    if not all((password, database_url, session_secret)):
        raise HTTPException(503, 'Hosted demo configuration is incomplete.')
    if not credentials or credentials.username != 'demo' or not hmac.compare_digest(
        credentials.password.encode(), password.encode()
    ):
        raise HTTPException(401, 'Demo sign-in required.', headers={'WWW-Authenticate': 'Basic realm="Tripwise"'})
    if 'visitor' not in request.session:
        request.session['visitor'] = token_hex(16)
    return request.session['visitor']


@app.get('/')
def index(visitor=Depends(authorize)):
    return FileResponse(engine.ROOT / 'static' / 'index.html', headers={'Cache-Control': 'private, no-store'})


@app.get('/{asset}')
def static_asset(asset: str, visitor=Depends(authorize)):
    if asset not in {'styles.css', 'destination-ui.js', 'goa.html'}:
        raise HTTPException(404)
    return FileResponse(engine.ROOT / 'static' / asset, headers={'Cache-Control': 'private, no-store'})


def handle(path, payload, visitor):
    if 'profile' in payload:
        profile = payload['profile']
        if not isinstance(profile, str) or not 1 <= len(profile.strip()) <= 60:
            return JSONResponse({'error': 'Enter a valid profile name.'}, status_code=400)
        payload = {**payload, 'profile': f'{visitor}:{profile.strip()}'}
    token = engine.storage.set(partial(connect, database_url, payload.get('profile', visitor)))
    try:
        return JSONResponse(engine.dispatch(path, payload), headers={'Cache-Control': 'private, no-store'})
    except (ValueError, TypeError, KeyError, OverflowError) as error:
        return JSONResponse({'error': str(error)}, status_code=400)
    except Exception:
        logger.exception('Tripwise request failed on %s', path)
        return JSONResponse({'error': 'The demo could not complete this request.'}, status_code=503)
    finally:
        engine.storage.reset(token)


@app.post('/{action}')
def destination_action(action: str, payload: dict, visitor=Depends(authorize)):
    if action not in {'recommendations', 'feedback', 'itineraries', 'history'}:
        raise HTTPException(404)
    return handle(f'/{action}', payload, visitor)


@app.post('/api/{action}')
def goa_action(action: str, payload: dict, visitor=Depends(authorize)):
    if action not in {'plan', 'destinations', 'feedback', 'reset'}:
        raise HTTPException(404)
    return handle(f'/api/{action}', payload, visitor)
