"""Transforma a resposta do bot em mensagens curtas para ler na Galaxy Fit3.

A pulseira mostra só uns 220 bytes de cada notificação e guarda cada
mensagem do Telegram como uma notificação separada. Então a resposta vira:
LaTeX -> texto simples (grad, sqrt, ^2, <=) -> pedaços de até 200 bytes.
"""

import re

# Medido na pulseira: um texto sem espaços apareceu até 220 bytes, mas um
# texto normal foi cortado entre 184 e 192 bytes com "...", com ou sem
# quebras de linha (a pulseira parece cortar numa palavra inteira antes do
# limite e pôr reticências). 170 deixa margem para isso.
LIMITE_BYTES = 170

# Comandos do LaTeX que viram texto. Só usamos caracteres comuns (letras,
# números, + - * / < > = ^), porque a fonte da pulseira pode não ter símbolos
# como ∇ ou ℝ e mostraria um quadradinho. Os comandos que não estão aqui
# perdem só a barra (\sin vira sin, \max vira max).
SIMBOLOS = {
    "nabla": "grad ", "partial": "d", "cdot": "*", "times": "x", "div": "/",
    "pm": "+-", "le": "<=", "leq": "<=", "ge": ">=", "geq": ">=", "neq": "!=",
    "approx": "~", "infty": "inf", "to": "->", "rightarrow": "->",
    "Rightarrow": "=>", "implies": "=>", "iff": "<=>", "in": " em ",
    "forall": "para todo ", "exists": "existe ", "sum": "soma ", "int": "integral ",
    "ldots": "...", "dots": "...", "cdots": "...",
    "alpha": "alfa", "beta": "beta", "gamma": "gama", "delta": "delta",
    "Delta": "Delta", "epsilon": "eps", "varepsilon": "eps", "theta": "teta",
    "lambda": "lambda", "mu": "mi", "pi": "pi", "sigma": "sigma", "phi": "fi",
    "omega": "omega",
    "quad": " ", "qquad": " ", "left": "", "right": "", "displaystyle": "",
}

# Cada regra pega só chaves SEM outras chaves dentro ([^{}]*). Repetindo as
# regras até nada mudar, as estruturas aninhadas são resolvidas de dentro
# para fora: \dfrac{\sqrt{2}}{3} -> \dfrac{sqrt(2)}{3} -> sqrt(2)/3.
SEM_CHAVES = r"\{([^{}]*)\}"
FRACAO = re.compile(r"\\[dt]?frac" + SEM_CHAVES + SEM_CHAVES)
RAIZ = re.compile(r"\\sqrt" + SEM_CHAVES)
TEXTO = re.compile(r"\\(?:text|mathrm|mathbf|operatorname|mathbb)" + SEM_CHAVES)
EXPOENTE = re.compile(r"\^(?:" + SEM_CHAVES + r"|(\w|\*))")
INDICE = re.compile(r"_(?:" + SEM_CHAVES + r"|(\w))")
MATRIZ = re.compile(r"\\begin\{[pb]matrix\}(.*?)\\end\{[pb]matrix\}", re.S)
COMANDO = re.compile(r"\\([a-zA-Z]+)")


def entre_parenteses(s: str) -> str:
    """Põe parênteses só quando precisa: 2 fica 2, mas x+1 fica (x+1).

    Também não põe quando o texto já é um único bloco entre parênteses,
    como sqrt(2): senão sairia (sqrt(2)).
    """
    if re.fullmatch(r"[\w.,]+", s) or re.fullmatch(r"\w*\([^()]*\)", s):
        return s
    return f"({s})"


def trocar_expoente(m: re.Match) -> str:
    """x^2 continua x^2; x^{n+1} vira x^(n+1); x^* vira x*."""
    s = m.group(1) if m.group(1) is not None else m.group(2)
    return "*" if s == "*" else "^" + entre_parenteses(s)


def trocar_indice(m: re.Match) -> str:
    """x_1 vira x1 (índice numérico gruda na letra); x_i continua x_i."""
    s = m.group(1) if m.group(1) is not None else m.group(2)
    return s if s.isdigit() else "_" + entre_parenteses(s)


def trocar_matriz(m: re.Match) -> str:
    """pmatrix vira [a, b; c, d]: vírgula entre colunas, ponto e vírgula entre linhas."""
    linhas = [l.strip() for l in m.group(1).split("\\\\") if l.strip()]
    return "[" + "; ".join(", ".join(c.strip() for c in l.split("&")) for l in linhas) + "]"


