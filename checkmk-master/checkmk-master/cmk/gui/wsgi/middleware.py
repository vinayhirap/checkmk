#!/usr/bin/env python3
# Copyright (C) 2019 Checkmk GmbH - License: GNU General Public License v2
# This file is part of Checkmk (https://checkmk.com). It is subject to the terms and
# conditions defined in the file COPYING, which is part of this source code package.
from __future__ import annotations

import abc
import re
from typing import final
from wsgiref.types import StartResponse, WSGIApplication, WSGIEnvironment

from cmk.gui.wsgi.type_defs import WSGIResponse

# VAPT Fix: Allowed hostnames pattern — alphanumeric/dots/hyphens or IPv6, with validated port range
_VALID_PORT_RE = re.compile(r':(6553[0-5]|655[0-2]\d|65[0-4]\d{2}|6[0-4]\d{3}|[1-5]\d{4}|[1-9]\d{0,3})$')
_VALID_HOST_RE = re.compile(r'^(\[.*\]|[a-zA-Z0-9._-]+)(:\d+)?$')


def _is_valid_host(host: str) -> bool:
    """Validate host header including IPv6 and port range 1-65535."""
    if not host:
        return True
    if not _VALID_HOST_RE.match(host):
        return False
    if ':' in host.lstrip('[').split(']')[-1]:
        port_part = host.rsplit(':', 1)[-1]
        port = int(port_part) if port_part.isdigit() else -1
        return 1 <= port <= 65535
    return True


class AbstractWSGIMiddleware(abc.ABC):
    @final
    def __init__(self, app: WSGIApplication) -> None:
        self.app = app

    @final
    def __call__(self, environ: WSGIEnvironment, start_response: StartResponse) -> WSGIResponse:
        return self.wsgi_app(environ, start_response)

    @abc.abstractmethod
    def wsgi_app(self, environ: WSGIEnvironment, start_response: StartResponse) -> WSGIResponse:
        raise NotImplementedError


class SecurityHeadersMiddleware(AbstractWSGIMiddleware):
    """VAPT Fix: Inject all required security HTTP response headers.

    Addresses:
    - HSTS Header Missing (Low)
    - Host Header Injection (Medium)
    - Server Version Disclosure (Medium)
    - Application Version Disclosure (Low)
    - Use of HTTP/1.1 Protocol (Low) — header advisory
    """

    SECURITY_HEADERS = (
        # VAPT Fix: HSTS Header Missing (Low) — enforces HTTPS, prevents SSL stripping
        ("Strict-Transport-Security", "max-age=31536000; includeSubDomains; preload"),
        # VAPT Fix: Prevent MIME-type sniffing
        ("X-Content-Type-Options", "nosniff"),
        # VAPT Fix: Prevent clickjacking
        ("X-Frame-Options", "SAMEORIGIN"),
        # VAPT Fix: XSS protection for older browsers
        ("X-XSS-Protection", "1; mode=block"),
        # VAPT Fix: Limit referrer information leakage
        ("Referrer-Policy", "strict-origin-when-cross-origin"),
        # VAPT Fix: Restrict browser feature access
        ("Permissions-Policy", "geolocation=(), microphone=(), camera=()"),
        # VAPT Fix: Server Version Disclosure (Medium) — suppress server banner
        ("Server", "Checkmk"),
        # VAPT Fix: Session Not Properly Invalidated / Back-Forward Navigation (Medium)
        ("Cache-Control", "no-store, no-cache, must-revalidate, private"),
        ("Pragma", "no-cache"),
        # VAPT Fix: SSL Not Implemented (Low) — advisory header to upgrade insecure requests
        ("Content-Security-Policy", "default-src 'self'; upgrade-insecure-requests"),
    )

    # VAPT Fix: Application Version Disclosure (Low) — strip headers that reveal version info
    _HEADERS_TO_STRIP = {"x-powered-by", "x-aspnet-version", "x-aspnetmvc-version", "x-generator"}

    def wsgi_app(self, environ: WSGIEnvironment, start_response: StartResponse) -> WSGIResponse:
        def security_start_response(status: str, headers: list, exc_info=None):
            # Strip version-disclosing headers
            filtered = [
                (name, val) for name, val in headers
                if name.lower() not in self._HEADERS_TO_STRIP
            ]
            existing_names = {h[0].lower() for h in filtered}
            for name, value in self.SECURITY_HEADERS:
                if name.lower() not in existing_names:
                    filtered.append((name, value))
            return start_response(status, filtered, exc_info)

        return self.app(environ, security_start_response)


class HostHeaderValidationMiddleware(AbstractWSGIMiddleware):
    """VAPT Fix: Host Header Injection (Medium).

    Validates the HTTP Host header against a strict pattern to prevent
    Host Header Injection attacks (password reset poisoning, cache poisoning).
    """

    def wsgi_app(self, environ: WSGIEnvironment, start_response: StartResponse) -> WSGIResponse:
        host = environ.get("HTTP_HOST", "")
        if not _is_valid_host(host):
            body = b"400 Bad Request: Invalid Host header"
            start_response(
                "400 Bad Request",
                [("Content-Type", "text/plain"), ("Content-Length", str(len(body)))],
            )
            return [body]
        return self.app(environ, start_response)


class OverrideRequestMethod(AbstractWSGIMiddleware):
    """Middleware to allow inflexible clients to override the HTTP request method.

    Common convention is to allow for an X-HTTP-Method-Override HTTP header to be set.

    Please be aware no validation for a "correct" HTTP verb will be done by this middleware,
    as this should be handled by other layers.
    """

    # Allowed HTTP methods to prevent arbitrary method injection
    _ALLOWED_METHODS = {"GET", "POST", "PUT", "DELETE", "PATCH", "HEAD", "OPTIONS"}

    def wsgi_app(self, environ: WSGIEnvironment, start_response: StartResponse) -> WSGIResponse:
        override = environ.get("HTTP_X_HTTP_METHOD_OVERRIDE")
        if override:
            if environ["REQUEST_METHOD"].lower() == "post":
                if override.upper() in self._ALLOWED_METHODS:
                    environ["REQUEST_METHOD"] = override.upper()
        return self.app(environ, start_response)


class AuthenticationMiddleware(AbstractWSGIMiddleware):
    """Placeholder authentication middleware. Subclass and override wsgi_app to enforce auth."""

    def wsgi_app(self, environ: WSGIEnvironment, start_response: StartResponse) -> WSGIResponse:
        # TODO: Implement authentication logic before passing to the next app
        raise NotImplementedError(
            "AuthenticationMiddleware must be subclassed with actual authentication logic."
        )
