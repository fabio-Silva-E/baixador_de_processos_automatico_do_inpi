
import fitz
import io
import os
import re
import shutil
import sys
import threading
import tkinter as tk
import unicodedata

from pathlib import Path
from tkinter import filedialog, messagebox, ttk

try:
    import pytesseract
    from PIL import Image
except ImportError:  # leitura dos dados (.txt) é opcional
    pytesseract = None
    Image = None


# =============================================================
# CONFIGURAÇÃO
# =============================================================


PADRAO_PROCESSO = re.compile(
    r"Marca\D{0,4}?(\d{6,})",
    re.IGNORECASE
)
PADRAO_ROTULO_PROCESSO = re.compile(
    r"n[uú]mero\s+do\s+processo\s*:?\s*([0-9][0-9 ./-]{4,40})",
    re.IGNORECASE,
)

ZOOM_OCR = 3

_ocr = None
_ocr_lock = threading.Lock()


def _obter_ocr():
    """Carrega o motor de OCR uma única vez (a primeira carga é lenta)."""
    global _ocr
    with _ocr_lock:
        if _ocr is None:
            from rapidocr_onnxruntime import RapidOCR
            _ocr = RapidOCR()
        return _ocr


def _ocr_pagina(page) -> str:
    """Renderiza a página e devolve o texto lido por OCR."""
    pix = page.get_pixmap(
        matrix=fitz.Matrix(ZOOM_OCR, ZOOM_OCR)
    )
    resultado, _ = _obter_ocr()(pix.tobytes("png"))
    if not resultado:
        return ""
    return " ".join(item[1] for item in resultado)


# =============================================================
# EXTRAIR NÚMERO DO PROCESSO
# =============================================================


PADRAO_NOME_ARQUIVO = re.compile(r"^(\d{6,})(?:_.+)?$")
PADRAO_NUMERO_LONGO_NOME = re.compile(r"(?<!\d)(\d{10,})(?!\d)")


def extrair_numero_processo(pdf_path: Path) -> str | None:
    try:

        with fitz.open(pdf_path) as doc:

            for idx, page in enumerate(doc):

                texto = page.get_text()


                match_rotulo = PADRAO_ROTULO_PROCESSO.search(texto)
                if match_rotulo:
                    numero = re.sub(r"\D", "", match_rotulo.group(1))
                    if len(numero) >= 6:
                        return numero

                match = PADRAO_PROCESSO.search(texto)

                if match:
                    return match.group(1)

                # PDF só de imagem: procura o campo na primeira página por OCR.
                if idx == 0 and not texto.strip():

                    texto_ocr = _ocr_pagina(page)
                    match_rotulo = PADRAO_ROTULO_PROCESSO.search(texto_ocr)
                    if match_rotulo:
                        numero = re.sub(r"\D", "", match_rotulo.group(1))
                        if len(numero) >= 6:
                            return numero

                    match = PADRAO_PROCESSO.search(texto_ocr)

                    if match:
                        return match.group(1)

    except Exception as e:

        print(
            f"Erro ao ler {pdf_path.name}: {e}"
        )


    match_nome_longo = PADRAO_NUMERO_LONGO_NOME.search(pdf_path.stem)
    if match_nome_longo:
        return match_nome_longo.group(1)

    match_nome = PADRAO_NOME_ARQUIVO.match(pdf_path.stem)
    if match_nome:
        return match_nome.group(1)

    return None


# =============================================================
# DADOS DO PROCESSO (.txt ao lado de cada PDF)
# =============================================================


