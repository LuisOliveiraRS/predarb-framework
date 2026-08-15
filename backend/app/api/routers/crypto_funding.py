"""API do monitor de funding de perpétuos.

Mesma disciplina da Fase 20C: os endpoints **nascem exigindo
autenticação**, e a dependência fica no roteador, não rota a rota,
para que endpoints futuros nasçam protegidos por construção sem
depender de alguém lembrar.

Nenhum endpoint dispara coleta. Todos leem o retrato em memória
produzido pelo coletor, e o serviço é construído sob demanda para
que importar este módulo não abra cliente HTTP.
"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Response

from app.auth.dependencies import require_dashboard_user
from app.core.settings import settings


router = APIRouter(
    prefix="/crypto/funding",
    tags=["Crypto Funding Monitor"],
    dependencies=[Depends(require_dashboard_user)],
)


def _no_store(response: Response) -> None:
    response.headers["Cache-Control"] = "no-store"


def _disabled_payload() -> dict[str, Any]:
    """Desligado é configuração válida, não falha.

    Devolve 200 com estado explícito para que quem consome
    distinga "não configurado" de "configurado e sem dado".
    """

    return {
        "status": "DISABLED",
        "snapshot_available": False,
        "detail": (
            "CRYPTO_FUNDING_ENABLED está desligado. "
            "Nenhum ciclo é executado."
        ),
        "market_data_only": True,
        "read_only": True,
        "execution_authorized": False,
        "financial_execution": False,
        "automatic_execution_authorized": False,
        "order_submission_available": False,
    }


def _service() -> Any:
    from app.crypto_arbitrage.funding.factory import (
        get_funding_service,
    )

    return get_funding_service()


@router.get("/snapshot")
async def crypto_funding_snapshot(
    response: Response,
) -> dict[str, Any]:
    """Último retrato de funding. Não dispara coleta."""

    _no_store(response)

    if not settings.CRYPTO_FUNDING_ENABLED:
        return _disabled_payload()

    return _service().snapshot()


@router.get("/status")
async def crypto_funding_status(
    response: Response,
) -> dict[str, Any]:
    """Estado do coletor: ciclos, falhas e erros por venue."""

    _no_store(response)

    if not settings.CRYPTO_FUNDING_ENABLED:
        payload = _disabled_payload()
        payload["enabled"] = False
        payload["cycles"] = 0

        return payload

    return _service().status()
