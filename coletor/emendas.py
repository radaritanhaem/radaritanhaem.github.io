"""Emendas parlamentares para Itanhaém: quanto chega, de quem e para quê.

Três fontes oficiais, todas sem verificação anti-robô:
  1. Federal (deputados federais, senadores, comissões e bancadas): Portal da Transparência / CGU,
     arquivo "EmendasParlamentares.zip" -> EmendasParlamentares_PorFavorecido.csv (valor efetivamente recebido,
     por autor, favorecido e mês) + EmendasParlamentares.csv (área / função de cada emenda).
  2. Estadual, INDICADAS no orçamento por cada deputado estadual: PDF anual da ALESP (emendas impositivas),
     lido com `pdftotext -raw`. Indicada não quer dizer paga.
  3. RECEBIDO pela Prefeitura (federal e estadual): receitas enviadas ao TCE-SP, código de aplicação
     "TRANSFERÊNCIAS DA UNIÃO/DO ESTADO DECORRENTES DE EMENDAS PARLAMENTARES ...".

Favorecido pessoa física não tem o nome guardado.

Uso: python coletor/emendas.py dados/emendas.json [ano]
"""
import collections, csv, io, json, os, re, subprocess, sys, tempfile, time, urllib.request, zipfile

UA = "Mozilla/5.0 (robo do Transparencia Itanhaem)"
CGU_ZIP = "https://portaldatransparencia.gov.br/download-de-dados/emendas-parlamentares/UNICO"
ALESP_PDF = "https://www.al.sp.gov.br/arquivos/leis/orcamento/emendas-impositivas/{ano}.pdf"
TCE_REC = "https://transparencia.tce.sp.gov.br/api/json/receitas/itanhaem/{ano}/{mes}"

def baixar(url, destino=None, tentativas=3):
    for t in range(tentativas):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=300) as r:
                b = r.read()
            if destino:
                open(destino, "wb").write(b)
            return b
        except Exception as e:
            print("  erro", url[:80], e, file=sys.stderr); time.sleep(10 * (t + 1))
    raise RuntimeError("falhou: " + url)

num = lambda s: round(float((s or "0").replace(".", "").replace(",", ".")) * 100)

def eh_itanhaem(mun, uf="SP"):
    return uf == "SP" and re.sub(r"[^A-Z]", "", (mun or "").upper().replace("É", "E")) == "ITANHAEM"

# ---------- 1. federal (CGU) ----------
def federal(ano, tmp):
    z = os.path.join(tmp, "emendas.zip"); baixar(CGU_ZIP, z)
    zf = zipfile.ZipFile(z)
    funcao = {}
    for x in csv.DictReader(io.TextIOWrapper(zf.open("EmendasParlamentares.csv"), encoding="latin-1"), delimiter=";"):
        funcao[x["Código da Emenda"]] = x["Nome Função"]
    por_ano, itens = collections.Counter(), []
    for x in csv.DictReader(io.TextIOWrapper(zf.open("EmendasParlamentares_PorFavorecido.csv"), encoding="latin-1"), delimiter=";"):
        if not eh_itanhaem(x["Município Favorecido"], x["UF Favorecido"]):
            continue
        v = num(x["Valor Recebido"]); am = x["Ano/Mês"]
        por_ano[am[:4]] += v
        if am[:4] != str(ano):
            continue
        pf = "FÍSICA" in (x["Tipo Favorecido"] or "").upper()
        itens.append({"codigo": x["Código da Emenda"], "autor": x["Nome do Autor da Emenda"].strip(), "tipo": x["Tipo de Emenda"].strip(),
                      "mes": f"{am[:4]}-{am[4:6]}", "valor": v, "area": funcao.get(x["Código da Emenda"], ""),
                      "favorecido": "Pessoa física (nome não exibido)" if pf else x["Favorecido"].strip(),
                      "natureza": "" if pf else x["Natureza Jurídica"].strip()})
    if not por_ano:
        raise RuntimeError("nenhuma emenda federal para Itanhaém no arquivo da CGU (o arquivo mudou?)")
    return {"por_ano": dict(sorted(por_ano.items())), "itens": sorted(itens, key=lambda i: (-i["valor"], i["autor"])),
            "fonte": "https://portaldatransparencia.gov.br/emendas"}

# ---------- 2. estadual indicadas (ALESP) ----------
CODIGO = re.compile(r"^(?:\d+-)?(\d{3}\.\d{3}\.\d{3}\.\d{3})\s*(.*)$")
INICIO_ORGAO = re.compile(r"\s(Secretaria|Prefeitura|Casa Militar|Associa|Fundo|Funda|Instituto|Irmandade|Departamento|Companhia|Hospital|Santa Casa|Universidade|Consórcio|Sociedade|Lar|Centro|Apae|Entidade)\b", re.I)