def _caminhos_tesseract():
    bases = [Path(__file__).resolve().parent]
    if getattr(sys, "frozen", False):
        bases.insert(0, Path(sys.executable).parent)
        if hasattr(sys, "_MEIPASS"):
            bases.insert(1, Path(sys._MEIPASS))
    caminhos = [b / "tesseract" / "tesseract.exe" for b in bases]
    caminhos += [
        Path(r"C:\Program Files\Tesseract-OCR\tesseract.exe"),
        Path(r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe"),
    ]
    return caminhos


ZOOM_DADOS = 3

PADRAO_DOCUMENTO = re.compile(
    r"\d{3}\.\d{3}\.\d{3}-\d{2}|\d{2}\.\d{3}\.\d{3}/\d{4}-\d{2}"
)

_tesseract_lang = None
_avisou_sem_tesseract = False

def _norm(texto):
    texto = unicodedata.normalize("NFD", str(texto or ""))
    texto = "".join(c for c in texto if not unicodedata.combining(c))
    return texto.lower().strip(" :.,;|")


def tesseract_disponivel():
    """Configura e testa o Tesseract; devolve o idioma a usar ou None."""
    global _tesseract_lang
    if _tesseract_lang is not None:
        return _tesseract_lang or None
    _tesseract_lang = ""
    if pytesseract is None:
        return None
    for caminho in _caminhos_tesseract():
        if caminho.exists():
            pytesseract.pytesseract.tesseract_cmd = str(caminho)
            tessdata = caminho.parent / "tessdata"
            if tessdata.exists():
                os.environ["TESSDATA_PREFIX"] = str(tessdata)
            break
    try:
        idiomas = pytesseract.get_languages()
    except Exception:
        return None
    _tesseract_lang = "por+eng" if "por" in idiomas else "eng"
    return _tesseract_lang


def _palavras_da_pagina(page):
    """OCR da página inteira, com a posição de cada palavra."""
    lang = tesseract_disponivel()
    pix = page.get_pixmap(matrix=fitz.Matrix(ZOOM_DADOS, ZOOM_DADOS))
    img = Image.open(io.BytesIO(pix.tobytes("png")))
    dados = pytesseract.image_to_data(
        img, lang=lang, config="--psm 11",
        output_type=pytesseract.Output.DICT,
    )
    palavras = []
    for i, txt in enumerate(dados["text"]):
        if not txt.strip():
            continue
        x0, y0 = dados["left"][i], dados["top"][i]
        palavras.append({
            "t": txt.strip(), "n": _norm(txt),
            "x0": x0, "y0": y0,
            "x1": x0 + dados["width"][i], "y1": y0 + dados["height"][i],
        })
    return palavras


def _juntar(palavras):
    """Une palavras em linhas (ordem de leitura) e devolve o texto."""
    if not palavras:
        return ""
    palavras = sorted(palavras, key=lambda p: (p["y0"] + p["y1"]) / 2)
    linhas, atual = [], [palavras[0]]
    for p in palavras[1:]:
        ref = atual[0]
        altura = ref["y1"] - ref["y0"]
        if abs((p["y0"] + p["y1"]) / 2 - (ref["y0"] + ref["y1"]) / 2) < altura * 0.6:
            atual.append(p)
        else:
            linhas.append(atual)
            atual = [p]
    linhas.append(atual)
    return " ".join(
        " ".join(p["t"] for p in sorted(l, key=lambda p: p["x0"]))
        for l in linhas
    )


def _primeira(palavras, nome, y_min=-1, y_max=10**9):
    achadas = [
        p for p in palavras
        if p["n"] == nome and y_min < p["y0"] < y_max
    ]
    return min(achadas, key=lambda p: (p["y0"], p["x0"])) if achadas else None


def _abaixo(palavras, rotulo, x_ini, x_fim, y_fim):
    """Palavras logo abaixo de um rótulo, dentro de uma coluna."""
    return [
        p for p in palavras
        if rotulo["y1"] <= p["y0"] < y_fim and x_ini <= p["x0"] < x_fim
    ]


def _extrair_card_topo(palavras):
    """Elemento nominativo e Titular do quadro do topo da página."""
    elem = _primeira(palavras, "elemento")
    if not elem:
        return "", ""
    altura = elem["y1"] - elem["y0"]
    linha = [
        p for p in palavras
        if abs((p["y0"] + p["y1"]) / 2 - (elem["y0"] + elem["y1"]) / 2) < altura
    ]
    # o OCR pode errar letras do rótulo ("Apresentacgao"), então compara por prefixo
    prefixos = {
        "elemento": "elemento", "apresent": "apresent", "irn": "irn",
        "natureza": "natureza", "titular": "titular",
    }
    rotulos = []
    for p in sorted(linha, key=lambda p: p["x0"]):
        for chave, prefixo in prefixos.items():
            if p["n"].startswith(prefixo):
                rotulos.append(dict(p, n=chave))
                break
    parada = [
        p["y0"] for p in palavras
        if p["y0"] > elem["y1"]
        and p["n"] in ("apostila", "expandir", "classificacao", "recolher")
    ]
    y_fim = min(parada) if parada else elem["y1"] + altura * 6
    tol = altura * 0.8

    def coluna(nome):
        for i, r in enumerate(rotulos):
            if r["n"] == nome:
                fim = rotulos[i + 1]["x0"] - tol if i + 1 < len(rotulos) else 10**9
                return _juntar(_abaixo(palavras, r, r["x0"] - tol, fim, y_fim))
        return ""

    return coluna("elemento"), coluna("titular")


def _achar_documento(texto):
    """Procura um CPF/CNPJ no texto, tolerando erros comuns do OCR (vírgula no
    lugar de ponto, traço longo, O no lugar de 0, espaços no meio)."""
    texto = texto.replace(" ", "").replace(",", ".")
    texto = texto.replace("–", "-").replace("—", "-")
    for variante in (texto, texto.translate(str.maketrans("OoIl", "0011"))):
        m = PADRAO_DOCUMENTO.search(variante)
        if m:
            return m.group(0)
    return ""


def _extrair_titulares(palavras):
    """[(titular, cpf/cnpj)] da seção Titulares e Representante Legal."""
    cab = next(
        (p for p in sorted(palavras, key=lambda p: (p["y0"], p["x0"]))
         if p["n"].startswith("titulares")),
        None,
    )
    if not cab:
        return []
    fim_secao = min(
        [p["y0"] for p in palavras
         if p["y0"] > cab["y1"]
         and p["n"].startswith(("prioridade", "datas", "publica"))]
        or [10**9]
    )
    secao = [p for p in palavras if cab["y1"] <= p["y0"] < fim_secao]
    procurador = next(
        (p for p in sorted(secao, key=lambda p: (p["y0"], p["x0"]))
         if p["n"].startswith("procurador")),
        None,
    )
    x_max = procurador["x0"] if procurador else 10**9
    rotulos = sorted(
        [p for p in secao if p["n"] == "titular" and p["x0"] < x_max],
        key=lambda p: p["y0"],
    )
    resultado = []
    for i, tit in enumerate(rotulos):
        altura = tit["y1"] - tit["y0"]
        tol = altura * 0.8
        limite = rotulos[i + 1]["y0"] if i + 1 < len(rotulos) else fim_secao
        nat = _primeira(secao, "natureza", tit["y1"], limite)
        y_nome = nat["y0"] if nat else tit["y1"] + altura * 3
        nome = _juntar(_abaixo(secao, tit, tit["x0"] - tol, x_max - tol, y_nome))

        # bloco do titular (sem a coluna do Procurador)
        bloco = [
            p for p in secao
            if tit["y1"] <= p["y0"] < limite and p["x0"] < x_max - tol
        ]

        # 1) pelo rótulo "CPF / CNPJ" (aceita "CPF/CNPJ" junto ou com erro de OCR)
        doc = ""
        cpf = next(
            (p for p in sorted(bloco, key=lambda p: (p["y0"], p["x0"]))
             if "cpf" in p["n"] or "cnpj" in p["n"]),
            None,
        )
        if cpf:
            doc = _achar_documento(
                _juntar(_abaixo(bloco, cpf, cpf["x0"] - tol, 10**9,
                                cpf["y1"] + altura * 4))
            )

        # 2) sem rótulo legível: procura o padrão em todo o bloco do titular
        if not doc:
            doc = _achar_documento(_juntar(bloco))

        resultado.append((nome, doc))

    if not rotulos:
        # rótulo "Titular" ilegível: ainda tenta achar o documento na seção
        doc = _achar_documento(
            _juntar([p for p in secao if p["x0"] < x_max])
        )
        if doc:
            resultado.append(("", doc))
    return resultado


def extrair_dados_pdf(pdf_path: Path) -> dict:
    """Lê por OCR (1ª página): elemento nominativo, titular(es) e CPF/CNPJ."""
    with fitz.open(pdf_path) as doc:
        palavras = _palavras_da_pagina(doc[0])
    elemento, titular_topo = _extrair_card_topo(palavras)
    titulares = _extrair_titulares(palavras)
    if titulares and not titulares[0][0] and titular_topo:
        titulares[0] = (titular_topo, titulares[0][1])
    if not titulares and titular_topo:
        titulares = [(titular_topo, "")]
    return {"elemento": elemento, "titulares": titulares}


def _ler_txt_dados(caminho: Path) -> dict | None:
    """Lê um .txt já gerado e devolve {"elemento", "titulares": [(nome, doc)]},
    ou None se não existir/não puder ser lido."""
    if not caminho.exists():
        return None

    try:
        linhas = caminho.read_text(encoding="utf-8").splitlines()
    except Exception:
        return None

    elemento = ""
    nomes, docs = {}, {}

    for linha in linhas:

        chave, _, valor = linha.partition(":")
        chave = chave.strip()
        valor = valor.strip()

        if chave == "Elemento nominativo":
            elemento = valor
            continue

        m = re.fullmatch(r"(Titular|CPF / CNPJ)(?: (\d+))?", chave)

        if m:
            indice = int(m.group(2) or 1)
            (nomes if m.group(1) == "Titular" else docs)[indice] = valor

    indices = sorted(set(nomes) | set(docs))

    return {
        "elemento": elemento,
        "titulares": [
            (nomes.get(i, ""), docs.get(i, "")) for i in indices
        ],
    }


def _dados_completos(dados: dict | None) -> bool:
    """True se elemento nominativo e, para cada titular, nome e CPF/CNPJ
    estiverem preenchidos."""
    return bool(
        dados
        and dados["elemento"]
        and dados["titulares"]
        and all(nome and doc for nome, doc in dados["titulares"])
    )


def _mesclar_dados(antigo: dict | None, novo: dict) -> dict:
    """Mantém o que já estava preenchido no .txt e completa só o que faltava
    com os dados lidos agora (titulares casados pela ordem)."""
    if not antigo:
        return novo

    titulares = []

    for i in range(max(len(antigo["titulares"]), len(novo["titulares"]))):

        nome_a, doc_a = (
            antigo["titulares"][i] if i < len(antigo["titulares"]) else ("", "")
        )
        nome_n, doc_n = (
            novo["titulares"][i] if i < len(novo["titulares"]) else ("", "")
        )

        titulares.append((nome_a or nome_n, doc_a or doc_n))

    return {
        "elemento": antigo["elemento"] or novo["elemento"],
        "titulares": titulares,
    }


def gerar_txt_dados(pdf_path: Path, callback_log=None):
    """Cria <numero>.txt ao lado do PDF com Elemento nominativo, Titular e
    CPF / CNPJ.

    Usa Tesseract para ler os dados complementares do PDF. Se o .txt já existir e estiver completo, o PDF é pulado (sem OCR). Se
    estiver incompleto, o PDF é lido de novo e só os campos que faltavam são
    preenchidos; o que já estava preenchido é mantido."""
    global _avisou_sem_tesseract
    destino = pdf_path.with_suffix(".txt")

    existente = _ler_txt_dados(destino)

    if _dados_completos(existente):
        if callback_log:
            callback_log(f"⏭ {destino.name} já está completo, pulando")
        return

    if not tesseract_disponivel():
        if callback_log and not _avisou_sem_tesseract:
            callback_log(
                "⚠ Tesseract não encontrado: os .txt não serão gerados "
                "(veja pytesseract/Tesseract no README do script)."
            )
        _avisou_sem_tesseract = True
        return

    try:
        dados = _mesclar_dados(existente, extrair_dados_pdf(pdf_path))

        titulares = dados["titulares"] or [("", "")]

        linhas = [f"Elemento nominativo: {dados['elemento']}"]

        for i, (nome, doc) in enumerate(titulares, start=1):
            sufixo = f" {i}" if len(titulares) > 1 else ""
            linhas.append(f"Titular{sufixo}: {nome}")
            linhas.append(f"CPF / CNPJ{sufixo}: {doc}")

        destino.write_text(
            "\n".join(linhas) + "\n",
            encoding="utf-8"
        )

        faltou = not _dados_completos(dados)

        if callback_log:
            callback_log(
                f"{'⚠ Dados incompletos' if faltou else '📄 Dados salvos'}: "
                f"{destino.name}"
            )

    except Exception as e:

        if callback_log:
            callback_log(
                f"❌ Erro ao gerar {destino.name}: {e}"
            )


def _mover_txt(pdf_origem: Path, pdf_destino: Path, numero=None, callback_log=None):
    """Leva junto o .txt de dados que já está ao lado do PDF original.

    Procura <nome do pdf>.txt e, se não houver, <numero>.txt na mesma pasta.
    Se o destino já tiver um .txt completo, mantém o do destino e descarta o
    da origem; caso contrário o da origem passa a ser o .txt do destino."""
    candidatos = [pdf_origem.with_suffix(".txt")]

    if numero:
        candidatos.append(pdf_origem.parent / f"{numero}.txt")

    txt_origem = next((c for c in candidatos if c.exists()), None)

    if txt_origem is None:
        return

    txt_destino = pdf_destino.with_suffix(".txt")

    try:

        if txt_origem.resolve() == txt_destino.resolve():
            return

        if txt_destino.exists():

            destino_ok = _dados_completos(_ler_txt_dados(txt_destino))
            origem_ok = _dados_completos(_ler_txt_dados(txt_origem))

            if destino_ok or not origem_ok:
                txt_origem.unlink()
                return

        txt_origem.replace(txt_destino)

        if callback_log:
            callback_log(f"📄 {txt_destino.name} movido junto com o PDF")

    except Exception as e:

        if callback_log:
            callback_log(
                f"❌ Erro ao mover {txt_origem.name}: {e}"
            )


# =============================================================
# GERAR NOME DISPONÍVEL
# =============================================================

def gerar_nome_disponivel(destino: Path) -> Path:

    if not destino.exists():
        return destino

    contador = 1

    while True:

        novo_destino = (
            destino.parent
            / f"{destino.stem}_{contador}{destino.suffix}"
        )

        if not novo_destino.exists():
            return novo_destino

        contador += 1


def substituir_processos_concluidos(processos, pasta_destino, callback_log=None):
    """Acrescenta processos novos sem remover os que já estão registrados."""
    caminho = Path(pasta_destino) / "processos_concluidos.txt"
    caminho.parent.mkdir(parents=True, exist_ok=True)

    conteudo_existente = caminho.read_text(encoding="utf-8") if caminho.exists() else ""
    registrados = {
        linha.strip()
        for linha in conteudo_existente.splitlines()
        if linha.strip()
    }

    novos = []
    for processo in processos:
        numero = str(processo).strip()
        if numero and numero not in registrados:
            novos.append(numero)
            registrados.add(numero)

    if novos:
        with caminho.open("a", encoding="utf-8", newline="") as arquivo:
            if conteudo_existente and not conteudo_existente.endswith(("\n", "\r")):
                arquivo.write("\n")
            arquivo.write("\n".join(novos) + "\n")

    if callback_log:
        callback_log(
            f"📋 {len(novos)} processo(s) acrescentado(s) a {caminho.name}; "
            f"{len(registrados)} processo(s) registrados no total."
        )


def recriar_processos_concluidos_raiz(processos, callback_log=None):
    """Recria a lista da raiz do projeto com os processos desta execução."""
    workspace = os.environ.get("INPI_PROCESS_WORKSPACE")
    pasta_projeto = Path(workspace) if workspace else (
        Path(sys.executable).resolve().parent
        if getattr(sys, "frozen", False)
        else Path(__file__).resolve().parent.parent
    )
    caminho = pasta_projeto / "processos_concluidos.txt"
    lista = list(dict.fromkeys(str(numero).strip() for numero in processos if str(numero).strip()))
    conteudo = "\n".join(lista)
    if conteudo:
        conteudo += "\n"
    caminho.write_text(conteudo, encoding="utf-8")
    if callback_log:
        callback_log(
            f"📋 {caminho.name} da raiz recriado com {len(lista)} processo(s)."
        )


# =============================================================
# PROCESSAR PDFs
# =============================================================

def renomear_pdfs(
    pasta_entrada: Path,
    pasta_saida: Path,
    callback_progresso=None,
    callback_log=None,
    pasta_lista=None,
    mover_pdfs=True,
):

    pasta_entrada = Path(pasta_entrada)
    pasta_saida = Path(pasta_saida)
    pasta_lista = Path(pasta_lista) if pasta_lista else None

    if mover_pdfs:
        pasta_saida.mkdir(parents=True, exist_ok=True)

    # =========================================================
    # ENCONTRAR TODOS OS PDFs
    # =========================================================

    pdfs = [
        pdf
        for pdf in pasta_entrada.rglob("*")
        if pdf.is_file()
        and pdf.suffix.lower() == ".pdf"
        and not (
            mover_pdfs
            and pasta_saida.resolve() != pasta_entrada.resolve()
            and pasta_saida.resolve() in pdf.resolve().parents
        )
    ]

    total = len(pdfs)

    if total == 0:

        if callback_log:
            callback_log(
                "Nenhum PDF encontrado."
            )

        try:
            recriar_processos_concluidos_raiz([], callback_log)
            if pasta_lista is not None:
                substituir_processos_concluidos([], pasta_lista, callback_log)
        except Exception as e:
            if callback_log:
                callback_log(f"❌ Erro ao atualizar processos_concluidos.txt: {e}")

        return

    if callback_log:

        callback_log(
            f"Encontrados {total} PDF(s)."
        )

    # =========================================================
    # PROCESSAR
    # =========================================================

    processos_checados = []

    for idx, pdf in enumerate(pdfs, start=1):

        numero = extrair_numero_processo(pdf)
        if numero:
            processos_checados.append(numero)

        # -----------------------------------------------------
        # PDF COM NÚMERO DE PROCESSO
        # -----------------------------------------------------

        if numero:

            pasta_pdf_destino = pasta_saida if mover_pdfs else pdf.parent
            destino = pasta_pdf_destino / f"{numero}.pdf"

            # -------------------------------------------------
            # DUPLICADO
            # -------------------------------------------------

            if (
                destino.exists()
                and pdf.resolve() != destino.resolve()
            ):

                try:

                    pdf.unlink()

                    _mover_txt(pdf, destino, numero, callback_log)

                    if callback_log:
                        callback_log(
                            f"🗑 Duplicado removido: "
                            f"{pdf.name}"
                        )

                except Exception as e:

                    if callback_log:
                        callback_log(
                            f"❌ Erro ao remover "
                            f"{pdf.name}: {e}"
                        )

            # -------------------------------------------------
            # JÁ ESTÁ CORRETO
            # -------------------------------------------------

            elif pdf.resolve() == destino.resolve():

                if callback_log:
                    callback_log(
                        f"✓ Já está correto: "
                        f"{destino.name}"
                    )

            # -------------------------------------------------
            # MOVER E RENOMEAR
            # -------------------------------------------------

            else:

                try:

                    shutil.move(
                        str(pdf),
                        str(destino)
                    )

                    # leva o .txt que já veio na pasta do worker
                    _mover_txt(pdf, destino, numero, callback_log)

                    if callback_log:
                        callback_log(
                            f"✓ {pdf.name} → "
                            f"{destino.name}"
                        )

                except Exception as e:

                    if callback_log:
                        callback_log(
                            f"❌ Erro ao mover "
                            f"{pdf.name}: {e}"
                        )

        # -----------------------------------------------------
        # PDF SEM NÚMERO
        # -----------------------------------------------------

        else:

            if not mover_pdfs:
                if callback_log:
                    callback_log(f"✓ Sem número, mantido no local: {pdf.name}")
                if callback_progresso:
                    callback_progresso(idx, total, pdf.name)
                continue

            # Se já estiver na raiz
            if (
                pdf.resolve().parent
                == pasta_saida.resolve()
            ):

                if callback_log:
                    callback_log(
                        f"✓ Já está na raiz: "
                        f"{pdf.name}"
                    )

            else:

                destino = gerar_nome_disponivel(
                    pasta_saida / pdf.name
                )

                try:

                    shutil.move(
                        str(pdf),
                        str(destino)
                    )

                    _mover_txt(pdf, destino, None, callback_log)

                    if callback_log:
                        callback_log(
                            f"✓ Sem número: "
                            f"{pdf.name}"
                        )

                except Exception as e:

                    if callback_log:
                        callback_log(
                            f"❌ Erro ao mover "
                            f"{pdf.name}: {e}"
                        )

        # -----------------------------------------------------
        # ATUALIZAR PROGRESSO
        # -----------------------------------------------------

        if callback_progresso:

            callback_progresso(
                idx,
                total,
                pdf.name
            )

    try:
        recriar_processos_concluidos_raiz(processos_checados, callback_log)
    except Exception as e:
        if callback_log:
            callback_log(f"❌ Erro ao recriar processos_concluidos.txt da raiz: {e}")

    if pasta_lista is not None:
        try:
            substituir_processos_concluidos(
                processos_checados,
                pasta_lista,
                callback_log,
            )
        except Exception as e:
            if callback_log:
                callback_log(f"❌ Erro ao atualizar processos_concluidos.txt: {e}")


# =============================================================
# INTERFACE
# =============================================================

class Aplicacao(tk.Tk):

    def __init__(self):

        super().__init__()

        self.title(
            "Organizador de PDFs"
        )

        self.geometry("750x590")

        self.resizable(
            True,
            True
        )

        workspace = os.environ.get("INPI_PROCESS_WORKSPACE")
        self.pasta_selecionada = Path(workspace) / "pdfs" if workspace else None
        self.pasta_destino = None

        self.processando = False

        self.criar_interface()
        if self.pasta_selecionada:
            self.label_pasta.config(text=str(self.pasta_selecionada))


    # =========================================================
    # CRIAR INTERFACE
    # =========================================================

    def criar_interface(self):

        # -----------------------------------------------------
        # TÍTULO
        # -----------------------------------------------------

        titulo = tk.Label(
            self,
            text="Organizador de PDFs",
            font=("Segoe UI", 20, "bold")
        )

        titulo.pack(
            pady=(20, 10)
        )

        # -----------------------------------------------------
        # DESCRIÇÃO
        # -----------------------------------------------------

        descricao = tk.Label(
            self,
            text=(
                "Consolida os PDFs das subpastas, "
                "renomeia pelos números de processo "
                "e elimina duplicados."
            ),
            font=("Segoe UI", 10)
        )

        descricao.pack(
            pady=(0, 15)
        )

        # -----------------------------------------------------
        # SELEÇÃO DA PASTA
        # -----------------------------------------------------

        frame_pasta = tk.Frame(
            self
        )

        frame_pasta.pack(
            fill="x",
            padx=25
        )

        self.label_pasta = tk.Label(
            frame_pasta,
            text="Nenhuma pasta selecionada",
            anchor="w",
            relief="sunken",
            padx=8
        )

        self.label_pasta.pack(
            side="left",
            fill="x",
            expand=True,
            ipady=6
        )

        self.botao_selecionar = tk.Button(
            frame_pasta,
            text="Selecionar pasta",
            command=self.selecionar_pasta,
            width=18
        )

        self.botao_selecionar.pack(
            side="right",
            padx=(10, 0)
        )

        frame_destino = tk.Frame(self)
        frame_destino.pack(fill="x", padx=25, pady=(10, 0))

        self.label_destino = tk.Label(
            frame_destino,
            text="Sem destino separado: PDFs das subpastas vão para a raiz selecionada",
            anchor="w",
            relief="sunken",
            padx=8,
        )
        self.label_destino.pack(side="left", fill="x", expand=True, ipady=6)

        self.botao_destino = tk.Button(
            frame_destino,
            text="Mover para pasta...",
            command=self.selecionar_destino,
            width=18,
        )
        self.botao_destino.pack(side="right", padx=(10, 0))

        # -----------------------------------------------------
        # STATUS
        # -----------------------------------------------------

        self.label_status = tk.Label(
            self,
            text="Aguardando...",
            font=("Segoe UI", 10)
        )

        self.label_status.pack(
            pady=(25, 5)
        )

        # -----------------------------------------------------
        # PROGRESSO
        # -----------------------------------------------------

        self.barra_progresso = ttk.Progressbar(
            self,
            orient="horizontal",
            mode="determinate"
        )

        self.barra_progresso.pack(
            fill="x",
            padx=25,
            pady=5
        )

        self.label_porcentagem = tk.Label(
            self,
            text="0%",
            font=("Segoe UI", 11, "bold")
        )

        self.label_porcentagem.pack(
            pady=(2, 0)
        )

        # -----------------------------------------------------
        # LOG
        # -----------------------------------------------------

        frame_log = tk.Frame(
            self
        )

        frame_log.pack(
            fill="both",
            expand=True,
            padx=25,
            pady=15
        )

        self.log = tk.Text(
            frame_log,
            height=12,
            state="disabled",
            wrap="word"
        )

        self.log.pack(
            side="left",
            fill="both",
            expand=True
        )

        scrollbar = ttk.Scrollbar(
            frame_log,
            orient="vertical",
            command=self.log.yview
        )

        scrollbar.pack(
            side="right",
            fill="y"
        )

        self.log.configure(
            yscrollcommand=scrollbar.set
        )

        # -----------------------------------------------------
        # BOTÕES
        # -----------------------------------------------------

        frame_botoes = tk.Frame(
            self
        )

        frame_botoes.pack(
            pady=(0, 20)
        )

        self.botao_iniciar = tk.Button(
            frame_botoes,
            text="▶ Iniciar processamento",
            command=self.iniciar,
            width=25,
            height=2
        )

        self.botao_iniciar.pack(
            side="left",
            padx=5
        )

        self.botao_fechar = tk.Button(
            frame_botoes,
            text="Fechar",
            command=self.destroy,
            width=15,
            height=2
        )

        self.botao_fechar.pack(
            side="left",
            padx=5
        )


    # =========================================================
    # SELECIONAR PASTA
    # =========================================================

    def selecionar_pasta(self):

        pasta = filedialog.askdirectory(
            title="Selecione a pasta pdfs"
        )

        if not pasta:
            return

        self.pasta_selecionada = Path(pasta)

        self.label_pasta.config(
            text=str(self.pasta_selecionada)
        )

        self.log_mensagem(
            f"Pasta selecionada: "
            f"{self.pasta_selecionada}"
        )

    def selecionar_destino(self):
        pasta = filedialog.askdirectory(
            title="Selecione a pasta de destino dos PDFs"
        )
        if not pasta:
            return

        self.pasta_destino = Path(pasta)
        self.label_destino.config(
            text=(
                f"PDFs em: {self.pasta_destino / 'pdfs'} | "
                f"Lista em: {self.pasta_destino}"
            )
        )
        self.log_mensagem(f"Pasta de destino selecionada: {self.pasta_destino}")


    # =========================================================
    # INICIAR
    # =========================================================

    def iniciar(self):

        if self.processando:
            return

        if not self.pasta_selecionada:

            messagebox.showwarning(
                "Atenção",
                "Selecione primeiro a pasta pdfs."
            )

            return

        # -----------------------------------------------------
        # CONFIRMAÇÃO
        # -----------------------------------------------------

        if self.pasta_destino:
            instrucao_pdfs = (
                "Os PDFs serão renomeados e movidos para:\n"
                f"{self.pasta_destino / 'pdfs'}"
            )
            pasta_lista = self.pasta_destino
            instrucao_lista = (
                f"A lista processos_concluidos.txt será criada ou atualizada "
                f"em {pasta_lista}."
            )
        else:
            instrucao_pdfs = (
                "Os PDFs das subpastas serão renomeados e movidos para a raiz "
                f"da pasta selecionada:\n{self.pasta_selecionada}"
            )
            pasta_lista = None
            instrucao_lista = (
                "processos_concluidos.txt não será copiado sem selecionar "
                "uma pasta de destino."
            )

        resposta = messagebox.askyesno(
            "Confirmar",
            (
                f"{instrucao_pdfs}\n\n"
                "PDFs duplicados pelo número do "
                "processo serão removidos.\n\n"
                f"{instrucao_lista}\n\n"
                "Deseja continuar?"
            )
        )

        if not resposta:
            return

        self.processando = True

        self.botao_iniciar.config(
            state="disabled"
        )

        self.botao_selecionar.config(
            state="disabled"
        )
        self.botao_destino.config(state="disabled")

        self.barra_progresso["value"] = 0

        self.label_porcentagem.config(
            text="0%"
        )

        self.label_status.config(
            text="Iniciando..."
        )

        # -----------------------------------------------------
        # THREAD
        # -----------------------------------------------------

        thread = threading.Thread(
            target=self.executar,
            daemon=True
        )

        thread.start()


    # =========================================================
    # EXECUTAR PROCESSAMENTO
    # =========================================================

    def executar(self):

        try:

            renomear_pdfs(
                pasta_entrada=self.pasta_selecionada,
                pasta_saida=(
                    self.pasta_destino / "pdfs"
                    if self.pasta_destino
                    else self.pasta_selecionada
                ),
                callback_progresso=self.atualizar_progresso,
                callback_log=self.log_mensagem,
                pasta_lista=self.pasta_destino,
                mover_pdfs=True,
            )

            self.after(
                0,
                self.finalizar
            )

        except Exception as e:

            self.after(
                0,
                lambda: self.erro(str(e))
            )


    # =========================================================
    # ATUALIZAR PROGRESSO
    # =========================================================

    def atualizar_progresso(
        self,
        atual,
        total,
        nome
    ):

        porcentagem = (
            atual / total
        ) * 100

        self.after(
            0,
            self._atualizar_progresso_ui,
            atual,
            total,
            nome,
            porcentagem
        )


    def _atualizar_progresso_ui(
        self,
        atual,
        total,
        nome,
        porcentagem
    ):

        self.barra_progresso["maximum"] = total

        self.barra_progresso["value"] = atual

        self.label_porcentagem.config(
            text=f"{porcentagem:.1f}%"
        )

        self.label_status.config(
            text=(
                f"Processando {atual} de {total}: "
                f"{nome}"
            )
        )


    # =========================================================
    # LOG
    # =========================================================

    def log_mensagem(self, mensagem):

        self.after(
            0,
            self._adicionar_log,
            mensagem
        )


    def _adicionar_log(self, mensagem):

        self.log.config(
            state="normal"
        )

        self.log.insert(
            "end",
            mensagem + "\n"
        )

        self.log.see(
            "end"
        )

        self.log.config(
            state="disabled"
        )


    # =========================================================
    # FINALIZAR
    # =========================================================

    def finalizar(self):

        self.processando = False

        self.botao_iniciar.config(
            state="normal"
        )

        self.botao_selecionar.config(
            state="normal"
        )
        self.botao_destino.config(state="normal")

        self.label_status.config(
            text="Processamento concluído!"
        )

        self.barra_progresso["value"] = (
            self.barra_progresso["maximum"]
        )

        self.label_porcentagem.config(
            text="100%"
        )

        messagebox.showinfo(
            "Concluído",
            "Processamento dos PDFs concluído!"
        )


    # =========================================================
    # ERRO
    # =========================================================

    def erro(self, mensagem):

        self.processando = False

        self.botao_iniciar.config(
            state="normal"
        )

        self.botao_selecionar.config(
            state="normal"
        )
        self.botao_destino.config(state="normal")

        self.label_status.config(
            text="Erro durante o processamento."

        )

        messagebox.showerror(
            "Erro",
            mensagem
        )


# =============================================================
# MAIN
# =============================================================

def main():

    app = Aplicacao()

    app.mainloop()


# =============================================================
# EXECUTAR
# =============================================================

if __name__ == "__main__":
    main()
