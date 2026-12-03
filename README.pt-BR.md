<p align="center">
  <a href="README.ja.md">日本語</a> | <a href="README.zh.md">中文</a> | <a href="README.es.md">Español</a> | <a href="README.fr.md">Français</a> | <a href="README.hi.md">हिन्दी</a> | <a href="README.it.md">Italiano</a> | <a href="README.md">English</a>
</p>

<p align="center">
  <img src="https://raw.githubusercontent.com/mcp-tool-shop-org/brand/main/logos/escape-the-valley/readme.png" width="400" alt="Ledger Trail: Escape the Valley">
</p>

<p align="center">
  <a href="https://github.com/mcp-tool-shop-org/escape-the-valley/actions"><img src="https://github.com/mcp-tool-shop-org/escape-the-valley/workflows/CI/badge.svg" alt="CI"></a>
  <a href="https://pypi.org/project/escape-the-valley/"><img src="https://img.shields.io/pypi/v/escape-the-valley" alt="PyPI"></a>
  <img src="https://img.shields.io/badge/license-MIT-blue" alt="MIT License">
  <a href="https://mcp-tool-shop-org.github.io/escape-the-valley/"><img src="https://img.shields.io/badge/Landing_Page-live-blue" alt="Landing Page"></a>
</p>

<p align="center">
  <em>A survival game where the trail is the teacher and the ledger keeps you honest.</em>
</p>

---

## O que é isto?

Escape the Valley é um jogo de sobrevivência no estilo Oregon Trail que roda no seu terminal. Lidere um grupo de colonos por uma região selvagem gerada proceduralmente. Gerencie comida, água, condição da carroça e moral enquanto enfrenta eventos, perigos e decisões difíceis.

Um Mestre de Jogo de IA opcional (alimentado por Ollama) narra sua jornada com três vozes distintas para contar histórias. Um livro de registro XRPL Testnet opcional rastreia suas mudanças de suprimentos como recibos na blockchain — prova de que você sobreviveu ou prova de que tentou.

## O que há de novo

**1.3.5** — Salvar no meio de um evento trail ou durante a configuração interrompida de um XRPL permite retomar o processo de forma limpa, a partir do ponto em que foi interrompido. A interface TUI em tela cheia corrige problemas de renderização de sobreposições, bordas de foco em terminais estreitos, mapas de ramificação de rotas e o layout da barra inferior, enquanto `trail status` melhora a formatação em terminais estreitos e a legibilidade em terminais com fundo claro. As páginas do manual agora compartilham um tema unificado, claro e escuro, e `npx @mcptoolshop/escape-the-valley` inicia o binário v1.3.5.