def latex_para_texto(formula: str) -> str:
    # Chaves de conjunto (\{ \}) são texto de verdade, não agrupamento do LaTeX:
    # guarda com marcadores para não sumirem junto com as outras chaves.
    s = formula.replace("\\{", "\x01").replace("\\}", "\x02")
    while True:
        antes = s
        s = TEXTO.sub(r"\1", s)
        s = FRACAO.sub(lambda m: f"{entre_parenteses(m[1])}/{entre_parenteses(m[2])}", s)
        s = RAIZ.sub(lambda m: f"sqrt({m[1]})", s)
        s = EXPOENTE.sub(trocar_expoente, s)
        s = INDICE.sub(trocar_indice, s)
        if s == antes:
            break
    s = MATRIZ.sub(trocar_matriz, s)
    s = s.replace("\\|", "||")  # norma: \|g\| -> ||g||
    s = re.sub(r"\\([%$&#_])", r"\1", s)  # \% -> %, \$ -> $ (símbolos escapados)
    s = re.sub(r"\\mathbb\s*([A-Z])", r"\1", s)  # \mathbb R (sem chaves) -> R
    s = re.sub(r"\\[,;:! ]", " ", s)  # espaços do LaTeX (\, \; ...)
    s = COMANDO.sub(lambda m: SIMBOLOS.get(m[1], m[1]), s)
    s = s.replace("{", "").replace("}", "").replace("\x01", "{").replace("\x02", "}")
    s = s.replace(" ^", "^")  # \nabla^2 vira "grad ^2"; fica "grad^2"
    return re.sub(r" {2,}", " ", s).strip()


def resposta_para_texto(resposta: str) -> str:
    """Troca cada $...$ da resposta pela versão em texto simples."""
    return re.sub(r"\$([^$]*)\$", lambda m: latex_para_texto(m[1]), resposta)


# Começo de linha: "3. (b) " ou "Resposta final:". O número do passo (3.) é
# jogado fora, porque se confunde com o número da questão e da notificação;
# fica só a letra do item, (b), na primeira linha daquele item.
ROTULO = re.compile(r"\s*(?:\d+\.\s*(\([a-z]\))?\s*|(Resposta final:))", re.I)
# Item de verdadeiro ou falso: "3. Falsa: ..." ou "2. (b) Verdadeira ..."
VEREDITO = re.compile(
    r"\s*(\d+)\.\s*(?:\([a-z]\)\s*)?(Verdadeir[oa]|Fals[oa]|Corret[oa]|Incorret[oa]|Cert[oa]|Errad[oa])\b",
    re.I,
)
# Fórmula que é uma conta: tem =, <, >, \le, \ge, \leq, \geq ou \neq
RELACAO = re.compile(r"=|<|>|\\(?:le|ge|leq|geq|neq)\b")


# Um "=" sozinho, que não faz parte de <=, >=, !=, == ou => (implica).
IGUAL = re.compile(r"(?<![<>!=])=(?![=>])")


def encurtar(conta: str) -> str:
    """Numa cadeia de igualdades, fica só o começo e o resultado.

    "alfa0 = (||g0||^2)/(d0^T H d0) = 52/304 = 13/76" vira "alfa0 = 13/76":
    o meio é o caminho da conta, que já está na imagem do Telegram.
    """
    # "a = 1, b = 2 = 3" e "a = 1; b = 2" são duas contas: separa nas vírgulas
    # e ponto e vírgulas que estão fora de [ ] e ( ) (os de dentro são de
    # matriz/vetor) e encurta cada uma. Vírgula colada no número ("0,3543") é
    # decimal: só separa quando vem um espaço depois.
    contas, separadores, atual, nivel = [], [], "", 0
    for k, c in enumerate(conta):
        nivel += c in "([" and 1 or c in ")]" and -1 or 0
        if c in ",;" and nivel == 0 and conta[k + 1:k + 2] == " ":
            contas.append(atual)
            separadores.append(c + " ")
            atual = ""
        else:
            atual += c
    contas.append(atual)

    curtas = [" => ".join(encurtar_cadeia(s) for s in c.split("=>")) for c in contas]
    # Junta de volta com o mesmo separador que estava entre elas
    return curtas[0] + "".join(sep + c for sep, c in zip(separadores, curtas[1:]))


def encurtar_cadeia(conta: str) -> str:
    """Encurta uma cadeia "a = b = c". O "=>" já foi separado antes, porque
    "f' = 81a^2 + 8a - 13 = 0 => a = 0,35" são duas contas: juntar o começo
    de uma com o fim da outra daria "f' = 0,35", que está errado."""
    # Só corta nos "=" fora de ( ) e [ ]: em soma_(i = 0) o "=" é do índice
    nivel, cortes = 0, [-1]
    for k, c in enumerate(conta):
        nivel += c in "([" and 1 or c in ")]" and -1 or 0
        if nivel == 0 and IGUAL.match(conta, k) and (k == 0 or IGUAL.search(conta[k - 1:k + 1])):
            cortes.append(k)
    cortes.append(len(conta))
    partes = [conta[a + 1:b].strip() for a, b in zip(cortes, cortes[1:])]
    if len(partes) <= 2:
        return conta.strip()
    if partes[-1] == "0":
        # Equação igualada a zero: o que importa é a equação, não "f' = 0"
        return f"{partes[-2]} = 0"
    return f"{partes[0]} = {partes[-1]}"


