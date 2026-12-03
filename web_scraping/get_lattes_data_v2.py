#!/usr/bin/env python3
"""
Versão 2 do get_lattes_data.py: lê os currículos no NOVO site do Lattes
(busca-cv-lattes.cnpq.br), sem o scriptLattes (a pasta web_scraping/scriptLattes foi
removida em 2026-12-01; está no histórico do Git).

Por quê: no fim de novembro de 2026 o CNPq trocou a exibição do Lattes. O link
lattes.cnpq.br/<id> passou a abrir um app novo (busca-cv-lattes.cnpq.br) e o
visualizador antigo (visualizacv.do), de onde o scriptLattes baixava o HTML,
responde "Currículo não encontrado". O scriptLattes parou de funcionar.

Como funciona:
  1. Para cada pesquisador da lista PESQUISADORES (logo abaixo, neste arquivo; antes ficava
     no scriptLattes/interas/teste-02.list, já removido), abre a página do currículo num Chrome
     sem janela (Selenium), como um visitante, e guarda as respostas JSON que a própria
     página recebe da API do CNPq (artigos, orientações, patentes e foto). Nada é pedido
     à API fora da página. As respostas ficam em web_scraping/lattes_v2/cache/<id>.
  2. Converte esses dados para o mesmo formato dos JSON do scriptLattes e usa as funções
     do get_lattes_data.py (v1) para atualizar publicações, alunos, periódicos, patentes,
     fotos, métricas do OpenAlex, relatório e validação. As regras são as mesmas
     (CLAUDE.md, seção 11.1): nunca sobrescreve campo preenchido, não inclui duplicata
     e não inventa dados.
  3. Grava a data da execução em content/site.json (`atualizacao_lattes`), mostrada no
     cartão "Atualizado em" de /publicacoes/ (não grava na simulação nem com --pular-download).

Diferenças em relação ao v1:
  - O site novo corta a lista de autores dos artigos ("FULANO; Zezell, D; et.al").
    Para os artigos NOVOS com a lista cortada e com DOI, os autores completos vêm do
    OpenAlex (mesma fonte das métricas); sem DOI, fica a lista cortada e o relatório avisa.
  - Patentes: o site novo só dá uma data ("dataRegistro"); ela é tratada como data de
    depósito nas patentes e como data de registro em programas de computador e marcas.
  - Orientações: o site novo dá um ano só, usado como início (em andamento) ou
    conclusão (concluída). Como o scriptLattes, só entram as do período do membro
    (campos `desde` e `ate` de PESQUISADORES).
  - Fotos: o site novo só dá miniaturas (~170 px de altura). O v2 só inclui foto para
    quem não tem nenhuma; não troca as existentes.
  - O servidor do CNPq não devolve todas as produções listadas em "sequencias" (na
    Denise, 41 de 1004 nunca vêm); os artigos de 2020 em diante conferiram com o site.

Precisa do Selenium (web_scraping/requirements.txt) e do Google Chrome. Se o Python em uso
não tiver o Selenium, o script se reinicia sozinho com o Python de web_scraping/.venv.
Para criar esse venv:
  python3 -m venv web_scraping/.venv
  web_scraping/.venv/bin/pip install -r web_scraping/requirements.txt

Uso (a partir da raiz do projeto ou de qualquer pasta):
  python3 web_scraping/get_lattes_data_v2.py                  # baixa tudo e atualiza o site
  python3 web_scraping/get_lattes_data_v2.py --simular        # só mostra o que mudaria
  python3 web_scraping/get_lattes_data_v2.py --usar-cache     # reaproveita o que já foi baixado
  python3 web_scraping/get_lattes_data_v2.py --pular-download # só usa o cache, sem abrir o Chrome
  python3 web_scraping/get_lattes_data_v2.py --ids 3524890504250775 5165041200948847  # só esses
  python3 web_scraping/get_lattes_data_v2.py --desde 2023     # artigos e patentes a partir de 2023
  python3 web_scraping/get_lattes_data_v2.py --mostrar-chrome # abre o Chrome com janela (depuração)
  python3 web_scraping/get_lattes_data_v2.py --pausa 10       # 10 s entre currículos (padrão: 30 s)

Tempo: cada currículo leva ~15 s, mais a pausa (30 s por padrão, para não ser bloqueado
pelo CNPq). Com os 30 pesquisadores, ~25 min.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
VENV = RAIZ / "web_scraping" / ".venv"
VENV_PYTHON = VENV / "bin" / "python"

try:
    import selenium  # noqa: F401
except ImportError:
    # sys.prefix diz em que venv estamos (o executável do venv é só um link para o do sistema).
    if VENV_PYTHON.exists() and Path(sys.prefix).resolve() != VENV.resolve():
        os.execv(str(VENV_PYTHON), [str(VENV_PYTHON), __file__, *sys.argv[1:]])
    sys.exit("O Selenium não está instalado. Rode:\n"
             "  python3 -m venv web_scraping/.venv && "
             "web_scraping/.venv/bin/pip install -r web_scraping/requirements.txt")

import argparse
import base64
import html as _html
import json
import re
import subprocess
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
import get_lattes_data as v1  # noqa: E402

# ---------------------------------------------------------------------------
# Pesquisadores lidos no Lattes (antes no scriptLattes/interas/teste-02.list, já removido)
# ---------------------------------------------------------------------------
# Para incluir ou tirar alguém, edite esta lista.
#   id      : ID Lattes de 16 dígitos (o do link lattes.cnpq.br/<id>)
#   nome    : como está no Lattes (usado para achar a pessoa em pessoas.json se o ID não bater)
#   desde   : primeiro ano do período no INTERAS; até: último ano (None = até hoje).
#             Só entram as orientações desse período (artigos e patentes usam --desde).
#   rotulo  : grupo dentro do INTERAS (só informativo)
# Das configurações do .config, nenhuma se aplica ao v2: elas controlavam o relatório
# HTML e o grafo do próprio scriptLattes, e o período global (itens_desde/ate_o_ano)
# estava vazio.

PESQUISADORES = [
    # Coordenação
    {"id": "3524890504250775", "nome": "Denise Maria Zezell", "desde": 2020, "ate": None, "rotulo": "Coordenação"},
    {"id": "5165041200948847", "nome": "Emiliano Horacio Medei", "desde": 2020, "ate": None, "rotulo": "Coordenação"},
    # Comitê Gestor
    {"id": "3897283209013869", "nome": "Divanizia do Nascimento Souza", "desde": 2020, "ate": None, "rotulo": "Comitê Gestor"},
    {"id": "6880602655569729", "nome": "Herculano da Silva Martinho", "desde": 2020, "ate": None, "rotulo": "Comitê Gestor"},
    {"id": "4947891787244417", "nome": "Maria Elisa Chuery Martins Rostelato", "desde": 2020, "ate": None, "rotulo": "Comitê Gestor"},
    {"id": "7755548478382164", "nome": "Wagner de Rossi", "desde": 2020, "ate": None, "rotulo": "Comitê Gestor"},
    # Pesquisador
    {"id": "7935699829401769", "nome": "Anderson Zanardi de Freitas", "desde": 2020, "ate": None, "rotulo": "Pesquisador"},
    {"id": "4079771121219968", "nome": "Carlos Alberto Zeituni", "desde": 2020, "ate": None, "rotulo": "Pesquisador"},
    {"id": "7801475936103703", "nome": "Daniel Perez Vieira", "desde": 2020, "ate": None, "rotulo": "Pesquisador"},
    {"id": "2559423762888504", "nome": "Eduardo Landulfo", "desde": 2020, "ate": None, "rotulo": "Pesquisador"},
    {"id": "2599156909197631", "nome": "Emerson Soares Bernardes", "desde": 2020, "ate": None, "rotulo": "Pesquisador"},
    {"id": "2483797682443241", "nome": "Ilka Tiemy Kato", "desde": 2020, "ate": None, "rotulo": "Pesquisador"},
    {"id": "8831381008404112", "nome": "João Loures Salinet Júnior", "desde": 2020, "ate": None, "rotulo": "Pesquisador"},
    {"id": "8692701863699394", "nome": "Luciane Hiramatsu Azevedo", "desde": 2020, "ate": None, "rotulo": "Pesquisador"},
    {"id": "5669726117269568", "nome": "Luis Felipe das Chagas e Silva de Carvalho", "desde": 2020, "ate": None, "rotulo": "Pesquisador"},
    {"id": "5900133044656035", "nome": "Marcus Paulo Raele", "desde": 2020, "ate": None, "rotulo": "Pesquisador"},
    {"id": "4882949829423994", "nome": "Mario Olimpio de Menezes", "desde": 2020, "ate": None, "rotulo": "Pesquisador"},
    {"id": "4996734160632011", "nome": "Martha Simões Ribeiro", "desde": 2020, "ate": None, "rotulo": "Pesquisador"},
    {"id": "6978139851803226", "nome": "Moisés Oliveira dos Santos", "desde": 2020, "ate": None, "rotulo": "Pesquisador"},
    {"id": "8623798867256227", "nome": "Niklaus Ursus Wetter", "desde": 2020, "ate": None, "rotulo": "Pesquisador"},
    {"id": "4497027431723360", "nome": "Orlando Rodrigues Junior", "desde": 2020, "ate": None, "rotulo": "Pesquisador"},
    # Líder de Laboratório
    {"id": "2149564760914561", "nome": "Adamo Ferreira Gomes do Monte", "desde": 2020, "ate": None, "rotulo": "Líder de Laboratório"},
    {"id": "2532263149202256", "nome": "Ana Cecília Corrêa Aranha", "desde": 2020, "ate": None, "rotulo": "Líder de Laboratório"},
    {"id": "1716496767364751", "nome": "Elvis Joacir De França", "desde": 2020, "ate": None, "rotulo": "Líder de Laboratório"},
    {"id": "8428230811718070", "nome": "Joaquim Cezar Felipe", "desde": 2020, "ate": None, "rotulo": "Líder de Laboratório"},
    {"id": "6671537492263094", "nome": "Leandro Luongo de Matos", "desde": 2020, "ate": None, "rotulo": "Líder de Laboratório"},
    {"id": "0295048765353951", "nome": "Luciano Bachmann", "desde": 2020, "ate": None, "rotulo": "Líder de Laboratório"},
    {"id": "6452778998744794", "nome": "Marcela Sorelli Carneiro Ramos", "desde": 2020, "ate": None, "rotulo": "Líder de Laboratório"},
    {"id": "2372516182094204", "nome": "Patricia Aparecida da Ana", "desde": 2020, "ate": None, "rotulo": "Líder de Laboratório"},
    {"id": "3291751276972553", "nome": "Thiago Martini Pereira", "desde": 2020, "ate": None, "rotulo": "Líder de Laboratório"},
]


def conferir_pesquisadores() -> None:
    ids = [p["id"] for p in PESQUISADORES]
    ruins = [i for i in ids if not re.fullmatch(r"\d{16}", i)]
    repetidos = sorted({i for i in ids if ids.count(i) > 1})
    if ruins or repetidos:
        sys.exit("Erro em PESQUISADORES: "
                 + (f"IDs que não têm 16 dígitos: {', '.join(ruins)}. " if ruins else "")
                 + (f"IDs repetidos: {', '.join(repetidos)}." if repetidos else ""))


PASTA_V2 = RAIZ / "web_scraping" / "lattes_v2"
CACHE = PASTA_V2 / "cache"
URL_CV = "https://busca-cv-lattes.cnpq.br/curriculo/{}"
API = "busca-cv-lattes-api.cnpq.br/busca-textual-api/v1/"

# Tempo máximo esperando a página carregar tudo (segundos).
ESPERA_MAXIMA = 90
# Pausa entre um currículo e outro, e esperas quando o CNPq recusa a conexão (segundos).
# Sem pausa, depois de uns 20 currículos seguidos o CNPq passou a dar ERR_CONNECTION_RESET.
# Padrão de 30 s, pensado para o GitHub Actions (30 currículos ≈ 25 min; era 3 min até 2026-12-02 e 1 min até 2026-12-03); localmente dá
# para encurtar com --pausa (ex.: --pausa 10).
PAUSA_ENTRE_CURRICULOS = 30
ESPERAS_BLOQUEIO = [120, 300, 600]

SUBTIPO_ARTIGO = "Artigos Completos publicados em periódicos"
NIVEIS_V2 = {
    "Iniciação Científica": "iniciacao_cientifica",
    "Dissertação de mestrado": "mestrado",
    "Tese de doutorado": "doutorado",
    "Supervisão de pós-doutorado": "pos_doutorado",
}


# ---------------------------------------------------------------------------
# Utilitários
# ---------------------------------------------------------------------------

def texto(s) -> str:
    """Desfaz o HTML escapado (a API manda '&amp;#64257;', escapado duas vezes)."""
    if s is None:
        return ""
    s = str(s)
    for _ in range(3):
        novo = _html.unescape(s)
        if novo == s:
            break
        s = novo
    return re.sub(r"\s+", " ", s.replace("\xa0", " ")).strip()


def eh_et_al(nome: str) -> bool:
    return bool(re.fullmatch(r"et\.?\s*al\.?", (nome or "").strip(), re.I))


def formata_issn(issn: str | None) -> str | None:
    i = re.sub(r"[^0-9Xx]", "", issn or "").upper()
    return f"{i[:4]}-{i[4:]}" if len(i) == 8 else None


def ano_int(v) -> int | None:
    try:
        return int(str(v)[:4])
    except (TypeError, ValueError):
        return None


# ---------------------------------------------------------------------------
# 1. Baixar (abrir a página no Chrome e guardar as respostas da API)
# ---------------------------------------------------------------------------

def criar_driver(mostrar: bool):
    from selenium import webdriver
    from selenium.webdriver.chrome.service import Service

    op = webdriver.ChromeOptions()
    if not mostrar:
        op.add_argument("--headless=new")
    op.add_argument("--window-size=1400,1000")
    if os.environ.get("CI"):  # GitHub Actions (Linux, sem área de memória compartilhada grande)
        op.add_argument("--no-sandbox")
        op.add_argument("--disable-dev-shm-usage")
    op.set_capability("goog:loggingPrefs", {"performance": "ALL"})
    # O Selenium Manager baixa o chromedriver compatível com o Chrome instalado.
    return webdriver.Chrome(service=Service(), options=op)


def _eventos(driver, pedidos: set, terminados: set, vistos: dict) -> None:
    """Lê o log de rede do Chrome: pedidos feitos à API do CNPq, os que já terminaram
    (com sucesso ou não) e, em `vistos` (requestId -> url), as respostas 200."""
    for e in driver.get_log("performance"):
        m = json.loads(e["message"])["message"]
        metodo, p = m.get("method"), m.get("params", {})
        if metodo == "Network.requestWillBeSent":
            r = p["request"]
            if API in r["url"] and r.get("method") != "OPTIONS":
                pedidos.add(p["requestId"])
        elif metodo == "Network.responseReceived":
            r = p["response"]
            if API in r["url"] and r.get("status") == 200:
                vistos[p["requestId"]] = r["url"]
        elif metodo in ("Network.loadingFinished", "Network.loadingFailed"):
            terminados.add(p["requestId"])


def _corpo(driver, request_id: str) -> tuple[str, bool] | None:
    try:
        c = driver.execute_cdp_cmd("Network.getResponseBody", {"requestId": request_id})
        return c["body"], c.get("base64Encoded", False)
    except Exception:
        return None


def baixar_curriculo(driver, lid: str) -> dict:
    """Abre o currículo e devolve as partes que interessam, já em JSON."""
    driver.get_log("performance")  # descarta o que sobrou da pessoa anterior
    driver.execute_cdp_cmd("Network.enable", {"maxTotalBufferSize": 200_000_000,
                                              "maxResourceBufferSize": 100_000_000})
    driver.get(URL_CV.format(lid))

    pedidos: set = set()
    terminados: set = set()
    vistos: dict = {}
    lidos: set = set()
    dados = {"id_lattes": lid, "producoes": [], "orientacoes": None, "patentes": None,
             "estrutura": None, "foto": None, "sequencias": None}
    inicio = time.time()
    parado = 0  # voltas seguidas sem nenhum pedido novo nem pendente
    dados["incompleto"] = True
    while time.time() - inicio < ESPERA_MAXIMA:
        # Rolar a página faz o app carregar as partes que só vêm quando aparecem na tela.
        driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
        time.sleep(2)
        antes = len(pedidos)
        _eventos(driver, pedidos, terminados, vistos)
        for rid, url in list(vistos.items()):
            if rid in lidos or rid not in terminados:
                continue
            corpo = _corpo(driver, rid)
            lidos.add(rid)
            if corpo is None:
                continue
            conteudo, b64 = corpo
            caminho = url.split(API, 1)[1].split("?", 1)[0]
            if "foto-perfil" in caminho:
                dados["foto"] = conteudo if b64 else base64.b64encode(conteudo.encode("latin-1")).decode()
                continue
            try:
                j = json.loads(conteudo)
            except ValueError:
                continue
            if caminho.endswith("/producao/por-sequencias"):
                dados["producoes"].extend(j)
            elif caminho.endswith("/producao/sequencias"):
                dados["sequencias"] = j.get("seqs")
            elif caminho.endswith("/orientacoes"):
                dados["orientacoes"] = j
            elif caminho.endswith("/patentes"):
                dados["patentes"] = j
            elif caminho.endswith("/estrutura"):
                dados["estrutura"] = j

        pendentes = pedidos - terminados
        parado = parado + 1 if (not pendentes and len(pedidos) == antes) else 0
        # Terminou: currículo carregado e 3 voltas (~6 s) sem pedido novo nem pendente.
        # Obs.: o servidor não devolve todas as "sequencias" (na Denise, 41 de 1004 nunca vêm),
        # então não dá para usar essa lista como critério.
        if dados["estrutura"] is not None and parado >= 3:
            dados["incompleto"] = False
            break
    return dados


def baixar_todos(membros, usar_cache: bool, mostrar: bool, pausa: int = PAUSA_ENTRE_CURRICULOS) -> list[str]:
    """Baixa os currículos que faltam no cache. Devolve a lista de problemas."""
    CACHE.mkdir(parents=True, exist_ok=True)
    problemas = []
    pendentes = [(lid, nome) for lid, nome in membros if not (usar_cache and (CACHE / lid).exists())]
    if not pendentes:
        return problemas
    driver = criar_driver(mostrar)
    try:
        for n, (lid, nome) in enumerate(pendentes, 1):
            if n > 1 and pausa > 0:
                print(f"    pausa de {pausa} s antes do próximo currículo...", flush=True)
                time.sleep(pausa)
            print(f"[{n}/{len(pendentes)}] {nome} ({lid})...", flush=True)
            d, erro = None, None
            for tentativa in range(len(ESPERAS_BLOQUEIO) + 1):
                try:
                    d = baixar_curriculo(driver, lid)
                    break
                except Exception as e:
                    erro = str(e).splitlines()[0]
                    # Muitos acessos seguidos: o CNPq passa a recusar a conexão por um tempo.
                    if tentativa < len(ESPERAS_BLOQUEIO) and re.search(r"ERR_CONNECTION|ERR_TIMED_OUT|ERR_NETWORK", erro):
                        espera = ESPERAS_BLOQUEIO[tentativa]
                        print(f"    conexão recusada pelo CNPq; esperando {espera // 60} min e tentando de novo...",
                              flush=True)
                        time.sleep(espera)
                        continue
                    break
            if d is None:
                problemas.append(f"- {nome} ({lid}): erro ao abrir o currículo ({erro}).")
                continue
            if d["estrutura"] is None:
                problemas.append(f"- {nome} ({lid}): a página não carregou o currículo "
                                 "(ID errado, currículo fora do ar ou bloqueio do reCAPTCHA).")
                continue
            if d["incompleto"]:
                problemas.append(f"- {nome} ({lid}): a página não terminou de carregar em {ESPERA_MAXIMA} s; "
                                 "dados possivelmente incompletos (rode de novo com --ids).")
            print(f"    produções: {len(d['producoes'])}, orientações: {len(d['orientacoes'] or [])}, "
                  f"patentes: {len(d['patentes'] or [])}, foto: {'sim' if d['foto'] else 'não'}")
            gravar_cache(lid, d)
    finally:
        driver.quit()
    return problemas


# ---------------------------------------------------------------------------
# 2. Converter para o formato do scriptLattes (o que o v1 espera)
# ---------------------------------------------------------------------------

# Arquivo do cache: 1ª linha com um <img src="...servletrecuperafoto..."> quando há foto
# (é o que o atualizar_fotos do v1 procura no HTML do currículo); depois, o JSON.

def gravar_cache(lid: str, d: dict) -> None:
    linha = f'<img src="servletrecuperafoto-cache-v2:{lid}">' if d.get("foto") else "<!-- sem foto -->"
    (CACHE / lid).write_text(linha + "\n" + json.dumps(d, ensure_ascii=False), encoding="utf-8")


def _json_do_cache(conteudo: str) -> dict:
    return json.loads(conteudo.split("\n", 1)[1])


def ler_cache(lid: str) -> dict | None:
    arq = CACHE / lid
    return _json_do_cache(arq.read_text(encoding="utf-8")) if arq.exists() else None


def converter(d: dict, periodo: tuple[int, int] = (0, 9999)) -> tuple[dict, set]:
    """Currículo do site novo -> dict no formato do JSON do scriptLattes.

    Devolve também as chaves (DOI ou título+ano) dos artigos com a lista de autores cortada.
    """
    artigos, cortados = [], set()
    for p in d.get("producoes") or []:
        if p.get("subTipoproducao") != SUBTIPO_ARTIGO:
            continue
        ano = ano_int(p.get("anoProducao"))
        titulo = texto(p.get("tituloProducao"))
        if not ano or not titulo:
            continue
        nomes = [texto(c.get("nomeCitacaoBibliografica")) for c in p.get("coautores") or []]
        cortada = any(eh_et_al(n) for n in nomes)
        nomes = [n for n in nomes if n and not eh_et_al(n)]
        ini, fim = texto(p.get("numeroPaginaInicial")), texto(p.get("numeroPaginaFinal"))
        doi = v1.normaliza_doi(texto(p.get("urlProducao")))
        if cortada:
            cortados.add(doi.lower() if doi else ("titulo", v1.normaliza(titulo), ano))
        artigos.append({
            "titulo": titulo,
            "ano": ano,
            "doi": doi,
            "autores": "; ".join(nomes),
            "revista": texto(p.get("tituloPeriodicoPublic") or p.get("nmePeriodico")),
            "issn": formata_issn(p.get("codIssn")) or "",
            "volume": texto(p.get("numeroVolume")),
            "numero": texto(p.get("numeroFasciculo")),
            "paginas": f"{ini}-{fim}" if ini and fim and fim != ini else ini,
            "qualis": None,
        })

    orient = {"concluidas": {}, "em_andamento": {}}
    for o in d.get("orientacoes") or []:
        nivel = NIVEIS_V2.get(o.get("tipoProducao"))
        if not nivel:
            continue
        concluida = texto(o.get("tipoOrientacao")).lower().startswith("conclu")
        ano = ano_int(o.get("anoProducao"))
        if ano and not (periodo[0] <= ano <= periodo[1]):
            continue
        orient["concluidas" if concluida else "em_andamento"].setdefault(nivel, []).append({
            "orientando": texto(o.get("nomeOrientado")),
            "titulo": texto(o.get("tituloProducao")) or None,
            "ano_inicio": None if concluida else ano,
            "ano_conclusao": ano if concluida else None,
            "instituicao": texto(o.get("nomeInstituicaoTese")) or None,
        })

    cv = {
        "informacoes_pessoais": {"id_lattes": d["id_lattes"]},
        "producao_bibliografica": {"artigos_periodicos": artigos},
        "orientacoes": orient,
    }
    return cv, cortados


def patentes_do_cache(texto_cache: str) -> list[dict]:
    """Substitui v1.ler_patentes_do_cv: mesmos campos, lidos do JSON do site novo."""
    d = _json_do_cache(texto_cache)
    itens = []
    for p in d.get("patentes") or []:
        titulo = texto(p.get("tituloProducao")).strip("'\"‘’“” ").strip()  # como no v1
        if not titulo:
            continue
        tipo = texto(p.get("tpoProducao"))
        data = (p.get("dataRegistro") or "")[:10] or None
        registro = "programa de computador" in tipo.lower() or "marca" in tipo.lower()
        itens.append({
            "titulo": titulo,
            "autores": [v1.formata_autor(texto(c.get("nomeCitacaoBibliografica")))
                        for c in p.get("coautores") or [] if texto(c.get("nomeCitacaoBibliografica"))],
            "ano": ano_int(p.get("anoProducao")),
            "tipo_lattes": tipo,
            "numero": texto(p.get("numeroRegistro")) or None,
            "instituicao": texto(p.get("institutoDeRegistro")) or None,
            "financiadora": texto(p.get("instituicaoFinanciadora")).replace("\n", "; ") or None,
            "deposito": (p.get("dataDeposito") or "")[:10] or (None if registro else data),
            "concessao": (p.get("dataConcessao") or "")[:10] or None,
            "registro": data if registro else None,
        })
    return itens


def baixar_foto_do_cache(url: str) -> bytes:
    """Substitui v1._baixar para as fotos: o 'link' aponta para a foto guardada no cache."""
    m = re.search(r"cache-v2:(\d{16})$", url)
    if not m:
        return _baixar_original(url)
    d = ler_cache(m.group(1)) or {}
    return base64.b64decode(d["foto"]) if d.get("foto") else b""


_baixar_original = v1._baixar


class CacheParaV1:
    """Faz o v1 (patentes e fotos) ler o cache do v2.

    O v1 lê PASTA_SCRIPTLATTES/cache/<id> como HTML do currículo: nas patentes, com
    ler_patentes_do_cv; nas fotos, procurando um src="...servletrecuperafoto..." e
    baixando com _baixar. Aqui as três peças apontam para o cache do v2.
    """

    def __enter__(self):
        self.antes = (v1.PASTA_SCRIPTLATTES, v1.ler_patentes_do_cv, v1._baixar)
        v1.PASTA_SCRIPTLATTES = PASTA_V2
        v1.ler_patentes_do_cv = patentes_do_cache
        v1._baixar = baixar_foto_do_cache
        return self

    def __exit__(self, *exc):
        v1.PASTA_SCRIPTLATTES, v1.ler_patentes_do_cv, v1._baixar = self.antes


# ---------------------------------------------------------------------------
# Autores completos dos artigos novos (o site novo corta a lista com "et.al")
# ---------------------------------------------------------------------------

def nome_citacao(nome: str) -> str:
    """'Denise Maria Zezell' -> 'Zezell, Denise Maria' (sobrenome = última palavra)."""
    partes = nome.split()
    if len(partes) < 2:
        return nome
    sufixos = {"jr", "jr.", "junior", "júnior", "filho", "neto", "sobrinho", "ii", "iii"}
    if partes[-1].lower() in sufixos and len(partes) > 2:
        return f"{partes[-2]} {partes[-1]}, {' '.join(partes[:-2])}"
    return f"{partes[-1]}, {' '.join(partes[:-1])}"


def completar_autores(pubs: list[dict], cortados: set, rel: list[str], resumo: dict) -> None:
    novos = [p for p in pubs if p.get("fonte") == v1.FONTE]
    alvo = [p for p in novos
            if ((p["doi"] or "").lower() if p.get("doi") else ("titulo", v1.normaliza(p["titulo"]), p["ano"]))
            in cortados]
    completados, sem_doi, falhas = [], [], []
    for p in alvo:
        if not p.get("doi"):
            sem_doi.append(p)
            continue
        try:
            w = v1.openalex_get(f"works/doi:{p['doi']}", {"select": "authorships"})
        except Exception as e:
            falhas.append(f"`{p['id']}` ({e})")
            continue
        nomes = [nome_citacao(a["author"]["display_name"]) for a in w.get("authorships") or []
                 if (a.get("author") or {}).get("display_name")]
        if len(nomes) > len(p["autores"]):
            p["autores"] = nomes
            p["fonte_autores"] = f"openalex-{v1.HOJE}"
            completados.append(p)
        else:
            falhas.append(f"`{p['id']}` (OpenAlex sem lista maior)")

    resumo["autores_completados_openalex"] = len(completados)
    rel.append("\n## Autores dos artigos novos\n")
    rel.append("O site novo do Lattes corta a lista de autores (\"et.al\"). Nos artigos novos com DOI, "
               "a lista completa veio do OpenAlex (campo `fonte_autores`).\n")
    rel.append(f"- Com lista cortada: {len(alvo)} · completados pelo OpenAlex: {len(completados)}")
    if sem_doi:
        rel.append("- **Sem DOI, lista de autores incompleta** (completar à mão): "
                   + ", ".join(f"`{p['id']}`" for p in sem_doi))
    if falhas:
        rel.append("- Não completados (lista cortada ficou): " + "; ".join(falhas))


# ---------------------------------------------------------------------------

def main() -> None:
    ap = argparse.ArgumentParser(description="Lê os Lattes no site novo do CNPq e atualiza o site.")
    ap.add_argument("--pular-download", action="store_true", help="não abre o Chrome; usa só o cache")
    ap.add_argument("--usar-cache", action="store_true", help="só baixa quem ainda não está no cache")
    ap.add_argument("--ids", nargs="+", help="só estes IDs Lattes (16 dígitos) de PESQUISADORES")
    ap.add_argument("--mostrar-chrome", action="store_true", help="abre o Chrome com janela")
    ap.add_argument("--pausa", type=int, default=PAUSA_ENTRE_CURRICULOS,
                    help=f"segundos de espera entre um currículo e outro (padrão: {PAUSA_ENTRE_CURRICULOS})")
    ap.add_argument("--desde", type=int, default=2020,
                    help="ano mínimo dos artigos e patentes incluídos (padrão: 2020)")
    ap.add_argument("--sem-metricas", action="store_true",
                    help="não consulta o OpenAlex para métricas (os autores cortados ainda são completados)")
    ap.add_argument("--simular", action="store_true", help="não grava nada; só mostra o relatório")
    args = ap.parse_args()

    conferir_pesquisadores()
    membros = [(p["id"], p["nome"]) for p in PESQUISADORES]
    periodos = {p["id"]: (p["desde"] or 0, p["ate"] or 9999) for p in PESQUISADORES}
    if args.ids:
        desconhecidos = set(args.ids) - {lid for lid, _ in membros}
        if desconhecidos:
            sys.exit(f"IDs fora de PESQUISADORES: {', '.join(sorted(desconhecidos))}")
        membros = [(lid, nome) for lid, nome in membros if lid in args.ids]

    problemas = []
    if not args.pular_download:
        problemas = baixar_todos(membros, args.usar_cache, args.mostrar_chrome, args.pausa)

    curriculos, cortados = [], set()
    for lid, _ in membros:
        d = ler_cache(lid)
        if d:
            cv, c = converter(d, periodos.get(lid, (0, 9999)))
            curriculos.append(cv)
            cortados |= c
    if not curriculos:
        sys.exit("Nenhum currículo no cache. Nada foi alterado no site.")

    rel = [f"# Atualização a partir do Lattes (site novo, v2) — {v1.HOJE}\n",
           f"Currículos lidos: {len(curriculos)} de {len(membros)} (cache `web_scraping/lattes_v2/cache`)\n",
           "## Pessoas\n"]
    resumo: dict = {}
    pessoas_dados = v1.ler_json(v1.CONTENT / "pessoas.json")
    mapa, correcoes = v1.mapear_pessoas(pessoas_dados["pessoas"], membros, rel)
    resumo["lattes_corrigidos_em_pessoas"] = len(correcoes)
    # O texto do v1 fala do .list do scriptLattes; no v2 a referência é a lista PESQUISADORES.
    rel[:] = [r.replace("(ID do arquivo .list do scriptLattes)", "(ID da lista PESQUISADORES do v2)")
              for r in rel]
    if len(rel) == 3:
        rel.append("- Todos os IDs de PESQUISADORES batem com os links Lattes de pessoas.json.")
    ids_lidos = {cv["informacoes_pessoais"]["id_lattes"] for cv in curriculos}
    for lid, nome in membros:
        if lid not in ids_lidos:
            rel.append(f"- {nome} ({lid}): está em PESQUISADORES, mas o currículo não foi baixado.")
    rel.extend(problemas)

    periodicos = v1.ler_json(v1.CONTENT / "periodicos.json")
    pubs = v1.atualizar_publicacoes(curriculos, mapa, args.desde, periodicos["periodicos"], rel, resumo)
    completar_autores(pubs["publicacoes"], cortados, rel, resumo)
    alunos = v1.atualizar_alunos(curriculos, mapa, rel, resumo)
    periodicos = v1.atualizar_periodicos(periodicos, pubs["publicacoes"], rel, resumo)

    with CacheParaV1():
        patentes = v1.atualizar_patentes(membros, mapa, args.desde, rel, resumo)
        # O site novo só dá a foto em miniatura (~170 px de altura), menor que as do site:
        # aqui só se inclui foto para quem ainda não tem nenhuma; as existentes não são trocadas.
        com_foto = {p["slug"] for p in pessoas_dados["pessoas"] if p.get("foto")}
        sem_foto = [(lid, nome) for lid, nome in membros if mapa.get(lid) not in com_foto]
        fotos_mudaram = v1.atualizar_fotos(pessoas_dados["pessoas"], sem_foto, mapa, args.simular, rel, resumo)
        rel.append(f"- (v2) Fotos existentes não são trocadas: o site novo do Lattes só dá miniaturas. "
                   f"Pesquisadores já com foto: {len(membros) - len(sem_foto)}.")

    metricas_pessoas_mudaram = False
    if not args.sem_metricas:
        v1.atualizar_metricas(pubs["publicacoes"], rel, resumo)
        metricas_pessoas_mudaram = v1.atualizar_metricas_pessoas(
            pessoas_dados["pessoas"], pubs["publicacoes"], rel, resumo)

    print("\nResumo:")
    for k, v in resumo.items():
        print(f"  {k}: {v}")

    if args.simular:
        print("\n(simulação: nada foi gravado)\n")
        print("\n".join(rel))
        return

    for p, _, novo in correcoes:
        p["lattes"] = novo
    if correcoes or fotos_mudaram or metricas_pessoas_mudaram:
        v1.gravar_json(v1.CONTENT / "pessoas.json", pessoas_dados)
    v1.gravar_json(v1.CONTENT / "publicacoes.json", pubs)
    v1.gravar_json(v1.CONTENT / "patentes.json", patentes)
    v1.gravar_json(v1.CONTENT / "alunos.json", alunos)
    v1.gravar_json(v1.CONTENT / "periodicos.json", periodicos)
    if not args.pular_download:
        # Data do cartão "Atualizado em" de /publicacoes/ (só quando os currículos foram baixados agora).
        site = v1.ler_json(v1.CONTENT / "site.json")
        site["atualizacao_lattes"] = v1.HOJE
        v1.gravar_json(v1.CONTENT / "site.json", site)
    v1.ordenar_com_node(args.simular)

    relatorio = RAIZ / "web_scraping" / f"relatorio-lattes-{v1.HOJE}.md"
    relatorio.write_text("\n".join(rel) + "\n", encoding="utf-8")
    print(f"\nRelatório: {os.path.relpath(relatorio, RAIZ)}")

    print("\nValidando o conteúdo (npm run validar)...")
    r = subprocess.run(["npm", "run", "validar"], cwd=RAIZ)
    if r.returncode != 0:
        sys.exit("A validação falhou. Veja as mensagens acima (os arquivos já foram gravados; "
                 "use git diff/checkout para revisar).")


if __name__ == "__main__":
    main()
