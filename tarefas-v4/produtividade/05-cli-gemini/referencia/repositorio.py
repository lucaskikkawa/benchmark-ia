import csv
from datetime import date
from decimal import Decimal, InvalidOperation
import json
from pathlib import Path
import re
from tempfile import NamedTemporaryFile
import unicodedata

UNIDADES = {"g": ("g", Decimal("1")), "kg": ("g", Decimal("1000")), "ml": ("ml", Decimal("1")), "l": ("ml", Decimal("1000")), "un": ("un", Decimal("1"))}
UNIDADES_BASE = {"g", "ml", "un"}
RE_DATA = re.compile(r"^\d{4}-\d{2}-\d{2}$")
COLUNAS_CSV = {"operacao", "item", "quantidade", "unidade"}


class ErroDominio(Exception): ...
class ErroUso(Exception): ...


def normalizar_nome(nome: str) -> str:
    if not isinstance(nome, str) or not (limpo := " ".join(unicodedata.normalize("NFC", nome).split()).casefold()):
        raise ErroUso("Nome do ingrediente inválido ou vazio")
    return limpo


def normalizar_lote_id(lote_id: str | None) -> str | None:
    if lote_id is None:
        return None
    if not isinstance(lote_id, str) or not (limpo := unicodedata.normalize("NFC", lote_id).strip()):
        raise ErroUso("lote-id inválido ou vazio")
    return limpo


def validar_data(valor: str) -> date:
    if not isinstance(valor, str) or not RE_DATA.match(limpo := valor.strip()):
        raise ErroUso(f"Data inválida: {valor}")
    try:
        return date.fromisoformat(limpo)
    except ValueError as exc:
        raise ErroUso(f"Data inexistente no calendário: {valor}") from exc


def converter_quantidade(qtd_raw, unidade: str, *, permitir_zero: bool = False) -> tuple[Decimal, str]:
    if not isinstance(unidade, str) or (u := unidade.strip()) not in UNIDADES or isinstance(qtd_raw, bool):
        raise ErroUso("Unidade ou quantidade inválida")
    try:
        qtd = Decimal(qtd_raw.strip() if isinstance(qtd_raw, str) else str(qtd_raw))
    except (InvalidOperation, ValueError) as exc:
        raise ErroUso(f"Quantidade inválida: {qtd_raw}") from exc
    if not qtd.is_finite() or (qtd < 0 if permitir_zero else qtd <= 0):
        raise ErroUso("Quantidade fora do intervalo permitido")
    base, fator = UNIDADES[u]
    if base == "un" and qtd != qtd.to_integral_value():
        raise ErroUso("Quantidade para unidade 'un' deve ser inteira")
    return qtd * fator, base


def carregar_estado(caminho: Path) -> dict:
    caminho = Path(caminho)
    if not caminho.exists():
        return {"itens": {}, "lotes_importados": set()}
    try:
        dados = json.loads(caminho.read_text(encoding="utf-8"))
        if not isinstance(dados, dict) or not isinstance(dados.get("itens"), dict):
            raise ErroUso("Estrutura do arquivo de estoque inválida")
        lotes_raw = dados.get("lotes_importados", [])
        if not isinstance(lotes_raw, list) or any(not isinstance(x, str) for x in lotes_raw):
            raise ErroUso("lotes_importados inválido")
        itens = {}
        for nome, reg in dados["itens"].items():
            chave, u = normalizar_nome(nome), reg["unidade"]
            if u not in UNIDADES_BASE:
                raise ErroUso(f"Unidade-base inválida no banco: {u}")
            qtd, minimo = Decimal(str(reg["quantidade"])), Decimal(str(reg.get("minimo", "0")))
            if not (qtd.is_finite() and minimo.is_finite()):
                raise ErroUso("Valor numérico não finito no banco")
            itens[chave] = {"quantidade": qtd, "unidade": u, "minimo": minimo, "validade": validar_data(reg["validade"]) if reg.get("validade") else None}
        return {"itens": itens, "lotes_importados": {normalizar_lote_id(x) for x in lotes_raw}}
    except ErroUso:
        raise
    except (OSError, json.JSONDecodeError, KeyError, TypeError, AttributeError, InvalidOperation, ValueError) as exc:
        raise ErroUso(f"Arquivo de estoque inválido: {exc}") from exc


def salvar_estado(caminho: Path, estado: dict) -> None:
    caminho = Path(caminho)
    serial = {
        "itens": {
            k: {"quantidade": str(r["quantidade"]), "unidade": r["unidade"], "minimo": str(r.get("minimo", Decimal("0"))), "validade": r["validade"].isoformat() if r.get("validade") else None}
            for k, r in sorted(estado["itens"].items())
        },
        "lotes_importados": sorted(estado.get("lotes_importados", set())),
    }
    caminho.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile("w", encoding="utf-8", dir=caminho.parent, delete=False) as arq:
        tmp = Path(arq.name)
        try:
            json.dump(serial, arq, ensure_ascii=False, indent=2)
        except Exception:
            tmp.unlink(missing_ok=True)
            raise
    tmp.replace(caminho)


def carregar_csv(caminho: Path) -> list[dict]:
    caminho = Path(caminho)
    if not caminho.is_file():
        raise ErroUso(f"Arquivo CSV não encontrado: {caminho}")
    ops: list[dict] = []
    try:
        with caminho.open("r", encoding="utf-8-sig", newline="") as arq:
            reader = csv.DictReader(arq, delimiter=",")
            if not reader.fieldnames or not COLUNAS_CSV.issubset({c.strip() for c in reader.fieldnames if c is not None}):
                raise ErroUso("CSV sem cabeçalho válido ou faltando colunas obrigatórias")
            reader.fieldnames = [c.strip() if c is not None else c for c in reader.fieldnames]
            for idx, row in enumerate(reader, start=2):
                if None in row or any(v is None for v in row.values()):
                    raise ErroUso(f"Linha {idx} com colunas faltantes ou excedentes")
                op = row["operacao"].strip().casefold()
                if op not in ("entrada", "saida", "definir-minimo"):
                    raise ErroUso(f"Operação inválida na linha {idx}: {op}")
                qtd, base = converter_quantidade(row["quantidade"], row["unidade"], permitir_zero=(op == "definir-minimo"))
                val_raw = (row.get("validade") or "").strip()
                if val_raw and op != "entrada":
                    raise ErroUso(f"validade só é permitida em entrada (linha {idx})")
                ops.append({"operacao": op, "item": normalizar_nome(row["item"]), "quantidade": qtd, "unidade": base, "validade": validar_data(val_raw) if val_raw else None})
    except ErroUso:
        raise
    except (OSError, UnicodeError, csv.Error) as exc:
        raise ErroUso(f"Erro ao ler CSV: {exc}") from exc
    return ops
