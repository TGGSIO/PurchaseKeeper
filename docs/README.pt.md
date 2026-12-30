<p align="center"><img src="logo.png" width="120" alt=""></p>

<h1 align="center">PurchaseKeeper</h1>

<p align="center">Solte uma fatura, e o app arquiva a compra, o preço e a garantia.<br>Um app gratuito para Windows e Mac. Sem anúncios e sem conta.</p>

<p align="center">
  <a href="https://github.com/TGGSIO/PurchaseKeeper/releases/latest"><img src="images/pt/button-windows.svg" height="46" alt="Baixar para Windows"></a>
  &nbsp;
  <a href="https://github.com/TGGSIO/PurchaseKeeper/releases/latest"><img src="images/pt/button-mac.svg" height="46" alt="Baixar para Mac"></a>
</p>

<p align="center"><a href="https://github.com/TGGSIO/PurchaseKeeper/releases/tag/v3.6.0-rust-beta">Versão em Rust para Windows (beta)</a></p>

<p align="center">
  <a href="https://github.com/TGGSIO/PurchaseKeeper/releases/latest"><img src="https://img.shields.io/github/v/release/TGGSIO/PurchaseKeeper?color=0071e3&amp;style=flat-square&amp;labelColor=3a3a3c&amp;label=version" alt="versão"></a>
  <a href="../LICENSE"><img src="https://img.shields.io/badge/_-MIT-0071e3?color=0071e3&amp;style=flat-square&amp;labelColor=3a3a3c&amp;label=license" alt="licença MIT"></a>
</p>

<p align="center"><a href="../README.md">English</a> · <a href="README.fr.md">Français</a> · <a href="README.es.md">Español</a> · <a href="README.de.md">Deutsch</a> · <a href="README.it.md">Italiano</a> · <b>Português</b> · <a href="README.nl.md">Nederlands</a> · <a href="README.pl.md">Polski</a> · <a href="README.tr.md">Türkçe</a> · <a href="README.ru.md">Русский</a> · <a href="README.uk.md">Українська</a> · <a href="README.ar.md">العربية</a>‎ · <a href="README.fa.md">فارسی</a>‎ · <a href="README.ur.md">اردو</a>‎ · <a href="README.hi.md">हिन्दी</a> · <a href="README.bn.md">বাংলা</a> · <a href="README.ta.md">தமிழ்</a> · <a href="README.zh.md">简体中文</a> · <a href="README.ja.md">日本語</a> · <a href="README.ko.md">한국어</a> · <a href="README.vi.md">Tiếng Việt</a> · <a href="README.th.md">ไทย</a> · <a href="README.id.md">Bahasa Indonesia</a> · <a href="README.tl.md">Filipino</a> · <a href="README.sw.md">Kiswahili</a></p>

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="images/pt/demo-sombre.webp">
    <img src="images/pt/demo.webp" width="820" alt="Uma fatura solta na janela: a compra é criada com o preço e a garantia">
  </picture>
</p>

## Sumário

