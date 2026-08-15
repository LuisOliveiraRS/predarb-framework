"""Fase 31C — painel do monitor de funding.

Segue o padrão das fases 12B, 14, 15, 17 e 20D: a suíte não
executa JavaScript, então o contrato do front é verificado sobre o
próprio fonte. É rasteiro de propósito — pega remoção acidental de
`id`, troca de endpoint e regressão de encoding, que foram os
defeitos que de fato ocorreram neste dashboard.

As asserções negativas são escopadas ao bloco de funding, para que
um `POST` legítimo em outro painel não quebre esta fase.
"""

import re
from pathlib import Path


HTML = Path(
    "app/dashboard/templates/dashboard.html"
).read_text(encoding="utf-8")

JS = Path(
    "app/dashboard/static/js/dashboard.js"
).read_text(encoding="utf-8")

CSS = Path(
    "app/dashboard/static/css/dashboard.css"
).read_text(encoding="utf-8")

FUNDING_JS = JS.split("const cryptoFundingState")[-1]


def test_panel_and_navigation_exist():
    assert 'id="crypto-funding-panel"' in HTML
    assert 'href="#crypto-funding-panel"' in HTML
    assert (
        '"crypto-funding-panel": "Monitor de Funding"' in JS
    )


def test_panel_declares_every_id_the_script_writes():
    for element_id in (
        "crypto-funding-series",
        "crypto-funding-best",
        "crypto-funding-cost",
        "crypto-funding-cycles",
        "crypto-funding-failures",
        "crypto-funding-venues",
        "crypto-funding-last-status",
        "crypto-funding-alerts",
        "crypto-funding-status",
        "crypto-funding-body",
        "crypto-funding-refresh",
    ):
        assert f'id="{element_id}"' in HTML, element_id
        assert f'"{element_id}"' in JS, element_id


def test_it_reads_the_snapshot_and_status_only():
    assert '"/crypto/funding/snapshot"' in JS
    assert '"/crypto/funding/status"' in JS


def test_the_panel_never_triggers_collection():
    """A licao da Fase 17 aplicada ao front.

    Coleta por acesso liga a carga upstream ao trafego do painel
    em vez do intervalo configurado.
    """
    assert "force_refresh" not in FUNDING_JS
    assert 'method: "POST"' not in FUNDING_JS
    assert "/crypto/funding/scan" not in FUNDING_JS
    assert "/crypto/funding/collect" not in FUNDING_JS


def test_auth_failures_get_their_own_message():
    """401/403 nao podem colapsar em 'falhou o monitor'.

    Colapsar reproduziria no painel o defeito de mensagem unica
    ja registrado no login, na mesma base de codigo.
    """
    assert "response.status === 401" in FUNDING_JS
    assert "response.status === 403" in FUNDING_JS
    assert "isAuthError" in FUNDING_JS
    assert "sem MFA" in FUNDING_JS


def test_a_disabled_monitor_renders_as_configuration():
    """Desligado e o estado default: um painel que parecesse
    quebrado nele geraria investigacao inutil."""
    assert "renderCryptoFundingDisabled" in FUNDING_JS
    assert 'payload.status === "DISABLED"' in FUNDING_JS
    assert "Monitor de funding desligado." in FUNDING_JS


def test_a_status_failure_does_not_blank_the_panel():
    """O retrato e a informacao principal; o status e apoio."""
    assert "STATUS_INDISPONÍVEL" in FUNDING_JS


def test_a_series_without_an_interval_shows_the_reason():
    """Anualizar com intervalo chutado e o que a 31A recusa."""
    assert "entry.interval_error" in FUNDING_JS


def test_days_to_recover_says_never_instead_of_a_big_number():
    """None significa que a entrada nunca se paga."""
    assert '"nunca"' in FUNDING_JS


def test_negative_funding_is_marked_visually():
    """Basis invertido: quem esta comprado paga em vez de
    receber, e um sinal de menos passa batido numa tabela cheia
    de percentuais."""
    assert "crypto-funding-negative" in FUNDING_JS
    assert ".crypto-funding-negative" in CSS


def test_alerts_do_not_reuse_the_green_radar_class():
    """.real-radar-alerts e verde porque sinaliza oportunidade.

    Usa-la para 'a OKX nao respondeu' pintaria um erro de verde.
    """
    assert ".crypto-funding-alerts" in CSS
    assert "real-radar-alerts" not in FUNDING_JS


def test_the_refresh_interval_matches_the_collector():
    """O coletor roda a cada 15 minutos e o funding liquida a
    cada 8 horas: atualizar a cada 60s so redesenharia o mesmo
    retrato."""
    assert "300000" in FUNDING_JS
    assert "60000" not in FUNDING_JS


def test_the_disclaimer_states_the_risk():
    """Rendimento observado nao e promessa, e o basis exige
    manter posicao."""
    assert "crypto-funding-disclaimer" in HTML
    assert "liquida" in HTML
    assert "somente leitura" in HTML


def test_the_table_header_matches_the_rendered_columns():
    """Dez colunas no cabecalho e dez no colSpan da linha
    vazia."""
    assert "cell.colSpan = 10" in FUNDING_JS


def test_no_mojibake_in_the_funding_block():
    """dashboard.js e UTF-8 valido e aceita acento direto."""
    for broken in ("Ã§", "Ã£", "?ao", "?es"):
        assert broken not in FUNDING_JS, broken


def test_assets_share_a_bumped_version():
    """O painel novo nao chega a quem ja visitou o dashboard se
    a query string nao mudar."""
    js_version = re.search(
        r"dashboard\.js\?v=([\w.\-]+)",
        HTML,
    ).group(1)

    assert "31c" in js_version
    assert f"dashboard.css?v={js_version}" in HTML
