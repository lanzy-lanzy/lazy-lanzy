"""Shared production checks and request guards. No project imports during CLI checks."""

import hashlib
import ipaddress
import logging
import re
from urllib.parse import urlsplit

TRUE = {"1", "true", "yes"}
WINDOW = 300
events = logging.getLogger("application.security")


def entries(env, name):
    return [v.strip() for v in env.get(name, "").split(",") if v.strip()]


def valid_host(value):
    try:
        if value.startswith("[") and value.endswith("]"):
            return ipaddress.ip_address(value[1:-1]).version == 6
        return len(value) <= 253 and all(
            re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", part) for part in value.split(".")
        )
    except ValueError:
        return False


def valid_origin(value):
    try:
        url = urlsplit(value)
        return (
            url.scheme == "https"
            and bool(url.hostname)
            and valid_host(url.netloc.removesuffix(f":{url.port}"))
            and value == f"https://{url.netloc}"
        )
    except ValueError:
        return False


def production_errors(env):
    secret = env.get("DJANGO_SECRET_KEY", "").strip()
    if len(secret) < 50 or len(set(secret)) < 5 or secret.startswith("django-insecure-"):
        yield "DJANGO_SECRET_KEY"
    hosts = entries(env, "DJANGO_ALLOWED_HOSTS")
    if not hosts or not all(map(valid_host, hosts)):
        yield "DJANGO_ALLOWED_HOSTS"
    if env.get("DJANGO_DEBUG", "").strip().lower() not in {"", "0", "false", "no"}:
        yield "DJANGO_DEBUG"
    if not all(map(valid_origin, entries(env, "DJANGO_CSRF_TRUSTED_ORIGINS"))):
        yield "DJANGO_CSRF_TRUSTED_ORIGINS"
    proxy = env.get("DJANGO_BEHIND_TLS_PROXY", "").strip().lower()
    if proxy not in TRUE | {"", "0", "false", "no"}:
        yield "DJANGO_BEHIND_TLS_PROXY"
    addresses = entries(env, "DJANGO_TRUSTED_PROXY_IPS")
    if (proxy in TRUE) != bool(addresses):
        yield "DJANGO_TRUSTED_PROXY_IPS"
    for address in addresses:
        try:
            ipaddress.ip_address(address)
        except ValueError:
            yield "DJANGO_TRUSTED_PROXY_IPS"
            break


class SafeFormatter(logging.Formatter):
    """Drop URLs, credentials, tracebacks, exception arguments and request bodies."""

    def format(self, record):
        code = getattr(record, "event_code", None)
        if code not in ("login_failed", "login_succeeded", "login_throttled", "access_denied"):
            code = "application_event"
        status = getattr(record, "status_code", None)
        return f"{record.levelname} {code} {status if isinstance(status, int) else '-'}"


class RequestGuard:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        from django.conf import settings

        if request.META.get("REMOTE_ADDR") not in getattr(settings, "TRUSTED_PROXY_IPS", ()):
            request.META.pop("HTTP_X_FORWARDED_PROTO", None)
        request.public_signup = settings.PUBLIC_SIGNUP
        response = self.get_response(request)
        if hasattr(request, "_login_attempt"):
            token = request.resolver_match.url_name == "token_obtain_pair"
            ok = response.status_code == 200 if token else response.status_code == 302
            code = "login_succeeded" if ok else "login_failed"
            events.log(logging.INFO if ok else logging.WARNING, code, extra={"event_code": code})
        elif response.status_code in (401, 403):
            events.warning("access_denied", extra={"event_code": "access_denied"})
        return response

    def process_view(self, request, view, args, kwargs):
        import json

        from django.core.cache import cache
        from django.http import HttpResponse, JsonResponse

        match = request.resolver_match
        name = match.url_name
        if match.app_name == "admin" and name not in ("login", "logout", "password_change"):
            user = request.user
            # Admin is an explicit superuser boundary. Never allow self-demotion or
            # self-deletion, including bulk deletion from the user changelist.
            if user.is_authenticated and not user.is_superuser:
                return HttpResponse(status=403)
            if request.method == "POST" and name == "auth_user_changelist":
                return HttpResponse(status=403)
            if request.method == "POST" and name in ("auth_user_change", "auth_user_delete"):
                from django.contrib.admin.utils import unquote

                try:
                    target = int(unquote(kwargs["object_id"]))
                except (KeyError, ValueError):
                    return HttpResponse(status=403)
                if target == user.pk:
                    return HttpResponse(status=403)

        if name == "register" and not request.public_signup:
            return HttpResponse(status=404)
        if name not in ("login", "token_obtain_pair") or request.method != "POST":
            return None
        token = name == "token_obtain_pair"
        peer = request.META.get("REMOTE_ADDR", "")
        data = request.POST
        if token and request.content_type == "application/json":
            try:
                data = json.loads(request.body)
            except (ValueError, RecursionError):
                data = {}
        username = data.get("username", "") if isinstance(data, dict) else ""
        # Reserve attempts before authentication so concurrent requests cannot bypass the cap.
        for dimension, value, limit in (
            ("peer", peer, 60),
            ("account", str(username).strip().casefold(), 10),
        ):
            key = "login:" + dimension + hashlib.sha256(value.encode("utf8", "replace")).hexdigest()
            cache.add(key, 0, timeout=WINDOW)
            try:
                count = cache.incr(key)
            except ValueError:
                count = 1 if cache.add(key, 1, timeout=WINDOW) else cache.incr(key)
            if count > limit:
                events.warning("login_throttled", extra={"event_code": "login_throttled"})
                response = (
                    JsonResponse({"error": "Try again later."}, status=429)
                    if token
                    else (HttpResponse("Too many attempts. Try again later.", status=429))
                )
                response["Retry-After"] = str(WINDOW)
                return response
        request._login_attempt = True
        return None