- [Apresentação](#apresentação)
- [Funções](#funções)
- [Instalação](#instalação)
- [Guia de uso](#guia-de-uso)
- [Configurações](#configurações)
- [Formatos](#formatos)
- [Solução de problemas](#solução-de-problemas)
- [Privacidade e segurança](#privacidade-e-segurança)
- [Perguntas](#perguntas)
- [Para desenvolvedores](#para-desenvolvedores)
- [Relatar um problema](#relatar-um-problema)
- [Apoiar o projeto](#apoiar-o-projeto)
- [Agradecimentos](#agradecimentos)
- [Licença e aviso legal](#licença-e-aviso-legal)

## Apresentação

O PurchaseKeeper guarda o que você compra: o objeto, a fatura, as fotos, a garantia e o preço. Você solta uma fatura na janela, o app lê e cria a compra. Tudo acontece em uma só janela, e não há mais nada para instalar.

- **Automático**: loja, data, itens, preços e número do pedido são lidos na fatura e conferidos até o centavo.
- **Cuidadoso**: se algo não bate, nada é salvo. O app mostra o que você deve verificar.
- **Privado**: tudo fica no seu computador, criptografado com a sua senha.
- **Gratuito e aberto**: sem anúncios, sem conta, sem versão paga. Todo o código está aqui.
- **25 idiomas**: do português e do inglês ao árabe, hindi, chinês e japonês. A lista completa está no topo desta página.

### Novidades da versão 3.6

- O app está disponível em **25 idiomas**.
- Em árabe, persa e urdu, a janela inteira é lida da direita para a esquerda.
- Nos arquivos PDF, os títulos e os valores se destacam melhor.

A lista de mudanças de cada versão está na [página de versões](https://github.com/TGGSIO/PurchaseKeeper/releases/latest).

## Funções

| Notas fiscais | |
|---|---|
| Arquivos | PDF, JPG e PNG, inclusive fotos e capturas de tela (o reconhecimento de texto funciona sem internet) |
| Vários itens | Uma compra por item, com o frete e os descontos divididos entre eles |
| Várias faturas | Um arquivo que contém mais de uma é separado |
| Verificações | Total, datas, duplicatas. Um valor duvidoso é contornado em laranja |
| Pedidos de marketplaces | A captura de tela de um pedido do AliExpress serve quando não há fatura de verdade |

| Compras e garantias | |
|---|---|
| Compras | Busca, filtros, lista ou cartões, fotos, números de série |
| Garantias | Data final de cada objeto, e as que terminam logo na página inicial |
| Lembrete | Uma notificação antes do fim de uma garantia, mesmo com o app fechado |
| Consertos | Um dossiê para cada defeito, com o histórico e os documentos |
| Dossiê do defeito | A mensagem para a loja, a foto e a fatura em um só PDF |
| Dossiê do seguro | Um PDF com seus objetos, preços, fotos, números de série e faturas originais. Senha opcional |
| Gastos | Por mês e por categoria, comparados com o ano anterior, exportados para CSV ou Excel |

| O app | |
|---|---|
| Segurança | Senha, criptografia, chave de recuperação |
| Backup | Automático a cada início, toda semana em outro disco, ou completo em um só arquivo |
| Aparência | Claro, escuro ou como o seu computador |
| Idiomas | 25, e você pode mudar quando quiser |
| Atualizações | Avisadas quando o app inicia |

## Instalação

| Computador | Arquivo | Você precisa de |
|---|---|---|
| Windows | `PurchaseKeeper.exe` | Windows 10 ou 11 (64 bits) |
| Mac com chip Apple (M1 ou mais recente) | `PurchaseKeeper_v3.6.0_Mac_Apple.dmg` | macOS 15 ou mais recente |
| Mac com processador Intel | `PurchaseKeeper_v3.6.0_Mac_Intel.dmg` | macOS 15 ou mais recente |

Todos os arquivos estão na [página de versões](https://github.com/TGGSIO/PurchaseKeeper/releases/latest).

### Windows

1. Baixe o arquivo, coloque-o na pasta que quiser e abra. Não há nada para instalar.
2. Escolha uma senha e anote a chave de recuperação.

> **"O Windows protegeu o computador"?** É normal: o app não é assinado, porque um certificado custa dinheiro todo ano. Clique em "Mais informações" e depois em "Executar assim mesmo".

### Mac

1. Veja qual é o seu Mac: menu Apple, "Sobre Este Mac".
2. Baixe o arquivo correspondente e abra-o.
3. Arraste o PurchaseKeeper para Aplicativos e abra-o a partir dessa pasta.
4. O macOS bloqueia na primeira vez, porque o app não é assinado pela Apple. Abra Ajustes do Sistema, "Privacidade e Segurança", role para baixo e clique em "Abrir Mesmo Assim".
5. Escolha uma senha e anote a chave de recuperação.

> **Guarde a sua chave de recuperação.** Sem a senha e sem essa chave, ninguém pode abrir os seus dados, nem o autor do app.

O app inicia no idioma do seu computador. Para mudar, clique nas duas letras embaixo à esquerda e escolha o seu idioma.

### Conferir o arquivo baixado

A impressão digital SHA-256 de cada arquivo está na página da versão. Para compará-la com a sua:

```powershell
Get-FileHash .\PurchaseKeeper.exe
```

```bash
shasum -a 256 PurchaseKeeper_v3.6.0_Mac_Apple.dmg
```

### Atualizar

O app procura uma nova versão a cada início. Se você clicar em **Mais tarde**, ele não fala mais dessa versão por uma semana. No Windows, clique em **Instalar**: ele fecha, se atualiza e abre de novo. No Mac, ele abre a página de download: arraste o novo app para Aplicativos. Seus dados não mudam.

As versões 3.1 e anteriores, e a primeira 3.2.0, não têm isso: substitua o arquivo pelo novo você mesmo, uma única vez.

### Desinstalar

- **Windows**: apague `PurchaseKeeper.exe`.
- **Mac**: arraste o PurchaseKeeper de Aplicativos para o Lixo.

Seus dados ficam no seu computador: para apagá-los, exclua a pasta indicada em [Onde ficam seus dados](#onde-ficam-seus-dados).

## Guia de uso

### Adicionar uma nota fiscal

1. Solte um ou vários arquivos na janela, cole-os (Ctrl+V, ou Cmd+V no Mac), ou clique em **Adicionar uma nota fiscal**.
2. **Tudo confere**: a compra é criada. Você pode abri-la, corrigi-la ou desfazê-la.
3. **Algo está errado**: a fatura vai para **A verificar**, e a página dela mostra os campos a verificar ao lado do documento.

<p align="center"><img src="images/pt/verification.webp" width="760" alt="Uma fatura duvidosa: o total errado é contornado em laranja, depois corrigido e salvo"></p>

### Encontrar uma compra

**Compras** mostra tudo. Busque por nome, loja ou número de série, filtre por categoria, loja ou ano, e escolha a lista ou os cartões. Clique em uma compra para abri-la: detalhes, garantia e notas, fotos e faturas.

<p align="center"><img src="images/pt/recherche.webp" width="760" alt="Buscar uma compra e depois passar para os cartões"></p>

### Acompanhar garantias e consertos

**Garantias** mostra por quanto tempo cada objeto ainda está coberto: 2 anos para um novo, 1 ano para um usado, a partir da entrega, ou mais se a loja oferecer. Se algo quebrar, abra um dossiê em **Consertos**.

Em **Configurações**, **Avisar antes do fim** mostra uma notificação 1 semana, 1 mês ou 3 meses antes, quando você entra no computador, mesmo com o app fechado. Fica desativado até você escolher um prazo.

<p align="center"><img src="images/pt/garanties.webp" width="760" alt="As garantias ordenadas por data final, depois os consertos"></p>

### Se der defeito

1. Abra a compra e clique em **Se der defeito**.
2. Escreva o que está errado. A mensagem para a loja já está pronta, com as datas e os números.
3. Clique em **Copiar a mensagem**, ou em **Criar o dossiê em PDF…** para reunir a mensagem, a foto e a fatura em um só PDF.

<p align="center"><img src="images/pt/panne.webp" width="760" alt="Escrever o que está errado e criar o PDF para a loja"></p>

### Preparar um dossiê para o seguro

Em **Compras**, clique em **Dossiê do seguro**. Um só PDF reúne tudo o que você tem, com os preços, as fotos, os números de série e as faturas originais. Clique em **Escolher** para incluir só alguns objetos, por exemplo depois de um roubo. O app também mostra o que falta, e você pode adicionar uma senha.

Guarde uma cópia fora de casa.

<p align="center"><img src="images/pt/assurance.webp" width="760" alt="Criar o dossiê do seguro; depois o PDF se abre"></p>

### Ver seus gastos

**Gastos** mostra cada mês e cada categoria. **Exportar** cria um arquivo CSV ou Excel.

<p align="center"><img src="images/pt/depenses.webp" width="760" alt="Gastos por mês e por categoria, depois o menu de exportação"></p>

### Fazer backup

Em **Configurações**, **Cópia em outro disco** faz um backup completo toda semana na pasta que você escolher, quando o app está aberto e o disco conectado. Os 8 últimos são guardados. **Backup completo** cria um só arquivo com tudo. **Restaurar um backup** traz tudo de volta: é preciso a senha que você tinha quando fez o backup, ou a chave de recuperação dele.

Um backup feito no Windows pode ser restaurado em um Mac, e vice-versa.

### IA local (opcional)

Com o [Ollama](https://ollama.com) no seu computador, o app também pode sugerir a marca, o modelo e a categoria de um objeto. Instale-o e execute `ollama pull gemma3:4b`. As sugestões ficam marcadas "suposto" até você confirmar. Sem o Ollama, todo o resto funciona igual.

### Atalhos

| Ação | Como |
|---|---|
| Adicionar faturas | Soltar os arquivos na janela, ou Ctrl+V (Cmd+V no Mac) |
| Mover-se em uma lista ou menu | Setas para cima e para baixo |
| Abrir a compra selecionada, ou confirmar | Enter |
| Fechar um painel ou menu | Esc |
| Ampliar um documento | Ctrl (Cmd no Mac) com a roda do mouse |

## Configurações

Os botões de tema e de idioma também ficam embaixo à esquerda na janela. Suas compras não são traduzidas.

<p align="center"><img src="images/pt/reglages.webp" width="760" alt="O botão do tema, depois o do idioma, embaixo à esquerda"></p>

| Configuração | Para que serve | No início |
|---|---|---|
| **Tema** | Claro, escuro ou como o seu computador | Escuro |
| **Idioma** | O app se abre de novo no idioma escolhido | O do computador |
| **Avisar antes do fim** | Notificação 1 semana, 1 mês ou 3 meses antes do fim de uma garantia | Nunca |
| **Criar as compras automaticamente** | Se você desativar, verifica cada fatura por conta própria | Ativado |
| **Forma de pagamento padrão** | Usada quando a fatura não diz como você pagou | Nenhum |
| **“Kit de 4” na nota** | Uma ficha com a quantidade, ou uma ficha por objeto | Uma ficha com a quantidade |
| **Bloquear automaticamente após** | Pede a senha de novo quando você se ausenta | 15 minutos |
| **Chave de recuperação** | Cria uma nova chave. A antiga deixa de funcionar | |
| **Pasta de dados** | Move seus dados para outra pasta | |
| **Cópia em outro disco** | Um backup completo toda semana | Desativado |
| **Importar compras** | Adiciona compras de um arquivo CSV | |
| **Procurar sempre que o app abrir** | Procura uma nova versão do app | Ativado |

## Formatos

| Notas fiscais | Bom saber |
|---|---|
| PDF | A melhor escolha: o texto é lido diretamente |
| JPG, PNG, PDF digitalizado | Lido por reconhecimento de texto. A imagem deve estar nítida e reta |

| Arquivos criados pelo app | Formatos |
|---|---|
| Dossiê do seguro | PDF, com ou sem senha |
| Dossiê do defeito | PDF |
| Gastos | CSV ou Excel, com ou sem senha |
| Backup completo | ZIP, criptografado |

## Solução de problemas

| Problema | Solução |
|---|---|
| Uma fatura foi mal lida | Corrija na página dela antes de validar. Um PDF nítido da loja funciona melhor que uma foto |
| O app diz que uma fatura já foi importada | Nada foi criado em dobro: a compra já está no app |
| Esqueci a minha senha | Na tela de bloqueio, use a sua chave de recuperação |
| O backup semanal está atrasado | Conecte o disco escolhido e deixe o app aberto por um momento |
| Nenhum lembrete no Windows | Verifique se o PurchaseKeeper está permitido em Configurações, "Aplicativos", "Inicialização" |
| Nenhum lembrete no Mac | Verifique se o PurchaseKeeper está permitido em Ajustes do Sistema, "Geral", "Itens de Início" |
| O app não encontra uma atualização | Verifique a conexão com a internet, ou veja a [página de versões](https://github.com/TGGSIO/PurchaseKeeper/releases/latest) |

Se o problema continuar, [avise](#relatar-um-problema).

## Privacidade e segurança

O PurchaseKeeper não coleta nada: sem conta, sem estatísticas, sem publicidade. Suas compras, faturas e fotos nunca são enviadas. Ele só contata estes serviços:

| Serviço | Por quê | Quando |
|---|---|---|
| GitHub | Para procurar atualizações. Como qualquer site, ele vê o seu endereço IP | Sempre que o app é aberto, pode ser desativado |
| Ollama | Para sugerir uma marca ou categoria, no seu próprio computador | Só se você o instalou |

- O banco de dados, as faturas, as fotos e os backups são criptografados (AES-256-GCM). A chave é protegida pela sua senha (Argon2id).
- A senha não é escrita em lugar nenhum.
- Se você ativar o lembrete, as datas finais das garantias ficam sem criptografia em `config.json`, sem nomes nem preços: a notificação aparece antes de você digitar a senha. O PurchaseKeeper também é adicionado aos programas que iniciam com o computador.
- O registro de erros só contém o tipo do erro e o lugar dele no programa, nunca os seus dados.
- Os arquivos PDF, CSV e Excel podem ser lidos por qualquer pessoa que os tenha, a menos que você coloque uma senha.

A criptografia não foi revisada por um especialista independente.

### Onde ficam seus dados

- **Windows**: `%LOCALAPPDATA%\PurchaseKeeper`. Se você usou a versão 3.1 ou anterior, seus dados ficam em `%LOCALAPPDATA%\InventaireDepenses`.
- **Mac**: `~/Library/Application Support/PurchaseKeeper`

Você pode escolher outra pasta em **Configurações**.

| Item | Conteúdo |
|---|---|
| `inventaire.db` | Compras, garantias, gastos |
| `securite.json` | O necessário para abrir seus dados com a sua senha. Não apague |
| `factures`, `photos`, `pieces` | Seus arquivos, criptografados |
| `sauvegardes` | O banco de dados em cada um dos últimos 14 inícios |

## Perguntas

<details>
<summary>É gratuito mesmo?</summary>

Sim. Não há anúncios nem nada para comprar.

As doações são opcionais e não desbloqueiam nada.

</details>

<details>
<summary>Ele lê faturas que não estão em francês?</summary>

Ele foi feito para faturas francesas, em euros. Outras podem ser mal lidas: confira antes de validar.

</details>

<details>
<summary>Por que meu antivírus ou o Windows mostra um aviso?</summary>

Porque o app não é assinado e ainda foi baixado por pouca gente. Você pode ler todo o código aqui, criar o app por conta própria, ou comparar a impressão digital do seu arquivo com a da página da versão.

</details>

<details>
<summary>Existe uma versão para Android, iPhone ou Linux?</summary>

Não, só para Windows e Mac.

</details>

<details>
<summary>Posso usar em dois computadores?</summary>

Sim, mas eles não compartilham os dados. Para mover tudo, faça um backup completo em um e restaure no outro.

</details>

<details>
<summary>Posso mudar o idioma depois?</summary>

Sim. Clique nas duas letras embaixo à esquerda na janela. O app se abre de novo no novo idioma.

</details>

## Para desenvolvedores

O app é escrito em Python. A janela é feita com [Qt for Python](https://www.qt.io/qt-for-python).

```mermaid
flowchart LR
  I["Nota fiscal<br>PDF, JPG, PNG"] --> L["Leitura do texto"]
  L --> C["Verificações"]
  C -->|"tudo confere"| A["Compra e garantia"]
  C -->|"uma dúvida"| V["A verificar"]
  V -->|"corrigido"| A
  A --> D["Banco de dados criptografado"]
```

### Executar a partir do código-fonte

É preciso o Python 3.14, a versão usada para criar o app.

```powershell
# Windows
git clone https://github.com/TGGSIO/PurchaseKeeper.git
cd PurchaseKeeper
py -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python main.py
```

```bash
# Mac
git clone https://github.com/TGGSIO/PurchaseKeeper.git
cd PurchaseKeeper
python3 -m venv .venv
.venv/bin/pip install --only-binary :all: -r requirements.txt
.venv/bin/python main.py
```

Para testar com dados de exemplo:

```powershell
# Windows
$env:INVENTAIRE_DOSSIER = "$env:TEMP\inventaire_essai"
.venv\Scripts\python main.py --demo
```

```bash
# Mac
INVENTAIRE_DOSSIER=/tmp/inventaire_essai .venv/bin/python main.py --demo
```

### Criar o app

| Comando | Resultado |
|---|---|
| `.venv\Scripts\python construire.py` | Executa os testes, cria o `.exe`, experimenta-o e o coloca em `dist\` |
| `bash construire_mac.sh` | O app para Mac e seu arquivo `.dmg`, em um Mac |
| `.venv\Scripts\python outils\creer_factures_exemple.py` | Cria faturas inventadas para testar |

### Testes

`lancer_tests.bat` executa mais de 700 testes: leitura de faturas, garantias, criptografia, backups, arquivos PDF, idiomas e interface. Eles usam pastas temporárias, então seus dados não são tocados.

A versão para Mac é criada e testada nos Macs do GitHub, com `.github/workflows/mac.yml`.

### Organização do projeto

```
main.py                    ponto de entrada
construire.py              cria o .exe
construire_mac.sh          cria o app para Mac
inventaire/                banco de dados, regras, segurança, backups
inventaire/factures/       leitura e verificação das faturas
inventaire/langues/        traduções
inventaire/ia/             IA local opcional
inventaire/ui/             a interface
inventaire/simulateurs/    serviços e faturas falsos para os testes
ressources/                ícone, fonte, imagens, dados de reconhecimento de texto
tests/                     testes automáticos
```

O código e os comentários estão em francês. Algumas partes, como o rastreio de encomendas, não aparecem mais no app.

### Adicionar um idioma

1. Copie `inventaire/langues/es.py` e traduza os textos.
2. Adicione o idioma a `LANGUES`, `_WINDOWS` e `_embarquer` em `inventaire/langues/__init__.py`.
3. Execute `python -m pytest tests/test_langues.py`: ele aponta os textos que faltam.

## Relatar um problema

Abra uma [issue](https://github.com/TGGSIO/PurchaseKeeper/issues) e informe:

- sua versão do PurchaseKeeper e do Windows ou macOS;
- o que você fez e o que aconteceu.

Nunca publique uma fatura verdadeira, a sua senha nem a sua chave de recuperação.

Correções nas traduções também são bem-vindas: nenhum falante nativo as revisou ainda.

## Apoiar o projeto

O PurchaseKeeper é gratuito, com ou sem doação. Se ele for útil para você, você pode apoiar o desenvolvimento:

- [GitHub Sponsors](https://github.com/sponsors/TGGSIO): com uma conta do GitHub
- [Ko-fi](https://ko-fi.com/tggsio): sem conta

## Agradecimentos

| Projeto | Função | Licença |
|---|---|---|
| [Qt for Python](https://www.qt.io/qt-for-python) | A janela | LGPL |
| [PyMuPDF](https://github.com/pymupdf/PyMuPDF) | Leitura dos arquivos PDF | AGPL |
| [Tesseract](https://github.com/tesseract-ocr/tesseract), [tesserocr](https://github.com/sirfz/tesserocr) | Reconhecimento de texto | Apache 2.0, MIT |
| [cryptography](https://cryptography.io) | Criptografia | Apache 2.0, BSD |
| [openpyxl](https://openpyxl.readthedocs.io) | Arquivos Excel | MIT |
| [Inter](https://rsms.me/inter/) | Fonte | OFL |

## Licença e aviso legal

O código é publicado sob a [licença MIT](../LICENSE). O app para baixar também contém o PyMuPDF, que está sob a AGPL: se você distribuir o app, ou uma versão modificada, também deve disponibilizar todo o código-fonte.

As datas de garantia são lembretes, não aconselhamento jurídico. O PurchaseKeeper não tem ligação com as lojas e marcas citadas aqui. As compras e faturas mostradas nas imagens são exemplos inventados.
