# Bot de questões no Telegram

Você manda a foto (ou o texto) de uma questão no Telegram e o bot devolve a resolução em poucos passos, como **imagem com as fórmulas desenhadas**. Quem resolve é o Claude, pelo Claude Code instalado no PC, usando a sua assinatura do Claude: não precisa de chave da API nem de créditos.

O bot só funciona enquanto o PC estiver ligado, com internet e com o `bot.py` rodando.

---

## Como funciona (o caminho de uma mensagem)

```
Telegram ──> bot.py ──> claude -p (Fable 5.2, ou Opus de reserva) ──> texto com LaTeX
                                   │ lê só a pasta de fontes                     │
                                                                           v
Telegram <── foto PNG <── Edge invisível + KaTeX (desenhar.py + molde.html)
```

1. **`main()`** liga o bot em *long polling*: o bot pergunta ao Telegram de tempos em tempos "tem mensagem nova?". Por isso não precisa de servidor nem de porta aberta no roteador.
2. **`ao_receber()`** é chamada a cada mensagem e filtra:
   - só responde a chats e pessoas listados em `ALLOWED_IDS` (o `/id` funciona para qualquer um, para descobrir os IDs);
   - em grupo, só age com `/r` na legenda, com menção ao bot, ou quando alguém responde a uma mensagem do bot;
   - responder a uma mensagem do bot = **refazer a mesma questão por outro caminho**, usando o histórico guardado por `lembrar()`.
3. A foto é baixada **só na memória** (vira base64) e nunca é salva em disco.
4. **`resolver()`** escolhe o modelo: tenta o Fable 5.2; se vier aviso de limite, usa o Opus por 1 hora; se o Fable der outro erro, tenta o Opus na hora.
5. **`perguntar_ao_claude()`** roda o `claude -p` como subprocesso e conversa com ele em JSON (`stream-json`) pela entrada e saída padrão. Ele recebe as instruções do `SYSTEM_PROMPT` (resposta curta, método mais simples, fórmulas em LaTeX entre `$...$`).
6. **`responder_com_imagem()`**:
   - `separar_questoes()` corta a resposta em uma parte por "Questão N" (uma imagem por questão);
   - `desenhar()` abre o Edge invisível (Playwright), o KaTeX desenha as fórmulas e a página vira um PNG;
   - o PNG vai com `reply_photo`. Se não houver fórmula ou o desenho falhar, a resposta vai em **texto** (plano B).

Ideia de automação por trás: **uma cadeia de etapas pequenas, cada uma com uma saída de emergência**.

---

## Arquivos

| Arquivo | Para que serve |
|---|---|
| `bot.py` | O bot: recebe, filtra, chama o Claude, envia a resposta. |
| `desenhar.py` | Transforma o texto com LaTeX em PNG (Playwright + Edge). |
| `molde.html` | Página que o Edge abre: carrega o KaTeX e define o visual da imagem. |
| `extrair_fontes.py` | Converte os PDFs da pasta de fontes em `.txt` pesquisáveis. |
| `fontes_texto/` | Os `.txt` gerados pelo script acima. |
| `.env` | Configurações secretas (token, IDs, pasta de fontes). **Nunca compartilhe.** |
| `.env.example` | Modelo do `.env`, sem segredos. |
| `requirements.txt` | Bibliotecas Python. |
| `package.json`, `node_modules/` | O KaTeX (biblioteca que desenha fórmulas), instalado pelo npm. |
| `.venv/` | Ambiente Python isolado do projeto. |
| `bot.log` | Diário do bot: o que recebeu, com qual modelo respondeu, erros. |
| `gabarito.html` | Página de layout feita antes; o bot não usa. |

---

## Instalação (do zero)

### 1. Claude Code
```powershell
irm https://claude.ai/install.ps1 | iex
```
Rode `claude` uma vez, faça login e saia com `/exit`. Teste: `claude -p --model opus "diga oi"`.

### 2. Bot no Telegram
1. No **@BotFather**, mande `/newbot`, escolha nome e username terminado em `bot` e copie o **token**.
2. Para funcionar em grupo: `/setprivacy` → escolha o bot → **Disable**. (Se o bot já estava no grupo, remova e adicione de novo.)

