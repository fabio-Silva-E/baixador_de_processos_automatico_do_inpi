# INPI Busca

Aplicativo Windows para automatizar a pesquisa de processos de marcas no INPI, liberar o acesso às petições quando necessário, tratar o fluxo de CAPTCHA e baixar o PDF dos serviços 389 ou 394.

A versão documentada é a **1.4**. O uso deve ser feito somente com contas e processos autorizados, respeitando os termos do INPI e a legislação aplicável.

## Localização e conteúdo do release de teste

O release está em `dist/INPI_Busca_1.4_Teste.zip`. A pasta `dist/` contém os arquivos usados para gerar esse ZIP.

O ZIP contém:

```text
INPI_Busca_1.4_Teste/
├── inpi.exe
├── assets/
│   ├── solver_button.png
│   ├── modal_try_again.png
│   ├── botao_try_again.png
│   └── reload_button.png
├── processos.xlsx
└── credenciais.xlsx
```

O README do projeto está em revisão e não faz parte do ZIP. O arquivo `credenciais.xlsx` é um modelo vazio, apenas com os cabeçalhos. O arquivo `processos.xlsx` mantém a lista atual da pasta `dist/`; revise esses dados antes de compartilhar o pacote.

### Instruções para executar o release

1. Extraia todo o ZIP em uma pasta local, por exemplo `C:\INPI_Busca`.
2. Não separe `inpi.exe` da pasta `assets`.
3. Abra `inpi.exe`.
4. Nas quatro primeiras aberturas sem licença, o programa entra diretamente.
5. Na quinta abertura sem licença válida, aparece a tela de ativação.
### Preparação para executar os processos automatizados

Antes de iniciar a extração,deixe sempre a escala de exibição do windows em 100% e em 1080p, configure o sistema na ordem abaixo.

#### 1. Deixar o Monitor abas desligado

Ao abrir o sistema, deixe **Monitor abas: OFF**. Isso permite abrir e configurar as abas sem que o monitor as feche automaticamente.

<img src="docs/imagens/monitor off.png" width="520" alt="Monitor abas desligado">

#### 2. Abrir o site do INPI

Clique em **Abrir site INPI** e aguarde a abertura dos navegadores dos workers.

<img src="docs/imagens/abrir%20workes.png" width="520" alt="Botão para abrir o site do INPI">

#### 3. Adicionar a extensão Buster em cada aba

Instale ou ative a extensão **Buster em cada aba aberta**. Aguarde a extensão terminar de carregar antes de continuar.

<img src="docs/imagens/extensao_buster.png" width="520" alt="Extensão Buster ativa nas abas dos navegadores">

#### 4. Religar o Monitor abas

Depois que todas as abas estiverem com o Buster configurado, deixe **Monitor abas: ON**.

<img src="docs/imagens/04-monitor-abas-on.png" width="520" alt="Monitor abas ligado">

#### 5. Conectar uma VPN com IP nacional

Conecte uma VPN que forneça um **IP nacional** antes de iniciar o processamento.

<img src="docs/imagens/monitor%20on.png" width="520" alt="VPN conectada com IP nacional">

#### 6. Ajustar o fator de espera

Recomenda-se deixar o **fator de espera em 1.0** para reduzir bloqueios durante o acesso ao site.

<img src="docs/imagens/fator%20de%20espera.png" width="520" alt="Fator de espera configurado em 1.0">

#### 7. Iniciar a extração

Confira as configurações, preencha as planilhas e clique em **Iniciar extração**. Acompanhe o painel **Logs** e os PDFs gerados nas pastas dos workers.

<img src="docs/imagens/iniciar_extrçcao.png" width="520" alt="Botão para iniciar a extração">
O EXE é portátil, mas precisa de uma sessão Windows interativa. Não funciona em serviço, sessão bloqueada ou ambiente headless.

## Licença e limite de quatro aberturas

A autenticação existente foi mantida. A chave tem o formato:

```text
ID_DA_MAQUINA|AAAA-MM-DD|ASSINATURA
```

Ela é válida somente para a máquina indicada e até a data informada. A data é comparada com a data e hora atuais do computador.

### Arquivos de controle

Ficam em:

```text
%LOCALAPPDATA%\InpiBusca\sys.dat
%LOCALAPPDATA%\InpiBusca\aberturas.dat
```

