"""Pendencias sem fase atribuida, registradas nas secoes 4 e 23.

Tres defeitos que conviviam com a Fase 20 sem pertencer a ela:

1. a Etapa 1 do rollout de autenticacao era inexecutavel, porque
   a pagina de login expulsava o usuario antes de renderizar o
   formulario;
2. causas distintas de falha de login colapsavam numa unica
   mensagem, sem deixar rastro que permitisse separa-las;
3. /docs, /redoc e /openapi.json respondiam publicamente e
   descreviam a superficie completa da API.

O contrato do front e verificado sobre o proprio fonte, como nas
fases 12B, 14, 15, 17 e 20D: a suite nao executa JavaScript.
"""

from pathlib import Path

import httpx
import logging
import pytest
from fastapi.testclient import TestClient

from app.auth.errors import (
    AuthProviderError,
    InactiveUserError,
    InvalidAccessTokenError,
    InvalidCredentialsError,
    SessionRefreshError,
)
from app.auth.router import _translate_auth_error
from app.auth.session_client import (
    SupabaseSessionClient,
    _provider_error_context,
    mask_email,
)
from app.core.application import create_app
from app.core.settings import settings


AUTH_JS = Path(
    "app/dashboard/static/js/auth.js"
).read_text(encoding="utf-8")

HTML = Path(
    "app/dashboard/templates/dashboard.html"
).read_text(encoding="utf-8")


@pytest.fixture
def docs_disabled(monkeypatch):
    monkeypatch.setattr(settings, "API_DOCS_ENABLED", False)

    with TestClient(create_app()) as test_client:
        yield test_client


@pytest.fixture
def docs_enabled(monkeypatch):
    monkeypatch.setattr(settings, "API_DOCS_ENABLED", True)

    with TestClient(create_app()) as test_client:
        yield test_client


# --- Defeito 1: o redirect que travava a Etapa 1 --------------


def test_login_page_only_skips_the_form_when_auth_is_disabled():
    """enabled=true e dashboard_required=false precisa renderizar.

    Era o unico estado em que nao se conseguia fazer login pela
    interface, e justamente o estado intermediario que o rollout
    em duas etapas propunha.
    """
    block = AUTH_JS.split(
        "async function checkExistingSession"
    )[-1].split("const response")[0]

    # O comentario que explica a correcao cita justamente o
    # termo que a assercao proibe. Comparar codigo com codigo.
    guard = "\n".join(
        line
        for line in block.splitlines()
        if not line.strip().startswith("//")
    )

    assert "!config.enabled" in guard
    assert "dashboard_required" not in guard


def test_login_page_still_redirects_an_established_session():
    """A correcao nao pode custar o redirect de quem ja entrou."""
    assert '"/auth/me"' in AUTH_JS
    assert "window.location.replace(nextPath)" in AUTH_JS
    assert "requiresMfa(payload?.user)" in AUTH_JS


# --- Defeito 2: causas distintas, mensagem unica --------------


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("operador@predarb.com", "o***@predarb.com"),
        ("  OPERADOR@Predarb.com ", "o***@predarb.com"),
        ("sem-arroba", "<invalido>"),
        ("@predarb.com", "<invalido>"),
        ("operador@", "<invalido>"),
        ("", "<invalido>"),
    ],
)
def test_mask_email_identifies_without_publishing(raw, expected):
    assert mask_email(raw) == expected


def test_provider_context_keeps_only_the_supabase_labels():
    response = httpx.Response(
        400,
        json={
            "error": "invalid_grant",
            "error_code": "invalid_credentials",
            "error_description": "Invalid login credentials",
            "msg": "Invalid login credentials",
            "password": "nunca-deveria-aparecer",
            "access_token": "nunca-deveria-aparecer",
        },
    )

    context = _provider_error_context(response)

    assert context["status_code"] == 400
    assert context["error_code"] == "invalid_credentials"
    assert context["error"] == "invalid_grant"
    assert "password" not in context
    assert "access_token" not in context


def test_provider_context_survives_a_body_that_is_not_json():
    response = httpx.Response(403, text="<html>bloqueado</html>")

    assert _provider_error_context(response) == {
        "status_code": 403,
    }


def test_provider_context_truncates_long_values():
    response = httpx.Response(
        400,
        json={"error_description": "x" * 500},
    )

    context = _provider_error_context(response)

    assert len(context["error_description"]) == 120


