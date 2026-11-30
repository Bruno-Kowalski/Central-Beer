"""Geração de CSV para abrir direto no Excel/LibreOffice em português.

- Separador `;` e vírgula decimal (padrão pt-BR).
- UTF-8 com BOM, para o Excel reconhecer acentos.
- Valores em reais ("47,50"); datas em dd/mm/aaaa HH:MM no fuso de Brasília.
- Proteção contra injeção de fórmula: textos iniciados por = + - @ (ou tab/CR)
  recebem um apóstrofo, para não serem executados como fórmula.
"""

import csv
import io
from datetime import date, datetime

from django.http import HttpResponse
from django.utils import timezone

INICIOS_PERIGOSOS = ("=", "+", "-", "@", "\t", "\r")


def reais(centavos):
    """4750 → '47,50'; -100 → '-1,00'."""
    if centavos is None:
        return ""
    sinal = "-" if centavos < 0 else ""
    centavos = abs(int(centavos))
    return f"{sinal}{centavos // 100},{centavos % 100:02d}"


def _celula(valor):
    if valor is None:
        return ""
    if isinstance(valor, bool):
        return "Sim" if valor else "Não"
    if isinstance(valor, datetime):
        return timezone.localtime(valor).strftime("%d/%m/%Y %H:%M")
    if isinstance(valor, date):
        return valor.strftime("%d/%m/%Y")
    texto = str(valor)
    if texto.startswith(INICIOS_PERIGOSOS) and not _numero(texto):
        return "'" + texto
    return texto


def _numero(texto):
    """Números negativos (ex.: diferença '-1,00') não são fórmulas."""
    return texto.replace(",", "", 1).replace(".", "", 1).lstrip("-").isdigit()


def resposta_csv(nome_arquivo, cabecalho, linhas):
    buffer = io.StringIO()
    escritor = csv.writer(buffer, delimiter=";", quoting=csv.QUOTE_MINIMAL, lineterminator="\r\n")
    escritor.writerow(cabecalho)
    for linha in linhas:
        escritor.writerow([_celula(v) for v in linha])
    resposta = HttpResponse("﻿" + buffer.getvalue(), content_type="text/csv; charset=utf-8")
    resposta["Content-Disposition"] = f'attachment; filename="{nome_arquivo}"'
    return resposta