- `sys.dat`: licença ativada.
- `aberturas.dat`: quantidade de vezes que o programa foi iniciado.
- O contador é incrementado a cada abertura, inclusive quando já existe licença.
- As aberturas de 1 a 4 são liberadas sem exigir chave.
- A partir da abertura 5, é necessária uma licença válida salva.
- Cancelar a ativação ou informar uma chave inválida encerra o aplicativo.
- Ativar uma licença não apaga o contador. Isso evita que a expiração da licença renove o teste.
- Reinstalar o EXE não zera o contador, porque ele fica fora da pasta do programa.

### Como ativar

1. Abra o programa quando o limite de quatro aberturas for atingido. Se a licença salva estiver expirada, a ativação será exigida nesse ponto.
2. Na tela **Ativação necessária**, copie o **ID de máquina**.
3. Envie esse ID ao responsável pela licença.
4. Receba a chave completa, sem alterar os separadores `|`.
5. Cole a chave no campo **Cole sua licença abaixo**.
6. Clique em **Ativar**.
7. Se a chave for aceita, o programa abre normalmente.

Uma chave de outra máquina, assinada de forma incorreta ou expirada será rejeitada.

### Testar o limite sem consumir as aberturas reais

No PowerShell, execute o comando abaixo dentro da pasta do release. Ele aponta apenas o processo do teste para uma pasta temporária e restaura a variável ao fechar:

```powershell
$localOriginal = $env:LOCALAPPDATA
$env:LOCALAPPDATA = Join-Path $env:TEMP "inpi-teste-licenca"
try {
    & ".\inpi.exe"
} finally {
    $env:LOCALAPPDATA = $localOriginal
}
```

Abra e feche o EXE quatro vezes pelo mesmo bloco. Na quinta execução, a tela de chave deve aparecer. Para recomeçar esse teste, feche o aplicativo e remova somente a pasta temporária `inpi-teste-licenca`.

## Pré-requisitos

Para usar o EXE:

- Windows 10 ou 11 de 64 bits.
- Sessão gráfica ativa e desbloqueada.
- Edge, Chrome ou Brave instalado nos caminhos padrão do Windows.
- Internet para acessar o INPI, o Google reCAPTCHA, a consulta de IP e, quando necessário, baixar o driver do navegador.
- Permissão para criar arquivos e pastas na pasta do EXE e em `%LOCALAPPDATA%`.
- Armazenamento suficiente para o EXE, perfis de navegador, logs e PDFs.

O Firefox não é usado pelo fluxo atual. O driver é resolvido pelo `undetected_chromedriver`; não é necessário instalar o ChromeDriver manualmente na versão atual.

O PyAutoGUI movimenta o mouse real e reconhece imagens na tela. Não use o computador para outras tarefas durante a extração. Resolução, escala de DPI, zoom e janelas sobrepostas podem afetar o reconhecimento.

O reconhecimento de imagem com o parâmetro `confidence` depende do `opencv-python`, incluído em `requirements.txt`.

## Instalação a partir do código-fonte

Recomendado: Python 3.12 de 64 bits.