# Nomes compridos -> símbolos curtos, com as opções em ordem de preferência.
# Usa-se a primeira opção que ainda não aparece naquela questão, para não
# confundir com uma variável de verdade (se a questão tem uma matriz Y, lambda
# vira L). O espaço depois do nome vai junto: "grad f" vira "Vf" (V parece o
# nabla) e "grad^2 f" vira "V^2 f".
ABREVIACOES = {
    "lambda": ["Y", "L"], "alfa": ["@", "a"], "beta": ["&", "b"],
    "gama": ["%", "g"], "delta": ["#", "d"], "Delta": ["D", "#"],
    "teta": ["Q", "t"], "sigma": ["S", "s"], "omega": ["W", "w"],
    # grad só vira V (parece o nabla); se V já aparece, por exemplo num
    # gabarito "F, V, F", fica "grad" mesmo: N ou outra letra não lembram nada
    "eps": ["E", "e"], "grad": ["V"], "integral": ["J"], "soma": ["Z"],
}


def aparece(simbolo: str, texto: str) -> bool:
    """Para letras, só conta se estiver sozinha: o Y de "Y = 2" conta, o de "May" não."""
    if simbolo.isalpha():
        return re.search(rf"(?<![A-Za-z]){simbolo}(?![A-Za-z])", texto) is not None
    return simbolo in texto


def abreviar(texto: str) -> str:
    """Troca nomes compridos por símbolos e põe a legenda na primeira linha.

    "alfa0 = 13/76; beta0 = 25/1444; x1 = x0 + alfa0 d0" vira
    "@=alfa\n@0 = 13/76; beta0 = ...; x1 = x0 + @0 d0". beta, que aparece uma
    vez só, fica igual: a legenda "&=beta " gastaria mais do que economiza.
    """
    legenda = []
    for nome, opcoes in ABREVIACOES.items():
        # Nome inteiro: "alfa" não pega o "alfabeto"; dígitos depois valem (alfa0)
        # e o espaço logo depois vai embora junto ("grad f" -> "Vf")
        padrao = re.compile(rf"(?<![A-Za-z]){nome}(?![A-Za-z]) ?")
        vezes = len(padrao.findall(texto))
        simbolo = next((s for s in opcoes if not aparece(s, texto)), None)
        custo = len(f"{simbolo}={nome} ") if simbolo else 0
        if not simbolo or vezes * (len(nome) - 1) <= custo:
            continue  # não compensa
        # Na troca, mantém o espaço se depois vem número ("lambda 2" -> "Y 2"),
        # mas não antes de índice/expoente ("soma _(i=0)" -> "Z_(i=0)")
        def trocar(m: re.Match) -> str:
            seguinte = texto[m.end():m.end() + 1]
            manter = m[0].endswith(" ") and nome != "grad" and seguinte not in ("_", "^")
            return simbolo + (" " if manter else "")
        texto = padrao.sub(trocar, texto)
        legenda.append(f"{simbolo}={nome}")
    return " ".join(legenda) + "\n" + texto if legenda else texto