def estadual_indicadas(ano, tmp):
    p = os.path.join(tmp, f"alesp{ano}.pdf")
    try:
        baixar(ALESP_PDF.format(ano=ano), p)
    except RuntimeError:
        return None
    txt = subprocess.run(["pdftotext", "-raw", "-enc", "UTF-8", p, "-"], capture_output=True, check=True).stdout.decode("utf-8", "replace")
    regs, atual = [], None
    for l in txt.splitlines():
        m = CODIGO.match(l.strip())
        if m:
            if atual:
                regs.append(atual)
            atual = [m.group(1), m.group(2)]
        elif atual:
            atual[1] += " " + l.strip()
    if atual:
        regs.append(atual)
    out, a_conferir = [], []
    for cod, t in regs:
        if not re.search(r"Itanha[eé]m", t, re.I):
            continue
        val = re.findall(r"R\$\s*([\d\.]+,\d{2})", t)
        mo = INICIO_ORGAO.search(" " + t)
        autor = (" " + t)[:mo.start()].strip() if mo else ""
        benef = "APAE de Itanhaém" if re.search(r"Excepcionais De Itanha", t, re.I) else ("Prefeitura de Itanhaém" if re.search(r"Prefeitura Municipal De\s+Itanha", t, re.I) else "")
        obj = re.search(r"\d{2}\.\d{3}\.\d{3}/\d{4}-\d{2}\s+(.*?)\s*R\$", t)
        if len(val) != 1 or not autor or not benef or len(autor) > 60:
            a_conferir.append({"codigo": cod, "texto": t[:300]}); continue
        out.append({"codigo": cod, "autor": autor, "beneficiario": benef, "valor": num(val[0]),
                    "objeto": re.sub(r"\s+\d+\s+\d+$", "", obj.group(1)).strip() if obj else ""})
    return {"ano": ano, "itens": sorted(out, key=lambda i: (-i["valor"], i["autor"])), "a_conferir": a_conferir,
            "fonte": ALESP_PDF.format(ano=ano)}

# ---------- 3. recebido pela Prefeitura (TCE-SP) ----------
def area_receita(alinea):
    a = alinea.upper()
    for k, n in (("SAÚDE", "Saúde"), ("SUS", "Saúde"), ("ASSISTÊNCIA SOCIAL", "Assistência social"), ("FNAS", "Assistência social"),
                 ("EDUCAÇÃO", "Educação"), ("FNDE", "Educação")):
        if k in a:
            return n
    return "Outras áreas"

def recebido_tce(ano):
    mes_a_mes, por, meses = collections.Counter(), collections.Counter(), []
    for m in range(1, 13):
        try:
            d = json.loads(baixar(TCE_REC.format(ano=ano, mes=m)))
        except RuntimeError:
            continue
        if not d:
            continue
        meses.append(m)
        for x in d:
            if "PREFEITURA" not in x["orgao"].upper():
                continue
            ap = x.get("ds_cd_aplicacao_fixo") or ""
            if "EMENDA" not in ap.upper():
                continue
            esfera = "Estado" if "DO ESTADO" in ap.upper() else ("União" if "DA UNIÃO" in ap.upper() else "Outra")
            v = num(x["vl_arrecadacao"])
            mes_a_mes[(f"{ano}-{m:02d}", esfera)] += v
            por[(esfera, re.sub(r"^\d+\s*-\s*", "", ap).strip(), area_receita(x.get("ds_alinea") or ""))] += v
    if not meses:
        raise RuntimeError("TCE sem receitas publicadas")
    return {"meses_publicados": meses, "mes": [[k[0], k[1], v] for k, v in sorted(mes_a_mes.items())],
            "por": [[k[0], k[1], k[2], v] for k, v in por.most_common()],
            "fonte": "https://transparencia.tce.sp.gov.br"}

def coletar(ano):
    tmp = tempfile.mkdtemp()
    r = {"exercicio": ano, "coletado_em": time.strftime("%Y-%m-%d")}
    r["federal"] = federal(ano, tmp)
    r["recebido"] = recebido_tce(ano)
    r["estadual_indicadas"] = estadual_indicadas(ano, tmp)
    return r

if __name__ == "__main__":
    ano = int(sys.argv[2]) if len(sys.argv) > 2 else int(time.strftime("%Y"))
    r = coletar(ano)
    json.dump(r, open(sys.argv[1], "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    f = sum(i["valor"] for i in r["federal"]["itens"])
    rec = collections.Counter()
    for _m, esf, v in r["recebido"]["mes"]:
        rec[esf] += v
    ei = r["estadual_indicadas"]
    print(f"emendas {ano}: federal (CGU) R$ {f/100:,.2f} em {len(r['federal']['itens'])} repasses; "
          f"recebido (TCE) " + ", ".join(f"{k} R$ {v/100:,.2f}" for k, v in rec.items()) +
          (f"; estaduais indicadas (ALESP) {len(ei['itens'])} emendas R$ {sum(i['valor'] for i in ei['itens'])/100:,.2f}, a conferir {len(ei['a_conferir'])}" if ei else ""))