No PowerShell, dentro da pasta do projeto:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe main.py
```

Não é necessário ativar o ambiente virtual para executar os comandos acima.

### Testes automatizados

```powershell
$plataformaOriginal = $env:QT_QPA_PLATFORM
$env:QT_QPA_PLATFORM = "offscreen"
try {
    .\.venv\Scripts\python.exe -m pytest -q -p no:cacheprovider
} finally {
    $env:QT_QPA_PLATFORM = $plataformaOriginal
}
```

A opção `-p no:cacheprovider` evita problemas com o `.pytest_cache` existente no projeto. Os testes cobrem funções de CAPTCHA com mocks, o contador de quatro aberturas, a aceitação e a expiração da licença.

### Gerar o EXE

```powershell
.\.venv\Scripts\python.exe -m PyInstaller --clean --noconfirm --onefile --windowed --collect-all selenium --collect-all undetected_chromedriver --collect-all a_selenium2df --collect-all PrettyColorPrinter --collect-all fitz --hidden-import tkinter --hidden-import tkinter.filedialog --hidden-import tkinter.messagebox --hidden-import tkinter.ttk --add-data "utils/renomear_pdfs.py;.\utils" --name inpi main.py
```

O resultado padrão é `dist/inpi.exe`. Para distribuir, copie esse EXE e a pasta `assets` para a mesma pasta. Inclua também as planilhas necessárias. O README do projeto fica fora do ZIP enquanto estiver em revisão.

Os arquivos `*.exe`, `build/`, `dist/` e `*.csv` estão ignorados pelo Git. Os CSVs existentes não são apagados; apenas deixam de aparecer como novos arquivos para versionamento.

## Preparação das planilhas

Feche o aplicativo antes de editar as planilhas. A lista de processos e as credenciais são carregadas na inicialização.

### Lista de processos

- Use a planilha ativa do arquivo.
- Selecione a lista pelo botão **Selecionar lista de processos** ou selecione a pasta que contém a lista e os PDFs.
- São aceitos `.xlsx`, `.xlsm` e `.csv`.
- Não é necessário criar `processos.xlsx` ao iniciar o aplicativo.
- Para Excel, use a planilha ativa e coloque `Numero_Processo` na célula `A1`.
- Informe os processos em `A2`, `A3`, etc.
- Valores vazios são ignorados.
- Duplicatas após remover espaços das extremidades são ignoradas.
- Processos já presentes em `processos_concluidos.txt` não voltam para a fila.
- Outras colunas são ignoradas.
- Formate a coluna como **texto** para preservar zeros e evitar notação científica.

Exemplo:

| Numero_Processo |
|-----------------|
| 123456789       |
| 987654321       |

Os números acima são apenas exemplos visuais. Use processos reais autorizados nos testes.

Ao selecionar um arquivo que ainda esteja fora de uma pasta de trabalho, o aplicativo cria uma pasta com o nome-base da lista e a move para lá. Os PDFs e `processos_concluidos.txt` ficam nessa pasta de trabalho.

### `credenciais.xlsx`

- A coluna A é o usuário e a coluna B é a senha.
- A leitura começa na linha 2.
- Linhas com usuário ou senha vazios são ignoradas.
- Os cabeçalhos não são validados, mas o modelo usa `Usuario` e `Senha`.
- Colunas extras são ignoradas.
- Formate as duas colunas como **texto**.

Exemplo da estrutura, sem preencher dados reais:

| Usuario | Senha |
|---------|-------|
|         |       |

A senha fica armazenada em texto plano. Proteja o arquivo com permissões restritas e não o envie no release.

A ordem das linhas importa: a interface guarda índices, não nomes. Reordenar as credenciais pode trocar o usuário associado a um worker. Não há validação de que cada worker use uma conta diferente.

## Uso passo a passo

1. Coloque a lista de processos em uma das pastas de categoria ou escolha a lista/pasta pela interface.
2. Preencha `credenciais/credenciais.xlsx`.
3. Abra `inpi.exe`.
4. Em **Navegador**, escolha Edge, Chrome ou Brave.
5. Em **Quantidade de Workers**, escolha de 1 a 4.
6. Selecione o usuário de cada worker ativo. O quarto login aparece apenas com quatro workers.
7. Ajuste os tempos e o fator de espera conforme necessário.
8. Clique em **Abrir site INPI** e depois em **Iniciar extração**.
9. Acompanhe o painel **Logs** e a coluna **Processos**.

A troca de navegador vale para novas aberturas. Feche e abra novamente os navegadores após alterar essa opção.

Não há botão de pausa ou parada conectado. O fechamento da janela é a forma de interromper a execução.

## Opções da interface

### Quantidade de workers

- Valores: 1 a 4.
- Padrão: 3.
- Cada worker tem navegador, fila, login e pasta de download próprios.
- Os processos são distribuídos entre os workers ativos de forma alternada.
- Mais workers aumentam o consumo de memória, CPU e rede e podem exigir contas distintas.

### Timeout CAPTCHA

- Valores: 30, 60, 120, 180 ou 300 segundos.
- Padrão: 120 segundos.
- Refere-se principalmente à espera pelo token do CAPTCHA, não ao tempo total do processo.

### Intervalo reload

- Valores: 1, 2, 3, 5, 8, 10, 15 ou 20 segundos.
- Padrão: 3 segundos.
- É usado após um CAPTCHA ser considerado travado por mais de 8 segundos. Não é um recarregamento periódico.

### Fator de espera

- Padrão: `0,3`.
- Opções na interface: `0,1` a `3,0`.
- Valores maiores deixam as pausas e timeouts base mais lentos.
- O código aceita valores entre `0,05` e `10,0`.
- O fator não altera todos os tempos fixos, como timeout do token, espera do botão de download e algumas esperas de rede.

Também é possível definir `INPI_FATOR_ESPERA` e as variáveis `INPI_DELAY_*` antes de iniciar o programa.

### Monitor de abas

- Ligado por padrão.
- Verifica as abas a cada 0,5 segundo.
- Fecha abas extras, preservando temporariamente a popup de liberação de petições.
- Pode ser desligado pelo botão **Monitor abas**.

### Monitor de datas de pesquisa

- O botão **Intervalo de alerta: configurar** define o intervalo em dias ou minutos.
- **Ativar monitor de datas** inicia `monitorar_datas.py` como processo separado.
- O monitor verifica `data/data.txt` uma vez por minuto e mostra um alerta do Windows quando uma data vence.
- O mesmo vencimento não é avisado repetidamente. Os avisos exibidos ficam registrados em `data/alertas_enviados.json`.
- O monitor continua ativo após fechar a janela principal. Para encerrá-lo, finalize o processo do aplicativo no Gerenciador de Tarefas.
- O registro de datas ocorre apenas para listas selecionadas dentro de `arquivos_de_oposicao/`.

### Reset de perfis

- O reset manual limpa os perfis existentes em `ui/chrome_profile`.
- Preserva `Preferences`, `Secure Preferences` e `Extensions`.
- Dados internos das extensões podem ser perdidos.
- Há também reset automático após 5.000 downloads contados, com pausa dos workers e reabertura do navegador atual.

Use o reset quando houver erro de sessão, perfil corrompido ou comportamento inconsistente do navegador.

## Fluxo de cada processo

1. O worker garante o login no INPI.
2. Acessa a pesquisa por número de processo.
3. Preenche `NumPedido` e envia.
4. Abre o detalhe do processo.
5. Verifica os serviços presentes.
6. Continua somente se houver serviço **389** ou **394**.
7. Interrompe se houver qualquer bloqueador: **161, 304, 414, 530, 301, 303, 305, 401 ou 507**.
8. Se o acesso às petições estiver restrito, abre a popup **Finalidade do Acesso**, marca o aceite e envia.
9. Executa o fluxo de CAPTCHA e download.
10. Renomeia e salva no máximo um PDF elegível para o processo.
11. Registra o resultado e passa ao próximo processo da fila.

O programa aceita automaticamente o termo apresentado na popup de petições. Utilize essa automação apenas quando essa aceitação for autorizada.

## Saída e arquivos gerados

### Categorias de listas

As pastas abaixo são criadas automaticamente junto ao aplicativo. A categoria é detectada pelo local da lista ou pasta selecionada:

| Pasta | Filtro aplicado | Botão de registro | Nome da pasta arquivada |
|---|---|---|---|
| `arquivos_semanais/` | Padrão, serviços 389/394 | **Registrar pesquisa** | `pdfs_RPI_<número>_petições` |
| `arquivos_de_prorrogacao/` | LOGOS, serviços 389/394 com bloqueadores | **Registrar pesquisa** | `pdfs_RPI_<número>_prorrogacao` |
| `arquivos_de_oposicao/` | Serviço 332 | **Registrar data da pesquisa** | Arquivo de PDFs com data e sufixo `oposicoes` |

Os dois primeiros botões arquivam a pasta `pdfs` sem registrar uma data. Em oposição, o botão registra a data em `data/data.txt` e arquiva os PDFs.

### PDFs

```text
<pasta_de_trabalho>/pdfs/worker_1/<numero>.pdf
<pasta_de_trabalho>/pdfs/worker_2/<numero>.pdf
<pasta_de_trabalho>/pdfs/worker_3/<numero>.pdf
<pasta_de_trabalho>/pdfs/worker_4/<numero>.pdf
```

O nome mantém somente caracteres alfanuméricos. Se o arquivo já existir, é acrescentado um sufixo de data e hora.

### Processos concluídos

```text
processos_concluidos.txt
```

Contém um número por linha. Um processo é marcado como concluído inclusive quando:

- o PDF foi baixado;
- a pesquisa não retornou resultado;
- o serviço é bloqueador ou não é elegível.

Portanto, **concluído não significa necessariamente PDF baixado**. Confira a pasta `pdfs` e o painel de logs.

### Configuração e estado

| Arquivo ou pasta | Finalidade |
|------------------|------------|
| `configuracoes/config_ui.txt` | Usuários selecionados, timeout, reload, navegador, workers e fator de espera. Salvo ao fechar. |
| `configuracoes/window_pos.txt` | Última posição da janela. |
| `configuracoes/lista_processos_selecionada.txt` | Caminho da lista selecionada. |
| `credenciais/credenciais.xlsx` | Credenciais usadas pelos workers. |
| `config_logs/` | Logs e configurações auxiliares, incluindo intervalo do monitor. |
| `data/data.txt` | Datas registradas para listas de oposição. |
| `data/alertas_enviados.json` | Controle de alertas já mostrados pelo monitor. |
| `processos_concluidos.txt` | Histórico local de processos encerrados. |
| `<pasta_de_trabalho>/pdfs/` | PDFs baixados por worker. |
| `ui/chrome_profile/` | Perfis dos navegadores. |
| `ui/firefox_profile/` | Pasta criada pelo código, embora o Firefox não seja usado. |
| `config_logs/crash.log` | Erros do aplicativo e do Qt, com rotação de 5 MB e até 3 backups. |
| `config_logs/faulthandler.log` | Dump de falhas nativas. |
| `config_logs/fatal_dump.log` | Falhas nativas acumuladas. |

Alguns arquivos de estado e log usam o diretório de trabalho atual, não necessariamente a pasta do EXE. Sempre inicie o programa pela pasta do release para manter os arquivos organizados.

## Testes manuais recomendados

Faça os testes com conta de teste e um lote pequeno.

### Licença

- [ ] Quatro aberturas sem chave entram normalmente.
- [ ] A quinta abertura mostra a tela de ativação.
- [ ] Cancelar a tela encerra o aplicativo.
- [ ] Chave inválida é rejeitada.
- [ ] Chave de outra máquina é rejeitada.
- [ ] Chave válida é salva e libera as aberturas seguintes.
- [ ] Licença expirada exige ativação após o limite de quatro aberturas.

Use a pasta temporária descrita acima para não alterar a licença real.

### Carga de dados

- [ ] `processos.xlsx` com cabeçalho exato carrega os números.
- [ ] Espaços nas extremidades são removidos.
- [ ] Duplicatas não entram duas vezes na fila.
- [ ] Processos concluídos não são reprocessados.
- [ ] `credenciais.xlsx` preenche os seletores de usuário.
- [ ] Linhas sem usuário ou senha são ignoradas.

### Navegadores e workers

- [ ] Edge, Chrome e Brave abrem com um worker.
- [ ] A quantidade de workers é respeitada.
- [ ] Com quatro workers, o quarto login aparece.
- [ ] Trocar de navegador e reabrir os navegadores usa o novo navegador.
- [ ] O reset de perfis funciona sem apagar extensões.

### Fluxo do INPI

- [ ] Processo com serviço 389 gera PDF.
- [ ] Processo com serviço 394 gera PDF.
- [ ] Processo com bloqueio é encerrado sem PDF.
- [ ] Processo sem serviço elegível é encerrado sem PDF.
- [ ] Pesquisa sem resultado é registrada como concluída.
- [ ] Popup de petições é detectada e aceita.
- [ ] CAPTCHA é processado.
- [ ] Timeout e reload funcionam em conexão lenta.
- [ ] Download interrompido é tratado.
- [ ] Queda de rede provoca nova tentativa ou reinício de sessão.
- [ ] PDF preexistente não é sobrescrito sem sufixo.
- [ ] Fechar a janela encerra os navegadores.

### Persistência

- [ ] Fechar e reabrir mantém as configurações.
- [ ] A posição da janela é restaurada.
- [ ] Os processos concluídos não voltam automaticamente.
- [ ] Os PDFs continuam nas pastas dos workers.

## Solução de problemas

### O programa pede chave na quinta abertura

É o comportamento esperado. Ative uma licença válida ou refaça o teste em uma pasta temporária isolada.

### Licença inválida ou expirada

Confira se a chave não foi cortada, se contém os dois separadores `|` e se pertence ao ID de máquina exibido. Solicite uma nova chave ao responsável se a validade terminou.

### O navegador não abre

- Confirme Edge, Chrome ou Brave instalado.
- Feche outras execuções do aplicativo.
- Verifique a conexão com a internet.
- Tente o reset de perfis.
- Consulte `crash.log` e `fatal_dump.log`.

### CAPTCHA não é reconhecido

- Mantenha a sessão Windows desbloqueada.
- Não mova o mouse nem abra janelas sobre os navegadores.
- Confira que a pasta `assets` está ao lado do EXE.
- Verifique escala de DPI e resolução.
- Aumente o timeout e o intervalo de reload.
- Use o reset de perfis se o navegador estiver com sessão inconsistente.

### O processo foi concluído, mas não há PDF

Verifique o painel de logs. O histórico também marca processos sem resultado, com serviço bloqueador ou sem serviço 389/394. Confira a pasta do worker correspondente.

### O login não é aceito

- Confira usuário e senha na planilha.
- Formate as células como texto.
- Verifique se a conta tem acesso ao recurso de petições.
- Confira se a ordem das credenciais não foi alterada.
- Encerre outras sessões que possam estar usando a mesma conta.

### Duas execuções disputam os mesmos perfis

O código atual não chama o mutex de instância única antes da inicialização. Feche todas as execuções antes de abrir outra. Não execute duas cópias do EXE na mesma pasta simultaneamente.

### O IP ou a VPN não mudam

O painel consulta o IP, mas não possui troca de VPN conectada à interface. A conexão VPN deve ser gerenciada externamente.

## Observações e adendos de funcionamento

Espaço reservado para edição. Registre abaixo as observações e os adendos de como o funcionamento deve ser executado.

- Observação:
- Adendo:
- Como deve ser feito:

## Limitações conhecidas

- A automação depende da estrutura atual do site do INPI e pode quebrar se ele mudar.
- São no máximo duas tentativas por processo; quedas de rede podem alongar bastante a execução.
- O solver clica em imagens de CAPTCHA, mas não contém um algoritmo próprio para resolver desafios.
- `reload_button.png` é mantido por organização, mas o reload atual é feito pelo DOM do navegador.
- Clicar na lista de processos não seleciona um item para busca individual.
- Digitar um número no campo de processo não inicia uma busca individual; a extração usa a fila da planilha.
- O contador **Processos extraídos** inclui conclusões sem PDF.
- Algumas mensagens da interface usam a palavra “Chrome” mesmo quando Edge ou Brave está selecionado.
- O painel **Logs** mostra eventos selecionados e limita a exibição a 150 blocos; não é o log completo.
- Não há botão de pausa ou parada.
- Não há troca automática de VPN.
- Credenciais, números de processos, PDFs, perfis e logs podem conter dados sensíveis.

## Organização do projeto

```text
.
├── main.py                    # Inicialização e verificacao de licenca
├── config/
│   ├── paths.py               # Pastas, planilhas e assets
│   └── settings.py            # URLs, tempos e fator de espera
├── core/
│   ├── licenca.py             # Chave, maquina e contador de aberturas
│   ├── captcha_manager.py     # CAPTCHA e solver por imagem
│   ├── download_manager.py    # Espera e renomeacao dos PDFs
│   ├── login_manager.py       # Login e acesso as peticoes
│   ├── perfil_manager.py      # Reset dos perfis
│   ├── processo_manager.py    # Pesquisa e fluxo do processo
│   ├── selenium_controller.py # Navegadores e abas
│   └── worker_manager.py      # Filas e conclusao dos workers
├── ui/
│   ├── app.py                 # Interface principal
│   ├── licenca_ui.py          # Ativacao e limite de aberturas
│   └── vpn_manager.py         # Consulta de IP
├── utils/log_utils.py
├── assets/                    # Imagens usadas pelo aplicativo
├── test/                      # Testes automatizados
├── requirements.txt
└── README.md
```

## Segurança e cuidado com dados

- Não compartilhe `credenciais.xlsx`, `sys.dat`, perfis de navegador ou logs.
- Não inclua credenciais reais no ZIP do release.
- Use pastas com permissões restritas.
- Faça backup de `processos_concluidos.txt` antes de grandes lotes.
- O contador de aberturas é um controle local de teste, não um sistema de licenciamento à prova de adulteração.
- Use a automação somente em escopo autorizado e respeite os termos do INPI.