**1.3.4** — As limpezas de XRPL Testnet não transformam mais um salvamento antigo honesto em um `FAIL`: `trail ledger proof` relata `INCONCLUSIVE` e nomeia a conta ausente quando o Testnet foi redefinido (enquanto os salvamentos cujos cálculos ou anotações próprios não concordam ainda relatam `FAIL`), e `trail ledger reconcile` / `trail ledger wallet` explicam a redefinição em vez de tentar novamente cegamente. Os prompts de acampamento CLI clássicos agora aceitam nomes de ações e prefixos inequívocos, juntamente com números (#22), `trail status` exibe equipamentos estendidos (#23, #106), importar `escape_the_valley.cli` não reconfigura mais `stdio` no momento da importação (#27, #105) e os binários de lançamento do Linux são construídos em `ubuntu:22.04` com um limite `GLIBC <= 2.35` verificado.

**1.3.3** — Recarregar um salvamento em uma bifurcação agora o coloca de volta no acampamento, onde você parou, para que uma execução recarregada seja a mesma de uma que você nunca fechou (#41). Cada morte agora é relatada com sua causa, incluindo mortes durante o descanso, caça, reparo, racionamento forçado ou devido a um ferimento de evento; elas chegam ao Registro da Trilha, estatísticas e à memória do Mestre do Jogo (#42).

**1.3.2** — O resfriamento por `event_id` (`N=4`) impede que o mesmo esqueleto de evento se repita em turnos consecutivos ou quase consecutivos (#21; 1.3.1 → 1.3.2 move os eventos após a repetição, para que uma execução salva em 1.3.1 continue de forma diferente após a atualização para 1.3.2 porque os eventos se movem. Dentro de uma versão, a mesma semente e as mesmas escolhas produzem a mesma execução). O painel de resultados CLI com GM desligado renderiza o resumo de fallback uma vez (#20), as dicas de escolha removem a pontuação dupla final e `1 mile remaining.` usa gramática singular. Arquivos `.trail/secrets.json` corrompidos são colocados em quarentena antes da reescrita (#31.7). A saída `THIRD_PARTY_NOTICES*.txt` e `trail licenses` é normalizada para LF em todas as plataformas, e o CI verifica a integridade da licença fornecida em relação ao arquivo python-build-standalone baixado (#31.1, #31.2, #31.3, #31.5).

**1.3.1** — As execuções CLI (`trail new` / `trail continue`) agora emitem cartões de memória e a causa canônica da morte, como o TUI (`trail stats`, dias de morte no Registro da Trilha e resumos de memória do GM funcionam em ambos os modos). O TUI Abandon Cargo relata o carregamento real descartado. Os prompts de rota de bifurcação não consomem mais um turno de manutenção da carroça ou resfriamento da válvula de escape. As execuções repetidas na mesma semente obtêm `run_id`s distintos para as anotações XRPL. Os binários GitHub Release / `npx` agora incluem `xrpl-py`. A saída do Windows em pipe (`cp1252`) não causa mais falhas em caracteres Rich de desenho de caixa (#19).

**1.3.0** — Quatro finais que você realmente pode alcançar, incluindo o de sobrevivente experiente. A carroça é uma ameaça, não o jogo inteiro. O início do inverno retarda um ano marcado. As travessias do deserto evitam a areia. A caça indica quem se machucou. `npx @mcptoolshop/escape-the-valley` inicia o binário v1.3.0 (estava preso no artefato morto v1.1.1 GitHub).

**1.2.1** — A roda PyPI realmente é carregada (Metadata-Version 2.3). O mesmo produto da 1.2.0.

**1.2.0** — Os binários GitHub Release são lançados (biblioteca de eventos + folha de estilo incluídas; as asserções de fumaça `--help` e ≥200 eventos). `trail ledger proof` audita o salvamento carregado. O TUI mostra semente/doutrina/reviravoltas/moral; `c` alterna o ritmo; o menu do livro de registro `R` comprova este salvamento. O HUD é legível em 80×24 e 120×30.

**1.1.1** — `pip install "escape-the-valley[voice]"` realmente é instalado (o extra estava fixado em um pacote não publicado). O binário PyInstaller não inclui mais o extra de voz.

**1.1.0** — narração em streaming, finais graduados, eventos que podem ferir, prova de reconciliação no livro de registro, artefatos de execução.

Os binários anexados aos lançamentos v1.1.0 e v1.1.1 GitHub não são iniciados (uma importação relativa no ponto de entrada congelado). Use `pip install escape-the-valley` ou o binário v1.2.0+ GitHub / o iniciador `npx`.

## Início Rápido

```bash
pip install escape-the-valley

# Zero-prerequisite npm launcher (GitHub v1.3.5 binary; v1.1.0 and v1.1.1
# artifacts do not start):
#   npx @mcptoolshop/escape-the-valley tui --seed 42

# Launch the full-screen TUI (recommended)
trail tui --seed 42

# Resume a saved game
trail tui --continue

# Spoken voice (opt-in; needs pip install "escape-the-valley[voice]").
# AI narration is already on by default when Ollama is running;
# pass --gm-off to disable the GM. --voice does not turn the GM on.
trail tui --seed 42 --voice

# With voice pacing control
trail tui --seed 42 --voice --voice-pace slow

# Without AI narration (deterministic mode; same seed and choices give the same run in this version)
trail tui --seed 42 --gm-off

# Use a specific Ollama model
trail tui --seed 42 --model mistral
```

## Como Jogar

A cada turno, você escolhe uma ação no acampamento:

| Ação | O que ela faz |
|--------|-------------|
| **Travel** | Mova-se em direção à saída do vale. Custa comida e água. Risco de avaria e eventos. |
| **Rest** | Cure o grupo, recupere a moral. Custa suprimentos, mas não há progresso. |
| **Hunt** | Gaste munição para ter uma chance de obter comida. Melhor em florestas e planícies. |
| **Repair** | Gaste uma peça sobressalente para consertar a carroça. Essencial para a sobrevivência. |

**Eventos** interrompem a viagem com escolhas (A/B/C). Escolhas cautelosas são mais seguras, mas custam tempo. Escolhas ousadas são mais rápidas, mas arriscadas. Não há uma resposta sempre correta.

**A carroça é tudo.** Se ela quebrar e não houver peças, a execução termina. Mantenha-a acima de metade da condição e faça janelas de manutenção (descanse e, em seguida, repare) para obter resistência temporária à avaria.

**Ritmo** controla a velocidade em relação à segurança. O ritmo constante é o padrão. O ritmo acelerado cobre mais terreno, mas consome mais suprimentos e quebra as carroças mais rapidamente.

**Válvulas de escape** (racionamento forçado, reparo desesperado, abandono de carga) existem para emergências. Elas têm efeitos colaterais e resfriamentos — são o último recurso, não estratégias.

Para dicas mais detalhadas, consulte o [Guia de Sobrevivência](https://mcp-tool-shop-org.github.io/escape-the-valley/handbook/survival-guide/).

## Perfis do GM

O narrador de IA molda o tom, não a mecânica. Todos os três perfis jogam o mesmo jogo.

- **Chronicler** — Sóbrio, prático, simples. Folclore mínimo. Relata o que aconteceu.
- **Fireside** — Narrador sério de histórias ao redor da fogueira. Momentos sutis e estranhos. O padrão.
- **Lantern-Bearer** — Estranho e liminar, mas ainda assim ancorado em consequências. O diferente.

Definido com `--gm-profile`: `trail tui --gm-profile lantern`

## Suprimentos

O jogo rastreia 12 tipos de recursos em duas categorias:

**Consumíveis:** comida, água, lenha, medicamentos, sal, munição, óleo de lanterna, tecido

**Equipamento:** peças, corda, ferramentas, botas

Os 5 suprimentos principais (comida, água, medicamentos, munição, peças) são os mais críticos. Suprimentos adicionais, como lenha, sal, óleo de lanterna e tecido, adicionam profundidade: a lenha alimenta os acampamentos noturnos, o sal evita que os alimentos estraguem, o óleo de lanterna permite viagens noturnas mais seguras e o tecido remenda o equipamento e a cobertura da carroça.

## Ledger Backpack (Opcional)

O Ledger Backpack rastreia seus 5 suprimentos principais (comida, água, medicamentos, munição, peças) como tokens no XRPL Testnet. Cada ponto de controle da cidade registra um recibo de assentamento na cadeia. No final da sua jornada, seu trail inclui IDs de transação que qualquer pessoa pode consultar no Testnet, até que seja redefinido: o Testnet é redefinido de tempos em tempos, o que exclui todas as contas nele. Após uma redefinição, `trail ledger proof` em um arquivo salvo mais antigo relata INCONCLUSIVE e nomeia a conta ausente; a redefinição por si só nunca faz com que ele relate FAIL ([manual](https://mcp-tool-shop-org.github.io/escape-the-valley/handbook/xrpl-ledger/#when-the-testnet-is-reset)).

Completamente opcional. O jogo funciona da mesma forma com ele desativado (o padrão). Ative-o a partir do menu L na TUI ou via CLI:

```bash
trail ledger enable
trail ledger status
trail ledger reconcile  # retry failed settlements
trail ledger proof      # PASS / FAIL / INCONCLUSIVE on this save
```

Na TUI, **L** abre o menu do livro-razão; com a mochila ativada, **R** verifica este arquivo salvo (os mesmos resultados). Não descansa.

Incluído no binário `npx` / GitHub Release; para instalações `pip`, execute `pip install "escape-the-valley[xrpl]"` (ou `pip install -e ".[xrpl]"`) para a dependência `xrpl-py`.

## Comandos

| Comando | Descrição |
|---------|-------------|
| `trail tui` | Inicia a interface Textual em tela cheia |
| `trail new` | Inicia uma nova jornada (modo CLI clássico) |
| `trail play` | Continua uma jornada salva (modo CLI clássico) |
| `trail status` | Mostra o grupo, a carroça e os suprimentos |
| `trail journal` | Mostra as entradas recentes do diário |
| `trail self-check` | Verifica a saúde do ambiente do jogo |
| `trail version` | Mostra a versão |
| `trail licenses` | Mostra a licença e os avisos de terceiros (ou `trail --licenses`) |
| `trail ledger status` | Mostra o status da mochila |
| `trail ledger enable` | Ativa a mochila XRPL |
| `trail ledger disable` | Desativa a mochila XRPL |
| `trail ledger settle` | Define manualmente um ponto de controle |
| `trail ledger reconcile` | Repete os assentamentos com falha |
| `trail ledger proof` | Verifica o arquivo salvo carregado (PASS/FAIL/INCONCLUSIVE) |
| `trail ledger wallet` | Mostra os detalhes da carteira |
| `trail stats` | Mostra as estatísticas da jornada e os cartões de memória (suporta `--json`, `--gm`) |
| `trail postcard` | Imprime o cartão postal do final da jornada (suporta `--save`) |
| `trail parcel send <addr> <supply> <amount>` | Envia suprimentos para outro viajante |
| `trail parcel list` | Lista os pacotes recebidos |
| `trail parcel accept <id>` | Aceita um pacote pendente |
| `trail parcel sent` | Lista os pacotes que você enviou |
| `trail wallet share` | Imprime o endereço da sua carteira para negociação |

## Alertas de aviso

Por padrão, o jogo exibe avisos detalhados para ajudar os novos jogadores a identificar o perigo no início. Jogadores experientes podem alternar para o modo mínimo, que exibe apenas avisos de alerta máximo (ameaças críticas de última hora):

```bash
trail tui --callouts minimal
trail new --callouts minimal
```

## Solução de problemas

**Se algo parecer errado, execute `trail self-check` primeiro.** Ele relata se Ollama está acessível, se o seu arquivo salvo é carregado e qual modelo está instalado. Problemas comuns e como resolvê-los:

| Sintoma | Causa | Solução |
|---------|-------|-----|
| **Generic / no narration** | Ollama não está em execução (o GM é opcional e faz fallback, nunca danifica) | Inicie Ollama (`ollama serve`) ou jogue de forma determinística com `--gm-off`. Execute `trail self-check` para confirmar. |
| **Livro-razão pendente / assentamento com falha** | XRPL Testnet é uma rede de teste pública e, às vezes, é instável | `trail ledger reconcile` repete os assentamentos com falha; execute-o novamente quando a rede se recuperar. Os suprimentos estão corretos localmente, de qualquer forma. |
| **"Não está no XRPL Testnet"** | O Testnet foi redefinido, o que exclui todas as contas nele | Não há nada de errado com o seu arquivo salvo, e os suprimentos estão corretos localmente. A verificação lê INCONCLUSIVE, e a reconciliação não consegue se estabelecer nas contas antigas. |
| **Save won't resume** | Lançado de um diretório de trabalho diferente, ou `.trail/run.json` foi truncado durante a gravação | Confirme se você está na pasta onde iniciou a jornada (os arquivos salvos estão em `.trail/run.json`). Se estiver corrompido, o mecanismo coloca `.trail/run.json.corrupt-<timestamp>` em quarentena antes de recusá-lo; recupere-se desse backup ou inicie uma nova jornada a partir de uma semente. |

A primeira rodada narrada carrega o modelo e pode levar de 10 a 30 segundos — isso é normal, não é uma travada. Detalhes completos: [Manual de solução de problemas](https://mcp-tool-shop-org.github.io/escape-the-valley/handbook/troubleshooting/).

## Requisitos

- **PyPI (`pip install escape-the-valley`):** Python 3.11+ (mais extras opcionais `[xrpl]` ou `[voice]`)
- **Lançador autônomo / npm (`npx @mcptoolshop/escape-the-valley`):** Node.js 18+ (baixa o binário GitHub Release pré-compilado com `xrpl-py` incluído; não é necessária a instalação de Python, enquanto `--voice` requer uma instalação de `pip`)
- **Ollama** (opcional, narração de IA local)

## Segurança

Sem telemetria. Sem contas. A narração do GM está ativada por padrão (HTTP para Ollama local); passe `--gm-off` para desativar. XRPL está desativado até `trail ledger enable` (somente Testnet). A voz é opcional (`--voice`). Consulte [SECURITY.md](SECURITY.md) para o modelo de ameaças completo.

## Licença

MIT — execute `trail licenses` (ou `trail --licenses`) para visualizar a licença do jogo e os avisos de dependências de terceiros (também anexados a cada GitHub Release, um arquivo por plataforma: `THIRD_PARTY_NOTICES-<os>-<arch>.txt`).

Criado por <a href="https://mcp-tool-shop.github.io/">MCP Tool Shop</a>
