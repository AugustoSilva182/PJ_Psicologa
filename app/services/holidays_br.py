"""Cálculo de feriados nacionais do Brasil com cache e fallback nativo exato."""

from __future__ import annotations

from datetime import date, timedelta
from functools import lru_cache

try:
    import holidays as _holidays_lib
except ImportError:  # pragma: no cover - fallback nativo cobre execução offline
    _holidays_lib = None


def calcular_pascoa(ano: int) -> date:
    """Calcula a data da Páscoa gregoriana pelo algoritmo de Meeus/Jones/Butcher."""
    a = ano % 19
    b = ano // 100
    c = ano % 100
    d = b // 4
    e = b % 4
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i = c // 4
    k = c % 4
    l = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l) // 451
    mes = (h + l - 7 * m + 114) // 31
    dia = ((h + l - 7 * m + 114) % 31) + 1
    return date(ano, mes, dia)


def _feriados_nativos_br(ano: int) -> dict[date, str]:
    """Gera o dicionário exato de feriados e recessos nacionais brasileiros."""
    pascoa = calcular_pascoa(ano)
    return {
        date(ano, 1, 1): "Confraternização Universal",
        pascoa - timedelta(days=48): "Carnaval (Segunda-feira)",
        pascoa - timedelta(days=47): "Carnaval",
        pascoa - timedelta(days=2): "Sexta-Feira Santa",
        date(ano, 4, 21): "Tiradentes",
        date(ano, 5, 1): "Dia do Trabalho",
        pascoa + timedelta(days=60): "Corpus Christi",
        date(ano, 9, 7): "Independência do Brasil",
        date(ano, 10, 12): "Nossa Senhora Aparecida",
        date(ano, 11, 2): "Finados",
        date(ano, 11, 15): "Proclamação da República",
        date(ano, 11, 20): "Dia da Consciência Negra",
        date(ano, 12, 25): "Natal",
    }


@lru_cache(maxsize=32)
def obter_feriados_nacionais_br(ano: int) -> dict[date, str]:
    """Retorna todos os feriados nacionais do Brasil para o ano informado.

    Combina a biblioteca `holidays` (quando disponível) com o cálculo nativo
    para garantir cobertura completa mesmo em ambientes offline.
    """
    feriados = _feriados_nativos_br(ano)

    if _holidays_lib is not None:
        try:
            externos = _holidays_lib.Brazil(years=ano, language="pt_BR")
            for data_feriado, nome in externos.items():
                if isinstance(data_feriado, date) and data_feriado not in feriados:
                    feriados[data_feriado] = str(nome)
        except Exception:
            # Mantém o cálculo nativo caso a versão da biblioteca não suporte pt_BR.
            pass

    return dict(sorted(feriados.items(), key=lambda item: item[0]))


def verificar_feriado_br(data_ref: date) -> str | None:
    """Retorna o nome do feriado nacional caso `data_ref` seja feriado, ou `None`."""
    return obter_feriados_nacionais_br(data_ref.year).get(data_ref)


def listar_proximos_feriados(
    a_partir_de: date | None = None, limite: int = 8
) -> list[tuple[date, str]]:
    """Retorna os próximos feriados nacionais a partir de uma data."""
    inicio = a_partir_de or date.today()
    candidatos: list[tuple[date, str]] = []
    for ano in (inicio.year, inicio.year + 1):
        for data_feriado, nome in obter_feriados_nacionais_br(ano).items():
            if data_feriado >= inicio:
                candidatos.append((data_feriado, nome))
    return candidatos[: max(1, limite)]