def so_calculos(resposta: str) -> str:
    """Versão enxuta para o /reenviar: só as contas, sem a explicação.

    De cada linha ficam as fórmulas que têm "=" (as contas de verdade), sem o
    número do passo. Fórmulas soltas como $A$ ou $\\tfrac{1}{2}$ são só citação
    no meio do texto, então saem junto com ele.
    "2. (a) Gradiente: $\\nabla f = 2Ax + b$, logo $g_0 = (-4, -6)$"
    vira "(a) grad f = 2Ax + b; g0 = (-4, -6)".
    """
    linhas = []
    ja_vistas = set()  # contas já mostradas nos passos
    item_atual = None  # letra do último item mostrado
    for linha in resposta.splitlines():
        rotulo = ROTULO.match(linha)
        letra = rotulo.group(1) if rotulo else None
        veredito = VEREDITO.match(linha)
        if rotulo and rotulo.group(2):
            prefixo = "Resposta final: "
        elif veredito:
            # Questão de V ou F: o número do item e o veredito são o principal
            # ("3) F"); as contas, se houver, vêm depois como justificativa.
            certo = veredito[2].lower().startswith(("verdad", "corret", "cert"))
            prefixo = f"{veredito[1]}) {'V' if certo else 'F'}"
        elif letra and letra != item_atual:
            prefixo = letra + " "  # primeira linha mostrada do item (b)
        else:
            prefixo = ""  # mesmo item da linha de cima: sem rótulo
        # Contas: fórmulas com =, <, >, <= ou >= (Armijo é uma desigualdade)
        contas = [f for f in re.findall(r"\$([^$]*)\$", linha) if RELACAO.search(f)]
        if veredito:
            curtas = [encurtar(latex_para_texto(f)) for f in contas]
            linhas.append(prefixo + (": " + "; ".join(curtas) if curtas else ""))
            continue
        if contas:
            curtas = [encurtar(latex_para_texto(f)) for f in contas]
            # Cada conta separada ("a = 1, b = 2" vira duas), sem espaços,
            # para comparar "x1 = 2" com "x1=2" como iguais.
            pedacos = {p.replace(" ", "") for c in curtas for p in c.split(", ") if "=" in p}
            if prefixo.lower().startswith("resposta") and pedacos <= ja_vistas:
                continue  # a resposta final só repete o que os passos já deram
            ja_vistas |= pedacos
            linhas.append(prefixo + "; ".join(curtas))
            item_atual = letra or item_atual  # só conta como mostrado se saiu
        elif prefixo.lower().startswith("resposta"):
            # Resposta sem conta (ex.: "Resposta final: alternativa C") fica inteira
            linhas.append(resposta_para_texto(linha).strip())
    # Questão só de teoria, sem nenhuma conta: manda o texto normal
    return abreviar("\n".join(linhas) or resposta_para_texto(resposta))


def tamanho(s: str) -> int:
    return len(s.encode("utf-8"))


def quebrar_linha(linha: str, limite: int) -> list[str]:
    """Quebra uma linha comprida demais nos espaços, respeitando o limite em bytes."""
    partes, atual = [], ""
    for palavra in linha.split(" "):
        candidato = f"{atual} {palavra}" if atual else palavra
        if tamanho(candidato) <= limite:
            atual = candidato
            continue
        if atual:
            partes.append(atual)
        while tamanho(palavra) > limite:  # palavra sozinha maior que o limite
            corte = limite
            while tamanho(palavra[:corte]) > limite:
                corte -= 1
            partes.append(palavra[:corte])
            palavra = palavra[corte:]
        atual = palavra
    if atual:
        partes.append(atual)
    return partes


def dividir_em_pedacos(texto: str, limite: int = LIMITE_BYTES, numerar: bool = True) -> list[str]:
    """Junta linhas inteiras em pedaços de até `limite` bytes.

    Os bytes, e não as letras, são o que conta: "ç" e "ã" ocupam 2 bytes.
    Com numerar=True, cada pedaço começa com "(2/5) ", que ocupa até 8 bytes,
    então reservamos esse espaço. Com numerar=False, quem chama põe o número
    em outro lugar (no título da notificação, por exemplo).
    """
    espaco = limite - 8 if numerar else limite
    linhas = []
    for linha in texto.splitlines():
        if linha.strip():
            linhas += quebrar_linha(linha.strip(), espaco)

    pedacos, atual = [], ""
    for linha in linhas:
        candidato = f"{atual}\n{linha}" if atual else linha
        if tamanho(candidato) <= espaco:
            atual = candidato
        else:
            pedacos.append(atual)
            atual = linha
    if atual:
        pedacos.append(atual)

    if len(pedacos) == 1 or not numerar:
        return pedacos
    return [f"({i}/{len(pedacos)}) {p}" for i, p in enumerate(pedacos, 1)]


if __name__ == "__main__":
    # Teste sem o bot: python pulseira.py
    exemplo = (
        "Questão 1\n"
        "1. Gradiente: $\\nabla f(x) = (2x_1, 6x_2)$\n"
        "2. Hessiana: $H = \\begin{pmatrix} 2 & 0 \\\\ 0 & 6 \\end{pmatrix}$, positiva definida\n"
        "3. Ponto crítico: $\\nabla f = 0 \\Rightarrow x^* = (0,0) \\in \\R^2$\n"
        "4. Passo: $\\alpha = \\dfrac{\\|g\\|^2}{g^T H g} = \\dfrac{1}{\\sqrt{2}}$\n"
        "Resposta final: $x^* = (0,0)$, mínimo global com $f(x^*) = 0$\n"
    )
    for p in dividir_em_pedacos(resposta_para_texto(exemplo)):
        print(f"[{tamanho(p)} bytes]\n{p}\n")