@pytest.mark.asyncio
async def test_rejected_login_logs_the_cause_and_hides_it(caplog):
    """A tela continua generica; o log passa a distinguir."""

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            400,
            json={
                "error_code": "email_not_confirmed",
                "msg": "Email not confirmed",
            },
        )

    client = SupabaseSessionClient(
        settings,
        http_client=httpx.AsyncClient(
            transport=httpx.MockTransport(handler),
        ),
    )

    with caplog.at_level(logging.WARNING):
        with pytest.raises(InvalidCredentialsError) as raised:
            await client.password_login(
                email="operador@predarb.com",
                password="uma-senha-qualquer",
            )

    # O usuario final nao aprende nada novo.
    assert str(raised.value) == "E-mail ou senha invalidos."

    logged = caplog.text

    # O operador, sim.
    assert "email_not_confirmed" in logged
    assert "stage=password_login" in logged
    assert "o***@predarb.com" in logged

    # E a senha nao vaza por nenhum caminho.
    assert "uma-senha-qualquer" not in logged
    assert "operador@predarb.com" not in logged


@pytest.mark.parametrize(
    "stage",
    [
        "password_login",
        "access_token_verification",
        "refresh_session",
    ],
)
def test_translate_auth_error_records_the_stage(caplog, stage):
    with caplog.at_level(logging.WARNING):
        translated = _translate_auth_error(
            InvalidAccessTokenError("detalhe interno"),
            stage=stage,
        )

    assert translated.status_code == 401
    assert translated.detail == "Credenciais ou sessao invalidas."

    assert f"stage={stage}" in caplog.text
    assert "InvalidAccessTokenError" in caplog.text

    # O texto interno da excecao nao chega ao cliente.
    assert "detalhe interno" not in str(translated.detail)


def test_the_three_collapsed_errors_stay_distinguishable(caplog):
    """As tres viram a mesma resposta, mas nao o mesmo log."""
    names = []

    for error in (
        InvalidCredentialsError("a"),
        InvalidAccessTokenError("b"),
        SessionRefreshError("c"),
    ):
        caplog.clear()

        with caplog.at_level(logging.WARNING):
            translated = _translate_auth_error(
                error,
                stage="password_login",
            )

        assert translated.status_code == 401
        assert (
            translated.detail
            == "Credenciais ou sessao invalidas."
        )

        names.append(type(error).__name__ in caplog.text)

    assert all(names)


def test_other_error_families_keep_their_own_responses(caplog):
    with caplog.at_level(logging.WARNING):
        forbidden = _translate_auth_error(
            InactiveUserError("x"),
            stage="password_login",
        )
        unavailable = _translate_auth_error(
            AuthProviderError("y"),
            stage="password_login",
        )

    assert forbidden.status_code == 403
    assert unavailable.status_code == 503


# --- Defeito 3: /docs e /openapi.json publicos ----------------


@pytest.mark.parametrize(
    "path",
    ["/docs", "/redoc", "/openapi.json"],
)
def test_documentation_is_not_registered_by_default(
    docs_disabled,
    path,
):
    """404, nao 401: a rota nao chega a existir.

    Proteger com autenticacao ainda revelaria que ela existe. O
    default fail-closed simplesmente nao a registra.
    """
    assert docs_disabled.get(path).status_code == 404


@pytest.mark.parametrize(
    "path",
    ["/docs", "/redoc", "/openapi.json"],
)
def test_documentation_answers_when_explicitly_enabled(
    docs_enabled,
    path,
):
    assert docs_enabled.get(path).status_code == 200


def test_default_is_closed():
    """O default do campo, nao o valor do .env da maquina."""
    field = type(settings).model_fields["API_DOCS_ENABLED"]

    assert field.default is False


def test_root_does_not_advertise_a_route_that_is_gone(
    docs_disabled,
):
    payload = docs_disabled.get("/").json()

    assert payload["documentation"] is None


def test_root_advertises_the_route_when_enabled(docs_enabled):
    payload = docs_enabled.get("/").json()

    assert payload["documentation"] == "/docs"


def test_dashboard_hides_the_api_docs_link_when_disabled(
    docs_disabled,
):
    body = docs_disabled.get("/dashboard").text

    assert 'href="/docs"' not in body


def test_dashboard_shows_the_api_docs_link_when_enabled(
    docs_enabled,
):
    body = docs_enabled.get("/dashboard").text

    assert 'href="/docs"' in body


def test_the_template_guards_the_link_instead_of_dropping_it():
    assert "{% if api_docs_enabled %}" in HTML
    assert 'href="/docs"' in HTML


def test_openapi_schema_is_still_buildable_in_process(
    docs_disabled,
):
    """Desligar a rota nao pode quebrar app.openapi().

    Outros testes da suite montam o esquema em memoria para
    inspecionar rotas; so a publicacao HTTP foi fechada.
    """
    schema = docs_disabled.app.openapi()

    assert schema["info"]["title"] == settings.APP_NAME
    assert schema["paths"]
    assert "/" in schema["paths"]