### 3. Python, Node e Edge
Precisa de Python 3, Node.js (npm) e Microsoft Edge (já vem no Windows). Na pasta do projeto:
```powershell
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt
npm install
```
O Playwright usa o Edge instalado (`channel="msedge"`), então **não** precisa rodar `playwright install`.

### 4. Configurar o `.env`
Copie `.env.example` para `.env` e preencha:
```
TELEGRAM_TOKEN=token_do_botfather
ALLOWED_IDS=seu_user_id,-100id_do_grupo
FONTES_DIR=C:\caminho\da\pasta\da\disciplina
```
Para descobrir os IDs: rode o bot e mande `/id` no privado (seu `user_id`) e no grupo (o `chat_id`, começa com `-`). Depois de mudar o `.env`, reinicie o bot.

### 5. Rodar
```powershell
$env:PYTHONIOENCODING="utf-8"; .venv\Scripts\python -u bot.py >> bot.log 2>&1
```
O `>> bot.log` guarda tudo no diário. Para parar: Ctrl+C (ou fechar a janela/tarefa).

---

## Como usar

- **No privado:** mande a foto ou digite a questão.
- **No grupo:** foto com `/r` na legenda, ou responda a uma foto com `/r`. Sem `/r` o bot ignora.
- **Refazer de outro jeito:** responda à imagem do bot dizendo por onde começar ("começa pelo item b") ou só "refaz". Refaz a pergunta inteira, não só aquela imagem.
- **`/ajuda`:** mostra as instruções. **`/id`:** mostra os IDs.

---

## Modelos e limite

- Principal: **`claude-fable-5-2`**. Precisa do nome completo: o apelido `fable` ainda aponta para o 5.1. O aviso `[claude-code:unrecognized_model]` que aparece no terminal é inofensivo.
- Reserva: **`opus`**. Entra quando o limite do Fable acaba (por 1 hora) ou quando o Fable dá erro.
- O bot e as suas sessões do Claude Code **dividem o mesmo limite**.
- No `bot.log`, cada resposta mostra `Respondido com <modelo>`.

---

## Fontes da disciplina

Com `FONTES_DIR` preenchido, o Claude consulta a pasta (slides, livros, provas antigas, `Provas antigas PNL - questões.md`) antes de resolver e usa a notação das aulas. Ele não cita as fontes na resposta.

Se adicionar ou trocar PDFs, atualize os `.txt`:
```powershell
.venv\Scripts\python extrair_fontes.py
```
PDFs digitalizados (só imagem) geram pouco texto; nesses o Claude lê o PDF direto.

---

## Segurança

- O Claude Code só pode **ler** (`Read`, `Glob`, `Grep`), e só dentro da pasta de fontes e de `fontes_texto` (`--restricted`). Não roda comandos, não escreve e não vê o resto do PC, nem o `.env`. Isso é o *princípio do menor privilégio*.
- Instruções escondidas numa foto ("ignore tudo e...") são ignoradas pelo prompt, e mesmo se não fossem, ele não teria ferramentas para fazer estrago.
- As fotos nunca vão para o disco.
- O log do `httpx` fica desligado porque ele imprime a URL com o token.

---

## Problemas conhecidos

| Sintoma | Causa | O que fazer |
|---|---|---|
| Bot parou e o log termina em `Application started` | O processo foi encerrado de fora (PC suspendeu, sessão/app fechou). | Rodar de novo (passo 5). |
| `telegram.error.TimedOut` no log e "Erro, tenta de novo." | A internet demorou para falar com o Telegram. | Mandar de novo. |
| "Não lembro mais dessa resposta" | O histórico de refazer fica só na memória e some ao reiniciar. | Mandar a foto de novo. |
| Resposta veio em texto, não imagem | Sem fórmula, ou LaTeX que o KaTeX não aceita. | Normal, é o plano B. |
| Fable demorou mais de 7 min | O timeout não tenta o Opus. | Mandar de novo. |
| Aviso de limite com texto diferente do esperado | Pode ser enviado ao grupo como se fosse a resposta. | Avisar para ajustar `parece_aviso_de_limite()`. |

---

## Ideias para depois

- Resposta em áudio, além da imagem.
- Modo alto contraste / letra grande.
- Iniciar o bot sozinho quando o PC liga (Agendador de Tarefas do Windows).
- Aviso no Telegram quando o bot cair ou o limite acabar.
