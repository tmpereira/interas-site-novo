# Site do INCT INTERAS — reconstrução em Next.js

Este arquivo orienta o Claude Code na reconstrução e na manutenção do site do
INCT INTERAS (Instituto Nacional de Ciência e Tecnologia das Radiações na
Saúde), hoje em www.interas.org. Leia este arquivo inteiro antes de começar
qualquer etapa.

Idioma de trabalho: **português do Brasil** (conversa, comentários no código,
mensagens de commit e conteúdo do site).

---

## 1. Contexto e motivação

O site atual está no repositório `https://github.com/interas-inct/interaswebsite`
e é feito em **Quarto** (ecossistema R), gerado localmente na pasta `docs/` e
publicado pelo GitHub Pages. Ele funciona, mas é muito trabalhoso de atualizar:

- Cada pessoa da equipe é um arquivo `.qmd` separado (≈ 94 arquivos em 8 pastas),
  cada um com YAML e um bloco de HTML de breadcrumb copiado à mão.
- Cada artigo é um `.qmd` gerado por um script R (`gera_pub_bib2.R`) a partir de
  um `.bib` do Zotero (≈ 368 arquivos). Atualizar exige rodar o R e regerar tudo.
- Cada notícia, vídeo, grupo e patente também é um arquivo `.qmd` próprio.
- É preciso ter R + Quarto instalados e commitar a saída gerada (`docs/`, 58 MB).
- Há 4 cópias de `.bib` acumuladas no repositório.

**Objetivo:** refazer o site em Next.js, mantendo o mesmo visual e o mesmo
conteúdo, com **todo o conteúdo em arquivos JSON**. A manutenção do dia a dia
será feita pelo usuário pedindo ao Claude Code coisas como "extraia os artigos
novos do Lattes deste pesquisador e atualize `publicacoes.json`" ou "inclua esta
pessoa como líder de laboratório". Por isso a base de dados precisa ser
previsível, validada e fácil de ler e editar por máquina.

---

## 2. Decisões já tomadas (não reabrir sem o usuário pedir)

| Tema                     | Decisão                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                            |
| ------------------------ | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Framework                | **Next.js** (App Router, TypeScript) com **exportação estática** (`output: 'export'`). O site final é só HTML/CSS/JS.                                                                                                                                                                                                                                                                                                                                                                                                            |
| Conteúdo                | **Tudo em JSON**, na pasta `content/`: configurações do site, home, pessoas, publicações, patentes, grupos, vídeos e páginas institucionais. **Única exceção: notícias**, que ficam na pasta `content/noticias/`, **um arquivo Markdown por notícia** (seção 6.5). Nada de YAML nem `.bib` como fonte do site.                                                                                                                                                                                                 |
| Quem edita               | Apenas o usuário, no **VS Code**, normalmente pedindo ao **Claude Code** para atualizar os JSON. **Não criar CMS, painel /admin nem formulários.**                                                                                                                                                                                                                                                                                                                                                                             |
| Hospedagem futura        | Vercel, plano Hobby, conta pessoal do usuário. **Não configurar deploy agora.**                                                                                                                                                                                                                                                                                                                                                                                                                                                             |
| Visual                   | **Visual "espectro"** (pedido do usuário em 2026-10-23, a partir do protótipo `interas.html`), que substituiu o Materia. Toda a parte de estilo fica separada da estrutura e do conteúdo (ver seção 9).                                                                                                                                                                                                                                                                                                                                |
| Fora do escopo           | "Preprints", "Mulheres INTERAS". Não migrar. ("INTERAS em números" não foi migrado do site antigo, mas foi refeito em 2026-10-23 a pedido do usuário, com números calculados dos JSON; ver seção 7.)                                                                                                                                                                                                                                                                                                                                         |
| Versão em inglês       | **Em andamento** (pedido do usuário em 2026-11-09). Português na raiz, inglês em `/en/`, traduções nos próprios JSON (campos `_en`). Plano na seção 13. |
| Ambiente                 | Tudo desenvolvido e testado **localmente**, numa pasta no computador do usuário, **sem conexão com o GitHub**. Git apenas local (commits sem remoto). Quando o site estiver pronto, o usuário cria um **repositório novo** no GitHub. Publicação e migração do domínio ficam para depois.  **Atualização (2026-10-23):** a pedido do usuário, o projeto foi enviado para o repositório privado `tmpereira/interas-site-novo` no GitHub (remoto `origin`). Deploy, Vercel e domínio continuam para depois. |
| Banco de dados / backend | Nenhum. Tudo é gerado no build a partir dos JSON do repositório.                                                                                                                                                                                                                                                                                                                                                                                                                                                                                  |

---

## 3. Princípios do projeto

1. **Conteúdo é dado, não código.** Todo conteúdo fica em `content/`
   (`*.json` e `noticias/*.md`). Componentes React nunca contêm texto
   institucional fixo, exceto rótulos de interface.
2. **Uma coleção = um arquivo JSON.** Cada tipo de conteúdo (pessoas,
   publicações, grupos...) é uma lista dentro de um único arquivo. Adicionar
   algo é acrescentar um objeto à lista, nunca criar arquivos novos (exceto
   imagens). **Exceção: notícias**, em que cada notícia é um arquivo `.md`
   dentro de `content/noticias/`.
3. **Textos longos ficam dentro do JSON**, em um campo `conteudo` com
   **Markdown** (string). Nas notícias, o próprio corpo do arquivo `.md` é o
   texto. O site converte o Markdown em HTML no build.
4. **Páginas de detalhe são geradas automaticamente** (`generateStaticParams`)
   a partir dos dados. Ninguém cria página à mão.
5. **Validação no build.** Todos os JSON e os cabeçalhos das notícias são
   validados com **Zod**. Se faltar
   um campo obrigatório, um `id` estiver duplicado, uma categoria for inválida
   ou uma referência apontar para algo inexistente (ex.: grupo com `slug` de
   pessoa que não existe), o build falha com mensagem clara em português
   indicando o arquivo, o item e o campo.
6. **Campos extras são permitidos.** Os esquemas validam só o que é
   obrigatório e aceitam campos adicionais (`.passthrough()`), para que o
   usuário possa enriquecer os dados (citações, fator de impacto, Qualis,
   ORCID...) sem alterar código.
7. **Simplicidade.** Poucas dependências. Nada de CMS, banco, autenticação,
   API routes ou recursos que exijam servidor.
8. **Menus e listagens são componentes**, nunca HTML repetido no conteúdo.

---

## 4. Stack técnica

- Next.js (versão estável mais recente) + TypeScript + App Router
- `output: 'export'`, `images: { unoptimized: true }`, `trailingSlash: true`
- **Bootstrap 5** (só reboot, grade e utilitários) + **Sass**. Fontes Bricolage Grotesque, IBM Plex Sans e IBM Plex Mono via `next/font/google` (`src/styles/fontes.ts`; baixadas no build)
- **Bootstrap Icons** (o site atual usa ícones `bi-*`)
- `zod` (v4) para validar os JSON; os JSON Schemas (seção 6.0) são gerados pelo
  próprio Zod (`z.toJSONSchema`), sem pacote extra
- Scripts em `scripts/*.ts` rodam direto no Node 24 (`node scripts/x.ts`, sem
  `tsx`). Por isso o `package.json` tem `"type": "module"` e os imports entre
  arquivos `.ts` usam a extensão (`./esquemas.ts`)
- `remark` + `remark-gfm` + `rehype` para converter os campos `conteudo` e o
  corpo das notícias (Markdown) em HTML
- `gray-matter` para ler o cabeçalho (front matter) das notícias
- Busca/filtro de publicações no cliente, sem biblioteca pesada (filtro simples
  em JS é suficiente para ~400 itens)
- Somente nos scripts de migração (`scripts/migracao/`): `yaml` para ler os
  `.qmd` antigos, e `@retorquere/bibtex-parser` para ler o `.bib`
  antigo. Essas bibliotecas não são usadas pelo site.

Antes de instalar, confira as versões atuais dos pacotes; não fixe versões de
memória.

---

## 5. Estrutura de pastas alvo

```
/
├── CLAUDE.md
├── content/                    # TODA a base de dados do site
│   ├── site.json               # título, menu, anúncio, rodapé, redes, Google Analytics
│   ├── home.json               # hero, apresentação e blocos de destaque da página inicial
│   ├── pessoas.json            # toda a equipe
│   ├── publicacoes.json        # todas as publicações
│   ├── patentes.json           # patentes, softwares e marcas (INPI)
│   ├── grupos.json             # grupos e laboratórios
│   ├── noticias/               # UMA notícia por arquivo Markdown
│   │   └── <aaaa-mm-dd>-<slug>.md
│   ├── videos.json             # produções audiovisuais
│   ├── paginas.json            # páginas institucionais (sobre, áreas de pesquisa, contato)
│   └── schemas/                # JSON Schemas gerados a partir do Zod (não editar à mão)
├── public/
│   ├── images/                 # imagens institucionais (logo, banner, home)
│   ├── images/grupos/
│   ├── fotos/pessoas/<slug>.jpg
│   ├── noticias/<id>/...       # imagens das notícias
│   ├── videos/...              # capas dos vídeos
│   └── arquivos/               # PDFs e outros anexos
├── src/
│   ├── app/                    # rotas (ver seção 7); desde a versão em inglês, em (pt)/ e en/ (seção 13.3)
│   ├── paginas/                # JSX de cada página, compartilhado pelos dois idiomas (seção 13.3)
│   ├── components/             # Navbar, Rodape, CabecalhoPagina, CardPessoa, ListaPublicacoes...
│   ├── lib/
│   │   ├── esquemas.ts         # esquemas Zod de todas as coleções (fonte única)
│   │   └── conteudo.ts         # funções que leem e validam os JSON e as notícias
│   └── styles/                 # TODO o estilo do site (ver seção 9)
├── scripts/
│   ├── migracao/               # scripts de migração ÚNICA do Quarto → content/ (seção 8)
│   ├── validar.ts              # `npm run validar`: valida todos os JSON sem fazer build
│   └── gerar-schemas.ts        # `npm run schemas`: regenera content/schemas/
├── .vscode/settings.json       # associa cada JSON ao seu schema (autocompletar e erros no editor)
└── _legado/                    # clone do repositório antigo, SÓ LEITURA, no .gitignore
```

---

## 6. Formatos de dados (esquemas)

Use estes formatos como ponto de partida. Ajuste se a migração revelar campos
que não estão previstos, mas avise o usuário e atualize esta seção.

### 6.0 Convenções gerais de todos os JSON

- Codificação UTF-8, indentação de **2 espaços**, chaves em português,
  `snake_case` (ex.: `fator_impacto`, `palavras_chave`).
- Cada arquivo de coleção é um objeto com uma lista dentro, por exemplo
  `{ "pessoas": [ ... ] }`. Isso permite incluir `"$schema"` no topo do arquivo.
- Todo item tem um identificador estável: `id` (publicações, notícias) ou
  `slug` (pessoas, grupos, vídeos, páginas). Ele vira a URL e **nunca muda**
  depois de criado. Slugs em minúsculas, sem acentos, com hífens.
- Datas no formato `AAAA-MM-DD`.
- Campos sem valor: `null` (não omitir campos obrigatórios; campos opcionais
  podem ser omitidos).
- Textos longos: campo `conteudo` com Markdown. Quebras de linha como `\n`.
  Sem HTML com `style=` nem classes visuais dentro do conteúdo.
- Caminhos de imagem relativos a `public/`, começando com `/`.
- Ordem estável dentro de cada arquivo (definida em cada coleção abaixo), para
  que os diffs no Git fiquem limpos.
- `src/lib/esquemas.ts` é a fonte única dos formatos. Os arquivos em
  `content/schemas/` são gerados a partir dele (`npm run schemas`) e o
  `.vscode/settings.json` os associa aos JSON, para que o VS Code mostre
  autocompletar e erros enquanto se edita.
- **Traduções para o inglês (desde 2026-11-09, seção 13.4):** cada campo traduzível
  tem um irmão opcional com sufixo `_en` no mesmo item (`titulo` → `titulo_en`). Os
  exemplos desta seção 6 mostram só o português; os campos `_en` de cada coleção são os
  declarados em `esquemas.ts` (lista resumida na seção 13.4). Listas de texto
  (`categorias`, `etiquetas`) têm a tradução como lista do mesmo tamanho e na mesma ordem.

### 6.1 `content/pessoas.json`

```json
{
  "$schema": "./schemas/pessoas.schema.json",
  "pessoas": [
    {
      "slug": "denise-maria-zezell",
      "nome": "Denise Maria Zezell",
      "categoria": "coordenacao",
      "cargo": "Coordenadora",
      "ordem": 1,
      "foto": "/fotos/pessoas/denise-maria-zezell.jpeg",
      "instituicao": {
        "nome": "Instituto de Pesquisas Energéticas e Nucleares - IPEN",
        "url": "http://www.ipen.br"
      },
      "grupos": ["lab-biofotonica"],
      "lattes": "http://lattes.cnpq.br/0751040282401769",
      "scholar": "https://scholar.google.com/citations?user=T-7bPc0AAAAJ",
      "orcid": null,
      "areas": "Prop. Óticas e Espectrosc. da Mat. Condens; ...",
      "atuacao": "Gerenciar o INCT, coordenação geral e dos subprojetos; ...",
      "ativo": true
    }
  ]
}
```

- Ordem no arquivo: por categoria (na ordem da tabela abaixo), depois `ordem`,
  depois nome.
- `ordem: null` = ordem alfabética pelo nome. No site antigo todos tinham o
  mesmo `sortby`, então a migração deixou `null` para todos.
- `grupos`: na migração, só foi preenchido quando a página do grupo tinha link
  para o perfil da pessoa (coordenadores e poucos membros).
- `ativo: false` mantém a pessoa no histórico sem exibi-la na página da equipe.
- `foto_fonte` (opcional): `lattes-AAAA-MM-DD` quando a foto foi baixada do Lattes por
  `web_scraping/get_lattes_data.py`. Esse script só troca fotos com essa marca ou pessoas sem
  foto; foto colocada à mão (sem `foto_fonte`) não é tocada.
- O `lattes` é o identificador usado nas atualizações via Lattes (seção 11).
- Métricas da carreira (opcionais, pedido do usuário em 2026-11-09): `indice_h`, `indice_i10`, `citacoes`,
  `openalex` (link do perfil de autor) e `fonte_metricas` (`openalex-AAAA-MM-DD`). Gravadas por
  `web_scraping/get_lattes_data.py` a cada execução; o perfil é achado pelo `openalex` já
  gravado, pelo ORCID ou pelos artigos da pessoa com DOI (autor com nome compatível que mais
  aparece; no empate, o de mais citações). Para corrigir um perfil errado, gravar o link certo
  em `openalex`; `fonte_metricas` de outra origem faz o script não mexer. O perfil mostra
  "Índice h", "Índice i10" e "citações" em pílulas numa segunda linha, abaixo dos botões
  (Lattes, Scholar, ORCID, Instituição), só quando o índice h ou as citações são maiores que zero.

Categorias válidas (na ordem de exibição da página "Coordenação e Equipe"):

| chave                  | título da seção                   | pasta antiga                               | qtd. aprox. |
| ---------------------- | ------------------------------------ | ------------------------------------------ | ----------- |
| `coordenacao`        | Coordenação                        | `pessoas/coordenacao`                    | 2           |
| `comite-gestor`      | Comitê Gestor                       | `pessoas/membro-do-comite-gestor`        | 4           |
| `pesquisador`        | Pesquisadores                        | `pessoas/pesquisador`                    | 17          |
| `colaborador`        | Colaboradores                        | `pessoas/colaborador`                    | 6           |
| `equipe-estrangeira` | Equipe Estrangeira                   | `pessoas/equipe-estrangeira`             | 9           |
| `lider-laboratorio`  | Líderes de Laboratórios Associados | `pessoas/lider-de-laboratorio-associado` | 9           |
| `apoio-tecnico`      | Apoio Técnico                       | `pessoas/apoio-tecnico`                  | 2           |
| `bolsista`           | Bolsistas                            | `pessoas/bolsista`                       | 44          |

A ordem acima é a real da listagem antiga (`pessoas/coord-equipe.qmd`). Os
títulos das seções ficam em `site.json` (`categorias_pessoas`, lista de
`{ chave, titulo }` na ordem de exibição); a validação exige um título para
cada categoria.

### 6.1.1 `content/alunos.json`

Orientações dos pesquisadores (extraídas do Lattes), exibidas em `/alunos/`.

```json
{
  "$schema": "./schemas/alunos.schema.json",
  "alunos": [
    {
      "nome": "Maria Renata Valente Brandão Freire",
      "orientador": "denise-maria-zezell",
      "nivel": "pos-doutorado",
      "situacao": "em-andamento",
      "titulo": null,
      "ano_inicio": 2024,
      "ano_conclusao": null,
      "instituicao": "Comissão Nacional de Energia Nuclear",
      "coorientacao": "Nome Livre (opcional)",
      "fonte": "lattes-2026-10-23"
    }
  ]
}
```

- `nivel`: `iniciacao-cientifica`, `mestrado`, `doutorado`, `pos-doutorado` (ordem das seções
  da página; títulos em `rotulos.ts`, `alunos.niveis`; seção 13.4).
- `situacao`: `em-andamento` ou `concluida`. `orientador` é slug de `pessoas.json` (validado).
- Não há identificador único: a mesma pessoa pode aparecer mais de uma vez (ex.: duas bolsas de IC).
- A página mostra uma tabela-resumo (em andamento × concluídos por nível) e, abaixo, uma
  **lista única paginada** (`TabelaAlunos.tsx`, pedido do usuário em 2026-11-09): pílulas de
  nível, busca pelo nome do aluno, seletores de orientador(a) e instituição, 10/20/50 por página
  e páginas numeradas (componente `Paginacao.tsx`, o mesmo de `/publicacoes/`). Ordem: em
  andamento primeiro, depois por ano mais recente e nome. Os links do resumo (`#alunos-<nível>`)
  abrem a lista já filtrada pelo nível. A ordem do arquivo não é conferida.

### 6.2 `content/publicacoes.json`

```json
{
  "$schema": "./schemas/publicacoes.schema.json",
  "publicacoes": [
    {
      "id": "abreu_frenectomia_2024",
      "tipo": "artigo",
      "titulo": "Frenectomia lingual com laser de alta potência em paciente com transtorno do espectro autista - relato de caso",
      "autores": ["Abreu, Darlene Felix De", "Batista, Roberta M.", "Moraes, Marcia Cristina Dias De"],
      "ano": 2024,
      "data": "2024-01-01",
      "periodico": "Cadernos de Odontologia",
      "volume": "6",
      "numero": "1",
      "paginas": null,
      "doi": "10.29327/2442440.6.1-12",
      "url": null,
      "resumo": "O transtorno do espectro autista (TEA)...",
      "palavras_chave": [],
      "pessoas": ["denise-maria-zezell"],
      "grupos": [],
      "citacoes": null,
      "fator_impacto": null,
      "qualis": null,
      "colaboracao_internacional": null,
      "fonte": "bib-2026-04-15"
    }
  ]
}
```

- `id`: na migração, a chave BibTeX original (ex.: `abreu_frenectomia_2024`).
  Para artigos novos, seguir o mesmo padrão `sobrenome_primeirapalavra_ano`
  (minúsculas, sem acentos) e garantir que seja único.
- Ordem no arquivo: `data` decrescente, depois `id`.
- `tipo`: `artigo`, `livro`, `capitulo`, `trabalho-evento`, `outro`.
- `pessoas`: slugs de `pessoas.json` dos membros do INTERAS que são autores.
  Preencher quando for possível identificar com segurança; permite listar as
  publicações de cada pessoa no perfil dela.
- `grupos`: slugs de `grupos.json` (substitui o antigo `gpesqlab`). Links de
  preprint/materiais, se existirem, entram como `preprint` e `materiais`.
- `colaboracao_internacional`: `true`, `false` ou `null` (ainda não informado).
  A tabela de `/publicacoes/` mostra Sim / Não / "—" e, quando algum registro
  tiver valor, ganha o filtro "Colaboração internacional".
- `paises` (opcional): códigos ISO de 2 letras dos países dos autores (ex.: `["BR", "US"]`).
  O cartão do artigo mostra os estrangeiros com nome curto ("Colaboração internacional: EUA,
  França"); os nomes ficam em `NOMES_PAISES` (`src/lib/consultas.ts`), e código sem nome
  cadastrado aparece como está. Em inglês, os nomes vêm de `Intl.DisplayNames`, com as
  exceções curtas em `NOMES_PAISES_EN` (EUA → "USA", R. Unido → "UK"...). `fonte_metricas` indica a origem de citações/JCR/países
  (ex.: `openalex-2026-10-23`, provisório até o JCR oficial da Clarivate).
- **Métricas** (`citacoes`, `fator_impacto`, `qualis`) começam como `null`. A
  página de publicações as exibe **quando preenchidas** e permite ordenar e
  filtrar por elas; quando estão todas vazias, não aparecem. Outros campos
  (ex.: `jcr_quartil`, `area`) podem ser criados livremente.
- `fonte`: de onde o registro veio (ex.: `bib-2026-04-15`, `lattes-2026-11-03`).
- **Duplicatas:** antes de incluir um artigo, verificar se já existe pelo DOI
  (comparação sem diferenciar maiúsculas e sem prefixo `https://doi.org/`) e,
  sem DOI, por título normalizado + ano. Nunca incluir duas vezes.
- **Nunca sobrescrever** campos preenchidos manualmente (métricas, `pessoas`,
  `grupos`) ao atualizar um registro existente.

Geração inicial (migração, seção 8):

- Fonte: o `.bib` mais recente do repositório antigo
  (`INTERAS_20260415_ate202604.bib`, 356 entradas: 354 `@article`, 2 `@misc`).
- **Descartar o campo `file`** (contém caminhos locais do Zotero, ex.:
  `/home/mario/Zotero/storage/...`).
- Converter LaTeX residual para texto (sobrescrito, subscrito, `\&`, `\%`,
  chaves soltas), como fazia a função `sanitize_for_yaml` do script R antigo.
  Não alterar a capitalização de títulos sem perguntar.
- `titulo` e `resumo` podem conter itálico em Markdown (ex.:
  `*Neisseria gonorrhoeae*`), vindo do `<i>` do BibTeX; o site renderiza esses
  campos como Markdown em linha.
- Diferença 368 × 356 (investigada): a pasta antiga de artigos tem exatamente
  as 356 chaves do `.bib`; o "368" era a listagem de `/publicacoes/` do site no
  ar, que somava 356 artigos + 11 patentes (+ índice). Nenhum artigo faltando.

### 6.3 `content/patentes.json`

```json
{
  "patentes": [
    {
      "id": "p2023-software-focal",
      "titulo": "Software FOCAL",
      "tipo": "software",
      "autores": ["Telles, L. F. K.", "Oliveira, L. S. S.", "Santos Filho, M. L.", "Souza, D. N."],
      "numero": "512023003626-9",
      "orgao": "INPI - Programa de Computador",
      "data": "2023-11-24",
      "categorias": ["Software", "INPI"],
      "pessoas": [],
      "conteudo": null
    }
  ]
}
```

- `tipo`: `patente`, `software`, `marca`, `modelo-utilidade`, `outro`.
- Ordem: `data` decrescente. Origem: `_legado/publicacoes/patentes/*.qmd`
  (11 registros); o `id` é o nome do arquivo antigo.

### 6.4 `content/grupos.json`

```json
{
  "grupos": [
    {
      "slug": "lab-biofotonica",
      "titulo": "Laboratório de Biofotônica Aplicada",
      "resumo": "Nosso laboratório busca gerar conhecimento científico...",
      "imagem": "/images/grupos/lab_biofotonica_g.jpeg",
      "temas": ["diagnostico", "terapias", "dados", "inteligencia-artificial", "formacao"],
      "instituicao": "IPEN-CNEN",
      "site": "https://biophotonics.my.canva.site/",
      "coordenacao": ["denise-maria-zezell"],
      "abas": [
        { "titulo": "Membros do Laboratório", "conteudo": "#### Coordenação\n\n..." }
      ],
      "conteudo": "## Sobre o Laboratório\n\nCom sede no Instituto..."
    }
  ]
}
```

- Os grupos antigos usam `::: {.panel-tabset}`; cada aba vira um item de
  `abas`, exibido com um componente de abas.
- `coordenacao` são slugs de `pessoas.json` e viram links para os perfis.
  Links internos antigos (`/pessoas/...qmd`) viram links para a nova rota.
- `temas` válidos ficam definidos em `site.json` (`temas_grupos`, com `slug` e
  `rotulo`). Temas encontrados nos grupos antigos: `diagnostico`, `terapias`,
  `dados`, `inteligencia-artificial`, `formacao`, `computacao-cientifica`
  (`moleculas` não é usado por nenhum grupo).
- `site` é o endereço externo do laboratório (também citado no `conteudo`);
  `instituicao` é a sigla da sede, tirada do texto "Com sede no/na ...".
- Ordem: `titulo` alfabético. Origem: `_legado/grupos/*.qmd` (5 grupos).

### 6.5 `content/noticias/` (uma notícia por arquivo Markdown)

Notícias são a única coleção que **não** fica em JSON. Cada notícia é um
arquivo `.md` dentro de `content/noticias/`. Adicionar uma notícia = criar um
arquivo novo nessa pasta; apagar = remover o arquivo.

Exemplo: `content/noticias/2026-05-23-2o-workshop-anual.md`

```markdown
---
titulo: "2º Workshop Anual do INTERAS"
data: 2026-05-23
autor: "Mário O. de Menezes"
categorias: [evento, pesquisa, interas]
imagem: /noticias/2026-05-23-2o-workshop-anual/capa.jpg
resumo: ""
destaque: false
---

# 2º Workshop do INCT das Radiações na Saúde

O avanço científico nacional depende, fundamentalmente, da articulação...
```

- **Nome do arquivo** = `AAAA-MM-DD-slug.md` (minúsculas, sem acentos, com
  hífens). O nome sem a extensão é o `id` da notícia e vira a URL
  `/noticias/<id>/`. Não renomear depois de publicada.
- **Cabeçalho** (entre `---`): `titulo`, `data` e `imagem` obrigatórios;
  `autor`, `categorias`, `resumo` e `destaque` opcionais. Campos extras são
  aceitos. O cabeçalho é validado com Zod como os JSON; erros indicam o nome
  do arquivo e o campo.
- A `data` do cabeçalho deve coincidir com a data do nome do arquivo (o build
  avisa se não coincidir).
- **Corpo**: Markdown padrão (títulos, listas, negrito, links, imagens,
  tabelas). Sem HTML com `style=` nem classes visuais.
- Se `resumo` estiver vazio, usar o primeiro parágrafo do corpo na listagem.
- Imagens da notícia ficam em `public/noticias/<id>/` e são referenciadas no
  corpo como `![descrição](/noticias/<id>/arquivo.jpg)`.
- A listagem ordena por `data` decrescente (a ordem dos arquivos na pasta não
  importa).
- Origem: `_legado/noticias/posts/<pasta>/index.qmd` (13 notícias). Converter
  sintaxe do Quarto (`{target="_blank"}`, `::: {.callout}`, `{{< ... >}}` etc.)
  para Markdown padrão. Links externos abrem em nova aba automaticamente (o
  site antigo usava `link-external-newwindow: true`).
- **Versão em inglês:** `content/noticias/en/<mesmo nome>.md`, com cabeçalho só com
  `titulo` (obrigatório), `resumo` e `categorias` (opcionais) e o corpo traduzido; data,
  imagem e autor vêm do original. Arquivo em `en/` sem original com o mesmo nome é erro.
  Só as notícias com versão em inglês aparecem em `/en/` (seção 13.4).

### 6.6 `content/videos.json`

```json
{
  "videos": [
    {
      "slug": "centro-lasers-aplicacoes",
      "titulo": "Centro de Lasers e Aplicações do IPEN-CNEN",
      "data": "2026-04-10",
      "resumo": "Apresentação de algumas pesquisas do CELAP",
      "capa": "/videos/INTERAS_CLA.png",
      "categorias": ["Dosimetria", "Fotônica", "Ótica"],
      "links": [
        { "rotulo": "Servidor Principal (Google Drive)", "url": "https://drive.google.com/file/d/.../view" },
        { "rotulo": "Servidor Alternativo (NextCloud CINAS-IPEN)", "url": "https://cloud.cinas.ipen.br/s/..." }
      ],
      "conteudo": "Este vídeo apresenta algumas pesquisas..."
    }
  ]
}
```

- Ordem: `data` decrescente. Origem: `_legado/videos/videos_arqs/*.qmd`.

### 6.7 `content/paginas.json`

```json
{
  "paginas": [
    { "slug": "sobre-o-interas", "titulo": "Instituto Nacional de Ciência e Tecnologia das Radiações na Saúde", "descricao": "INTERAS", "conteudo": "..." },
    { "slug": "areas-de-pesquisa", "titulo": "Áreas de Pesquisa", "descricao": null, "conteudo": "" },
    {
      "slug": "contato", "titulo": "Contato", "descricao": null, "conteudo": "## Sede do INTERAS\n\n...",
      "cartoes": [ { "titulo": "Secretaria e Contatos", "icone": "people-fill", "conteudo": "**Patrícia Neves**  \n..." } ]
    },
    { "slug": "equipe", "titulo": "COORDENAÇÃO E EQUIPE", "descricao": null, "conteudo": "" },
    { "slug": "grupos", "titulo": "Grupos de Pesquisa do INTERAS", "descricao": null, "conteudo": "Abaixo estão listados..." },
    {
      "slug": "publicacoes", "titulo": "Produção Científica e Tecnológica", "descricao": null, "conteudo": "",
      "titulo_artigos": "Artigos Originais", "titulo_patentes": "Propriedade Intelectual (Patentes e Softwares)"
    },
    { "slug": "noticias", "titulo": "NOTÍCIAS", "descricao": null, "conteudo": "" },
    { "slug": "videos", "titulo": "Produções Audiovisuais", "descricao": "Documentação e Divulgação Científica INTERAS", "conteudo": "Nesta seção..." }
  ]
}
```

- Três páginas institucionais (com rota própria: `/sobre-o-interas/`,
  `/areas-de-pesquisa/`, `/contato/`) e os textos de abertura das páginas de
  listagem (`equipe`, `grupos`, `publicacoes`, `noticias`, `videos`), lidos
  pelas rotas correspondentes da seção 7. Não existe rota genérica `/[slug]/`.
- `descricao` é o subtítulo da página.
- "O INCT INTERAS" (`sobre-o-interas`) usa os campos opcionais `missao` (`sobretitulo`,
  `titulo` — vira o `<h1>` —, `texto` em Markdown, `etiquetas`) e `etapas` (`sobretitulo`,
  `titulo`, `itens` com `titulo` e `texto`; numerados 01, 02...). Desde 2026-10-23, a pedido do
  usuário, o `conteudo` dessa página está vazio (o texto antigo saiu; está no histórico do Git).
  Em `missao.texto`, `**negrito**` aparece só como cor mais clara, sem negrito.
- Campos extras usados: `cartoes` no contato (cartões com `titulo`, `icone`
  Bootstrap Icons sem o prefixo `bi-`, e `conteudo` em Markdown);
  `titulo_artigos` e `titulo_patentes` em `publicacoes`.
- Origem: `sobre-o-interas.qmd`, `areas-de-pesquisa.qmd` (só tem título),
  `contato.qmd` (cartões HTML transcritos), `pessoas/coord-equipe.qmd`,
  `grupos.qmd`, `publicacoes/index.qmd`, `noticias/index.qmd`,
  `videos/index.qmd`.

### 6.8 `content/home.json`

```json
{
  "$schema": "./schemas/home.schema.json",
  "hero": { "titulo": "Iluminando o Futuro da Saúde", "texto": "No INTERAS...", "imagem": "/images/..." },
  "apresentacao": "A pandemia de COVID-19 nos mostrou...",
  "destaques": [
    {
      "titulo": "A Luz que Revela",
      "texto": "Utilizamos a luz...",
      "imagem": "/images/luz_que_revela.jpeg",
      "posicao_imagem": "esquerda",
      "botao": { "rotulo": "Veja os grupos que atuam nesse tema", "link": "/grupos/?tema=diagnostico" }
    }
  ],
  "nota": "**Coordenação**: [Denise M. Zezell - IPEN - CNEN](/equipe/denise-maria-zezell/)  \n...",
  "noticias": { "titulo": "Últimas notícias do INTERAS", "quantidade": 3 },
  "publicacoes": { "titulo": "Últimas publicações do INTERAS", "quantidade": 6 }
}
```

- Campos opcionais do visual "espectro": `hero.botoes` (lista de `{ rotulo, link }`),
  `apresentacao_sobretitulo`, `secao_destaques` (`{ sobretitulo, titulo, texto }`) e, em cada
  destaque, `faixa` (`luz`, `cura`, `moleculas` ou `null` = transversal; liga o destaque à
  faixa do espectro), `rotulo_faixa` (texto mono à esquerda; `\n` quebra a linha) e `etiquetas`.
  O primeiro parágrafo de `apresentacao` vira o título da faixa escura; o resto, o texto ao lado.
- `texto`, `apresentacao` e `nota` são Markdown. `botao` pode ser `null`
  (o destaque "Moléculas Inteligentes" não tem botão). `nota` é o bloco de
  coordenação abaixo dos destaques.
- Origem: `index.qmd`. O HTML com estilo inline da home antiga vira dado aqui
  + classes CSS nos componentes.

### 6.9 `content/site.json`

```json
{
  "$schema": "./schemas/site.schema.json",
  "titulo": "INTERAS",
  "descricao": "Instituto Nacional de Ciência e Tecnologia das Radiações na Saúde",
  "url_base": "https://www.interas.org",
  "logo": "/images/logo_pt_transparente.png",
  "logo_alt": "INCT INTERAS",
  "favicon": "/images/favicon.ico",
  "imagem_compartilhamento": null,
  "menu": [
    { "rotulo": "INCT INTERAS", "itens": [ { "rotulo": "O INCT INTERAS", "link": "/sobre-o-interas/" } ] },
    { "rotulo": "NOTÍCIAS", "link": "/noticias/" }
  ],
  "anuncio": { "id": "news-video2-inst-1-2026", "ativo": true, "icone": "play-btn", "texto": "📢 **Novos Vídeos...**", "link": "/videos/" },
  "rodape": {
    "logo": "/images/3125_bordas_minimas_redim.png",
    "texto": "Copyright 2026 INTERAS",
    "redes": [ { "icone": "github", "rotulo": "GitHub", "url": "https://github.com/..." } ]
  },
  "google_analytics": "G-GSTPFS7CEE",
  "categorias_pessoas": [ { "chave": "coordenacao", "titulo": "COORDENAÇÃO" } ],
  "temas_grupos": [ { "slug": "diagnostico", "rotulo": "Diagnóstico" } ]
}
```

- `menu`: cada entrada é um link (`rotulo` + `link`) ou um submenu (`rotulo` +
  `itens`). Links internos são rotas novas (`/videos/`), não `.qmd`.
- `url_base` e `imagem_compartilhamento` servem ao sitemap e ao Open Graph.
- `anuncio` pode ser `null`; o `id` muda quando o aviso muda, para reaparecer
  para quem fechou o anterior.
- `temas_grupos`: os grupos antigos também usam "computação científica", além
  dos temas da seção 6.4.
- `atualizacao_lattes` (opcional, data `AAAA-MM-DD`; pedido do usuário em 2026-12-01): data da
  última atualização a partir do Lattes, gravada por `web_scraping/get_lattes_data_v2.py` a cada
  execução (não na simulação nem com `--pular-download`). Aparece no 4º cartão do topo de
  `/publicacoes/`, "Atualizado em" (formato numérico, `formatarDataNumerica`), ao lado de
  "Pessoas na equipe". Sem o campo, o cartão não aparece.
- **Corrigir** no rodapé: o link do GitHub aponta para
  `ipencnensp/interaswebsite` (repositório antigo) e o do Twitter aponta só
  para `twitter.com`. Perguntar ao usuário quais links usar.

### 6.10 Validação (`src/lib/conteudo.ts`)

Além do formato de cada campo, `npm run validar` e o build conferem:

- **Erros** (interrompem o build): arquivo ausente ou JSON mal formado; `id`/
  `slug` repetido; referência a pessoa, grupo ou tema inexistente; título
  faltando para alguma categoria de pessoa; `ano` diferente do ano de `data`;
  duas publicações com o mesmo DOI; imagem referenciada que não existe em
  `public/`; nome de arquivo de notícia fora do padrão; lista `_en` com tamanho
  diferente da original; notícia em `content/noticias/en/` sem original ou com texto vazio.
- **Avisos** (não interrompem): itens fora da ordem do arquivo; data do
  cabeçalho da notícia diferente da do nome do arquivo; publicações sem DOI com
  mesmo título e ano; campos traduzíveis sem `_en` (resumo por arquivo; seção 13.8).
- As funções de ordenação de cada coleção (`compararPessoas`,
  `compararPublicacoes`...) estão exportadas em `conteudo.ts`; usá-las ao gravar
  os JSON para manter a ordem estável.

---

## 7. Páginas e rotas

| Rota                     | Conteúdo                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                               | Origem antiga                                                      |
| ------------------------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------ |
| `/`                    | Hero, apresentação, blocos de destaque, 6 publicações e 3 notícias mais recentes                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                   | `index.qmd`                                                      |
| `/sobre-o-interas/`    | Página institucional                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                   | `sobre-o-interas.qmd`                                            |
| `/equipe/`             | Pessoas ativas agrupadas por categoria, em grade com foto (coordenação) ou cartões com nome e cargo                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                  | `pessoas/coord-equipe.qmd`                                       |
| `/alunos/`             | Resumo por nível e lista paginada com busca por nome e filtros de nível, orientador(a) e instituição, a partir de `alunos.json`                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                               | — (novo)                                                          |
| `/equipe/[slug]/`      | Perfil: foto, cargo, links (Lattes, Scholar, ORCID, instituição), métricas, áreas, atuação, grupos, publicações, orientações (em andamento e concluídas, tabelas como a de `/alunos/`, `TabelaOrientacoes`) e rede de coautoria com a pessoa no centro (`redeDaPessoa` em `src/lib/rede.ts`, todos os membros, inclusive bolsistas)                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                 | `pessoas/*/*.qmd`                                                |
| `/areas-de-pesquisa/`  | Página institucional                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                   | `areas-de-pesquisa.qmd`                                          |
| `/grupos/`             | Grade de grupos com filtro por tema (aceitar `#category=...` e `?tema=...`)                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                         | `grupos.qmd`                                                     |
| `/grupos/[slug]/`      | Página do grupo, com abas                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                              | `grupos/*.qmd`                                                   |
| `/publicacoes/`        | Artigos (busca por título/autor/periódico, filtro por ano, grupo e métricas, ordenação) + seção de patentes e softwares                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                          | `publicacoes/index.qmd`                                          |
| `/publicacoes/[id]/`   | Detalhe: título, autores (membros com link), periódico, volume/número, ano, métricas, resumo, botão DOI                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                            | `publicacoes/artigos/*.qmd`                                      |
| `/noticias/`           | Lista de notícias, mais recentes primeiro, com categorias                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                              | `noticias/index.qmd`                                             |
| `/noticias/[id]/`      | Notícia                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                | `noticias/posts/*/index.qmd`                                     |
| `/videos/`             | Grade de vídeos                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                        | `videos/index.qmd`                                               |
| `/videos/[slug]/`      | Detalhe do vídeo com links                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                             | `videos/videos_arqs/*.qmd`                                       |
| `/interas-em-numeros/` | Cartões de resumo e gráficos de barras calculados dos JSON (`estatisticas()` em `src/lib/consultas.ts`, componente `GraficoBarras`): artigos, JCR médio e citações por ano; alunos formados por ano em quatro gráficos com a mesma escala; no fim, rede de coautoria entre pesquisadores — bolsistas ficam de fora, pedido do usuário em 2026-11-09 — (`src/lib/rede.ts` calcula as posições no build a partir do campo `pessoas` das publicações; `RedeCoautoria` tem pílulas de período — Todos e cada ano com artigo de algum membro, mesmo sem coautoria entre membros (a tabela de pares some nesse caso) —, com as posições fixas em todos os períodos; realça as conexões ao passar o mouse e traz a tabela dos pares); por último, "Internacionalização": mapa-múndi (`MapaInternacional`, dados de `src/lib/internacional.ts` a partir do campo `paises`) com o Brasil em azul e os países parceiros numa escala de 5 tons de laranja (mais escuro = mais artigos no período; escala logarítmica relativa ao maior país, tons em `$tons-mapa-parceiro`), fundo preto e contornos brancos. As pílulas de período são as mesmas da rede e ficam sincronizadas (`PainelColaboracao`). Os contornos estão em `src/lib/mapa-mundi.json`, gerado uma vez do Natural Earth 1:110m por `scripts/ferramentas/gerar-mapa-mundi.mjs` (o site não depende dos pacotes usados no script). Texto de abertura em `paginas.json` (`interas-em-numeros`) | — (refeito; o antigo `interas-em-numeros.qmd` não foi migrado) |
| `/contato/`            | Página institucional                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                   | `contato.qmd`                                                    |
| `404`                  | Página não encontrada                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                 | —                                                                 |

Menu (mesma organização do site antigo), definido em `site.json`:

- **INCT INTERAS** ▸ O INCT INTERAS · Coordenação e Equipe · Alunos · Áreas de Pesquisa · Grupos e Laboratórios · Contato
- **PRODUÇÃO** ▸ Artigos · Patentes
- **NOTÍCIAS**
- **VÍDEOS**
- **INTERAS em números**

Sem breadcrumbs nem abas de seção nas páginas internas (pedido do usuário em 2026-10-23: a
navegação fica só no menu do topo). `lang="pt-BR"`.
Gerar `sitemap.xml` e metadados (título, descrição, Open Graph com imagem) por
página.

**Mapa de URLs antigas → novas:** gerar durante a migração
`scripts/migracao/redirecionamentos.json` com todas as URLs antigas do site
Quarto (ex.: `/pessoas/bolsista/allan-bereczki.html`) e a nova rota
correspondente. Será usado depois para configurar redirecionamentos na Vercel,
preservando links compartilhados e indexados no Google.

---

## 8. Migração do conteúdo (feita uma única vez)

1. O site antigo **já vem dentro de `_legado/`** na raiz do projeto (cópia do
   repositório `interas-inct/interaswebsite`, sem a pasta `.git` e sem a pasta
   gerada `docs/`). Conferir que `_legado/` contém `_quarto.yml`, `pessoas/`,
   `publicacoes/`, `noticias/`, `grupos/`, `videos/`, `images/` e o `.bib`
   `INTERAS_20260415_ate202604.bib`.
   - Se `_legado/` não existir ou estiver incompleta, baixar com
     `git clone --depth 1 https://github.com/interas-inct/interaswebsite.git _legado`
     e em seguida **apagar `_legado/.git`**, para que a cópia fique desligada
     do GitHub.
   - Garantir que `_legado/` está no `.gitignore`. **Nunca editar nada em
     `_legado/`.**
2. Escrever scripts em `scripts/migracao/` (Node/TypeScript) que leem os `.qmd`
   antigos (front matter YAML + corpo) e geram os JSON de `content/`:
   - pessoas → `pessoas.json` (do YAML: `title`, `subtitle`, `sortby`,
     `about.image`, `about.links`; do corpo: seções "Instituição", "Áreas de
     Atuação", "Atuação no Projeto"; a categoria vem da pasta). Copiar fotos de
     `pessoas/*/fotos/` para `public/fotos/pessoas/`.
   - `.bib` mais recente → `publicacoes.json`.
   - patentes, grupos, vídeos, páginas, home e configurações do site
     (`_quarto.yml`) → JSON correspondentes.
   - cada notícia antiga (`noticias/posts/<pasta>/index.qmd`) → um arquivo
     `content/noticias/<aaaa-mm-dd>-<slug>.md` (seção 6.5), com as imagens da
     pasta movidas para `public/noticias/<id>/`. Pastas antigas sem data
     completa no nome (ex.: `202504-...`) usam a `date` do front matter.
   - imagens usadas (`images/`, `images/grupos/`, capas de vídeos e notícias) →
     `public/`. **Não copiar** imagens que não são referenciadas em lugar nenhum
     (há várias versões duplicadas `.png`/`.jpeg` e `_v2`); listar para o
     usuário as que ficaram de fora.
   - PDFs em `images/` (ex.: `2026-INTERAS-ProgramaPreliminar.pdf`) → verificar
     se são linkados e, se forem, mover para `public/arquivos/`.
   - Depois de gerar pessoas e publicações, tentar preencher `pessoas` em cada
     publicação cruzando nomes de autores com `pessoas.json`. Só marcar
     correspondências seguras; listar as duvidosas no relatório.
3. Rodar `npm run validar` e gerar um **relatório de migração**
   (`scripts/migracao/RELATORIO.md`) com contagens por tipo (antes × depois),
   campos vazios (ex.: pessoas sem foto, sem Lattes, "Áreas de Atuação" vazias
   como `-`), itens com problema e decisões tomadas.
4. Revisar manualmente uma amostra de cada tipo comparando com o site antigo.
5. Depois de aprovada a migração, os scripts não são mais necessários. Podem
   ficar no repositório como histórico, mas o site **não depende** deles.

**Como foi feita:** `npm run migrar` (`scripts/migracao/migrar.ts`) apaga e
regera `content/*.json`, `content/noticias/` e as pastas de `public/` que
produz, a partir de `_legado/`, e grava `RELATORIO.md` e
`redirecionamentos.json`. **Depois que o conteúdo começar a ser editado à mão,
não rodar `npm run migrar` de novo**: ele sobrescreve tudo. Ajustes pontuais
feitos na migração (tabelas R da notícia "pesquisadores influentes" copiadas do
site no ar, cartões do contato, link Elsevier corrigido) estão documentados no
próprio código e no relatório.

Ignorar na migração: `docs/`, `.Rproj`, `gera_pub_bib*.R`, `ejs/`, `.bib`
antigos, `interas-em-numeros.qmd`, qualquer coisa de preprints e
mulheres INTERAS, `.nojekyll`, `CNAME`.

---

## 9. Visual

> **Atualização (2026-10-23):** o visual Materia foi trocado pelo visual "espectro" (seção
> 9.3). O que as seções 9 e 9.2 dizem sobre Materia, faixa azul de título e `@extend` de
> classes do Bootstrap ficou só como histórico; a organização dos arquivos (9.1) continua valendo.

- Reproduzir o visual atual o mais fielmente possível: tema **Materia** do
  Bootswatch + regras do `custom.scss` e `custom_logo_interas.scss` antigos
  (hero com imagem de fundo e 80vh, blocos com imagem esmaecida à esquerda/
  direita, cartões, cores, tipografia).
- Navbar com logo `logo_pt_transparente.png`, menu à direita, colapsa abaixo de
  `lg`. Rodapé com logo pequena, copyright e ícones.
- Responsivo: conferir em celular (≈ 375px), tablet e desktop.
- Usar o site no ar (www.interas.org) como referência visual durante o
  desenvolvimento. Capturar telas do site antigo e do novo lado a lado nas
  verificações.

### 9.1 Separação total do estilo

Todo o estilo vive em `src/styles/`, separado da estrutura (componentes) e do
conteúdo (`content/`). Organização:

```
src/styles/
├── main.scss            # único ponto de entrada; só importa os demais, na ordem
├── _tokens.scss         # cores, fontes, tamanhos, espaçamentos, sombras, raios, breakpoints
├── _tema.scss           # carrega Bootstrap + Bootswatch Materia, sobrescrevendo variáveis com os tokens
├── _base.scss           # tipografia e elementos HTML gerais
├── _layout.scss         # navbar, rodapé, barra de anúncio, cabeçalho de página, containers
└── componentes/
    ├── _hero.scss
    ├── _destaques.scss  # blocos com imagem esmaecida da home
    ├── _cards.scss
    ├── _pessoas.scss
    ├── _publicacoes.scss
    ├── _noticias.scss
    ├── _grupos.scss
    └── _videos.scss
```

Regras:

- **Nenhum valor visual fixo fora de `_tokens.scss`.** Cores, fontes, tamanhos,
  espaçamentos e sombras são sempre referências a tokens. Expor os tokens
  também como **variáveis CSS** (`:root { --cor-primaria: ... }`).
- **Nada de estilo nos componentes React:** sem `style={{...}}`, sem CSS-in-JS,
  sem cores ou tamanhos no TSX. Componentes usam apenas **classes semânticas**
  (ex.: `className="card-pessoa"`, `className="destaque destaque--imagem-esquerda"`),
  definidas nos arquivos SCSS. Classes utilitárias do Bootstrap só para grade e
  espaçamento básico (`row`, `col-*`, `container`).
- **Nada de estilo no conteúdo:** os JSON não contêm HTML com `style=` nem
  classes visuais.
- Imagens de fundo definidas por conteúdo são passadas como variável CSS
  (`--imagem-fundo`) a partir do dado, nunca como regra fixa no componente.
- Um arquivo SCSS por componente visual, com o mesmo nome do componente.
- Manter o resultado visual idêntico ao do site antigo. A organização acima é
  sobre **onde** o estilo fica, não sobre mudar a aparência.

### 9.2 Como o estilo foi portado (etapa 4)

- **Fonte raiz de 17px** (`$tamanho-fonte-raiz` em `_tokens.scss`): o Quarto
  define `--bs-root-font-size: 17px`, e todos os `rem` do site antigo partem
  disso. Sem isso, tudo fica ~6% menor que o original.
- **Classes do Bootstrap nos componentes:** o TSX usa só classes semânticas
  (`.menu-principal`, `.destaque`, `.card-noticia`...). O visual do Bootstrap/
  Materia vem de `@extend` nos arquivos SCSS (ex.: `.destaque__botao { @extend .btn; @extend .btn-primary; }`). No TSX só entram `row`, `col-*` e
  espaçamentos (`mb-0`).
- **Cabeçalho:** `position: sticky` (anúncio + navbar). O antigo era `fixed-top`
  com o Headroom do Quarto; o efeito é o mesmo sem JavaScript de deslocamento.
- **Menu:** `Navbar.tsx` é um componente de cliente (abre/fecha submenu e o
  menu do celular; fecha com clique fora, Esc ou ao navegar). Não usa o
  JavaScript do Bootstrap.
- **Barra de anúncio:** começa oculta no HTML e aparece no navegador se o
  visitante ainda não a fechou (`localStorage`, chave `anuncio-fechado-<id>`).
- **Blocos de destaque da home:** os pares (2º, 4º...) têm fundo
  `$cor-fundo-alternativo`. No site antigo só o 2º tinha esse fundo (estilo
  inline em um único bloco); a alternância foi escolhida por ser regra e não
  exceção. Para voltar ao original, trocar `&:nth-child(even)` em
  `_destaques.scss`.
- **Âncoras:** `/publicacoes/#artigos` e `/publicacoes/#patentes` (no site antigo
  eram `#articles` e `#patents`). A página de publicações deve usar esses `id`.
- **Estrutura das páginas:** `main.conteudo-principal` não limita a largura;
  cada página envolve seu conteúdo em `<div className="pagina">` (coluna de
  1135px). As páginas de listagem começam com `<FaixaTitulo>` (faixa azul de
  largura total com o `<h1>`), fora dessa coluna.
- **Equipe (etapa 5):** `/equipe/` mostra só pessoas com `ativo: true`;
  `/equipe/[slug]/` é gerada para todas (inclusive inativas, para não quebrar
  links). O perfil mostra, além do que o site antigo mostrava, os grupos e as
  publicações da pessoa (campos `grupos` e `pessoas` das outras coleções). A
  listagem tem breadcrumb, que o site antigo não tinha (CLAUDE.md, seção 7).
- **Publicações (etapa 6, tabela desde o pedido do usuário):** `/publicacoes/` tem a seção `#artigos`
  como **tabela** com as colunas Ano, Título, JCR (`fator_impacto`), Autores e
  Internacional (`colaboracao_internacional`), ordenáveis pelo cabeçalho. O
  título leva direto ao DOI da revista (sem DOI, à página de detalhe). Busca por
  título/autor/periódico e filtro por ano continuam. Antes era uma lista
  com busca, filtro por ano e ordenação. A seção `#patentes` continua. Os
  controles de **grupo, Qualis, citações, JCR mínimo e colaboração internacional
  só aparecem quando algum registro tem esses dados** (hoje todos estão vazios);
  se forem preenchidos em `publicacoes.json`, os controles surgem sozinhos. A página de detalhe liga cada autor ao perfil quando ele é da
  equipe (`src/lib/autores.ts`, usando só as pessoas marcadas em `pessoas`) e
  inclui metadados para o Google Acadêmico. As patentes não têm página
  própria: os detalhes do registro ficam num bloco expansível. O bloco
  "Citação" (BibTeX) das páginas antigas não foi portado.
- **Títulos:** o Quarto usa h1 2rem, h2 1,65rem, h3 1,45rem, h4 1,25rem e peso
  600 em h1–h3 (o Materia usa h2 = 2rem e peso 500). Estão nos tokens
  (`$tamanho-h1`...`$peso-titulo`) e valem para todo o site.
- **Notícias, vídeos e grupos (etapa 7):** as três listagens usam o mesmo
  componente de cliente `FiltroPorCategoria` (barra "Categorias" à direita,
  como no Quarto; no celular fica acima da lista). Os itens são renderizados no
  servidor e passados prontos para ele. Em `/grupos/` o filtro aceita os links
  antigos `?tema=diagnostico` e `#category=intelig%C3%AAncia%20artificial`.
  Na notícia, os títulos do corpo descem um nível (o `#` vira `h2`), porque a
  página já tem o seu `<h1>`. Callouts do Quarto viraram citações (`>`), sem
  a cor de fundo. Os grupos usam abas acessíveis (`Abas`: setas, Home e End).
- **Páginas de texto:** `/sobre-o-interas/` (ver 9.3), `/areas-de-pesquisa/` (ver 9.3) e
  `/contato/`; o contato usa `PaginaTexto` e mostra os `cartoes` de `paginas.json`.
- **Acabamento (etapa 8):** `src/lib/metadados.ts` (`metadadosPagina`) monta
  título, descrição, URL canônica, Open Graph e cartão do Twitter de todas as
  páginas; a imagem de compartilhamento é a da página (foto, capa, imagem da
  notícia) ou, na falta dela, `imagem_compartilhamento` e por último o logo do
  site. `sitemap.xml` (485 URLs) e `robots.txt` saem de `src/app/sitemap.ts` e
  `robots.ts`; `404.html` de `not-found.tsx`. O Google Analytics (`next/script`,
  sem dependência extra) só é carregado em build de produção. O mapa de URLs
  antigas tem 496 entradas e todos os destinos existem em `out/`.
- **Ícone de busca da navbar (histórico):** o site antigo tinha a busca do Quarto; ela não
  faz parte do escopo (CLAUDE.md, seção 3, princípio 7) e não foi portada.

---

### 9.3 Visual "espectro" (atual)

- Origem: protótipo HTML/Tailwind enviado pelo usuário. Foi portado para SCSS com tokens
  (sem Tailwind); os dados fictícios do protótipo **não** foram trazidos (pesquisadores,
  artigos, notícias, estatísticas de exemplo, formulário de contato, passos "Do laboratório ao
  SUS" e "Formação").
- Tokens em `_tokens.scss`: paletas clara e escura (mapas `$paleta-clara`/`$paleta-escura`)
  emitidas como variáveis CSS `--cor-*`; o modo escuro segue o sistema
  (`prefers-color-scheme`) e pode ser forçado com `data-theme` no `<html>`. Os atalhos SCSS
  (`$cor-fundo` etc.) apontam para as variáveis. O logo é invertido no modo escuro (`--filtro-logo`).
- Padrões repetidos em `_mixins.scss`: `sobretitulo`, `titulo-display`, `botao-pilula`,
  `pilula-pequena`, `grade-celulas`, `lista-linhas`.
- `CabecalhoPagina` é o topo de todas as páginas internas: sobretítulo (rótulo do submenu de
  `site.json`), `<h1>` grande e descrição. Substituiu `FaixaTitulo`. **Não há breadcrumb nem
  abas de seção** (removidos a pedido do usuário; o componente `Breadcrumb` foi apagado). A
  lógica de "em que seção do menu estou" está em `src/lib/menu.ts` e também marca o item atual
  na navbar.
- Home, nesta ordem: hero em duas colunas; logo abaixo, o cabeçalho "Linhas de pesquisa"
  (`secao_destaques`) com o **espectro eletromagnético** interativo (pedido do usuário: no topo
  da página); faixa escura da apresentação; as linhas de pesquisa (destaques); nota de
  coordenação; notícias em células; publicações em linhas. `Espectro.tsx` tem três partes:
  `ProvedorEspectro` (envolve a home e guarda a faixa realçada), `Espectro` (desenho + botões,
  que fixam uma faixa) e `LinhasPesquisa` (passar o mouse num destaque realça a faixa dele).
- Equipe: coordenação em cartões grandes; demais categorias em grade de células, com foto
  redonda (ou iniciais, quando não há foto). Publicações: números da produção (calculados),
  artigos em **lista no formato do protótipo** (pedido do usuário em 2026-10-23, substituiu a
  tabela da seção 9.2): título da seção com os anos em pílulas ao lado, busca, e cada artigo
  em uma linha com ano (mono), título (link para o DOI), três primeiros autores + "et al.",
  periódico com volume(número) e páginas, DOI e, à direita, "Publicado em" + data. Clicar no
  cartão (ou no botão da data, pelo teclado) **expande e mostra o resumo**; sem resumo, mostra
  "Não há resumo." (pedido do usuário em 2026-10-23; o link "Detalhes →" saiu). Por isso o
  resumo, já em HTML, vai para o navegador. A página `/publicacoes/[id]/` continua existindo
  (linkada da home e dos perfis). JCR e colaboração internacional aparecem na linha quando preenchidos. A lista é paginada (pedido do usuário em 2026-10-23): 10 por página por padrão, seletor "Artigos por página" (10, 20, 50, 100) e páginas numeradas embaixo; mudar um filtro volta para a página 1. Patentes em cartões.
- Áreas de pesquisa (`/areas-de-pesquisa/`, pedido do usuário em 2026-10-23): índice em
  pílulas e um bloco por área (`BlocoArea.tsx`), com imagem alternando de lado, número, faixa
  do espectro, título, texto, etiquetas e botão. **Os textos vêm de `home.json` (`destaques`)**,
  os mesmos da home, para não haver duas cópias; o subtítulo é `secao_destaques.texto`
  (quando `descricao` da página for `null`). A cor do bloco segue a `faixa` do destaque.
- Grupos (`/grupos/`): **lista em linhas no formato do protótipo** (pedido do usuário em
  2026-10-23, substituiu a grade de cartões): título + tema principal (o primeiro de `temas`,
  com ponto colorido), sigla da `instituicao` em mono, nomes da `coordenacao` + demais temas,
  e "Conhecer →" (`ItemGrupo.tsx`). Cores dos pontos por tema em `_grupos.scss`. O protótipo
  mostrava cidade/UF e palavras-chave, que não existem nos dados. Notícias, vídeos e grupos: filtro em pílulas acima da lista.

## 10. Etapas de execução

Fazer **uma etapa por vez**, mostrar o resultado ao usuário e esperar
aprovação antes de seguir. Fazer commit ao fim de cada etapa.

1. **Preparação** — conferir `_legado/` (seção 8, passo 1), iniciar Git **local** (`git init`,
   sem remoto), criar o `.gitignore` (com `_legado/`, `node_modules/`, `out/`,
   `.next/`), criar o projeto Next.js na raiz sem apagar o `CLAUDE.md`,
   configurar export estático, Bootstrap/Materia/Sass, ESLint e a estrutura de
   pastas.
2. **Esquemas** — `src/lib/esquemas.ts` com todos os esquemas Zod,
   `npm run validar`, `npm run schemas` e `.vscode/settings.json`.
3. **Migração** — scripts da seção 8, relatório, revisão com o usuário.
4. **Layout base** — navbar, rodapé, barra de anúncio, breadcrumbs, estilos
   portados, página inicial a partir de `home.json`.
5. **Equipe** — listagem por categoria e perfis.
6. **Publicações** — lista com busca/filtros (e métricas quando preenchidas),
   páginas de detalhe, patentes.
7. **Notícias, vídeos, grupos e páginas institucionais.**
8. **Acabamento** — 404, sitemap, metadados/Open Graph, Google Analytics,
   acessibilidade (alt em imagens, contraste, navegação por teclado), mapa de
   redirecionamentos.
9. **Verificação final** — `npm run build` sem erros nem avisos, checagem de
   links internos quebrados, comparação visual com o site antigo, contagens
   batendo com o relatório de migração.
10. **Versão em inglês** — pedida pelo usuário em 2026-11-09; plano completo na seção 13.
11. **(Depois, só quando o usuário pedir)** publicação na Vercel, branch nova,
    domínio e redirecionamentos.

---

## 11. Manutenção do site (pedidos do dia a dia ao Claude Code)

Depois de pronto, o usuário vai atualizar o site pedindo ao Claude Code. Siga
estes procedimentos. **Em todos eles:** editar só o que está em `content/` (e
`public/` para imagens), respeitar a ordem de cada arquivo, rodar
`npm run validar` ao final e mostrar ao usuário um resumo do que mudou (itens
incluídos, alterados e ignorados) antes do commit.

### 11.1 Atualizar publicações a partir do Lattes ou de outra fonte

O usuário pode fornecer o currículo Lattes de um pesquisador (XML exportado
pela Plataforma Lattes, PDF ou texto copiado), um `.bib`, uma lista de DOIs ou
outra fonte.

1. Identificar a pessoa em `pessoas.json` (pelo link do Lattes ou pelo nome).
2. Extrair as publicações da fonte. Por padrão, considerar só as que ainda não
   estão na base; se o usuário indicar um período ("os artigos de 2026"),
   respeitar.
3. Para cada uma, checar duplicata (DOI; sem DOI, título normalizado + ano).
   - Se já existe: só acrescentar a pessoa em `pessoas` e completar campos
     vazios (ex.: DOI que faltava). **Nunca sobrescrever** campos preenchidos.
   - Se é nova: criar o registro no formato da seção 6.2, com `fonte`
     indicando a origem e a data.
4. Por padrão incluir apenas **artigos em periódicos**. Outros tipos (eventos,
   capítulos, livros) só se o usuário pedir.
5. Não inventar dados: se faltar DOI, volume ou resumo, deixar `null`. Pode-se
   buscar o DOI ou o resumo em fontes confiáveis (Crossref, site da revista) se
   o usuário autorizar.
6. Relatar: quantas novas, quantas já existiam, quais ficaram sem DOI e
   quaisquer casos duvidosos.

### 11.2 Incluir ou alterar uma pessoa

1. Usar o Lattes (ou os dados fornecidos) para preencher nome, instituição,
   áreas de atuação, link do Lattes e, se houver, ORCID/Scholar.
2. A **categoria e o cargo vêm do usuário** ("vai ser líder de laboratório").
   Se não forem informados, perguntar.
3. Gerar o `slug` a partir do nome, garantindo que seja único.
4. Foto: se o usuário fornecer, salvar em `public/fotos/pessoas/<slug>.jpg`.
5. Se pedido, rodar também o procedimento 11.1 para as publicações da pessoa.
6. Pessoa que saiu do projeto: marcar `"ativo": false` (não apagar, para não
   quebrar links de publicações e grupos), a menos que o usuário peça para
   remover.

### 11.3 Métricas de publicações

Fator de impacto, Qualis, citações e outros indicadores são editados direto em
`publicacoes.json`. Campos novos podem ser criados livremente (a validação os
aceita). Ao preencher em lote, informar a fonte e a data dos valores ao
usuário.

### 11.4 Notícias, vídeos, patentes, grupos e páginas

- **Nova notícia:** criar `content/noticias/<aaaa-mm-dd>-<slug>.md` com o
  cabeçalho da seção 6.5 e o texto em Markdown, e salvar as imagens em
  `public/noticias/<aaaa-mm-dd>-<slug>/`. Se o usuário mandar o texto pronto
  (e-mail, release, documento), manter o conteúdo e só ajustar a formatação
  para Markdown; não reescrever sem pedir.
- **Editar ou remover notícia:** editar ou apagar o arquivo correspondente.
- **Novo vídeo ou patente:** acrescentar em `videos.json` ou `patentes.json`.
- **Grupos e páginas institucionais:** editar `grupos.json` ou `paginas.json`.
- **Aviso no topo do site:** editar `anuncio` em `site.json`.

### 11.4.1 Atualização automática pelo Lattes (desde 2026-12-01)

- Em 2026-12 o CNPq trocou a exibição do Lattes (`busca-cv-lattes.cnpq.br`) e o scriptLattes
  parou de funcionar; a pasta `web_scraping/scriptLattes/` foi removida (está no histórico do Git).
- `web_scraping/get_lattes_data_v2.py` abre cada currículo num Chrome sem janela (Selenium) e lê
  as respostas que a própria página recebe; depois usa as funções de `get_lattes_data.py` (v1,
  que não roda mais sozinho) para atualizar `content/`. A lista de pesquisadores fica no próprio
  arquivo (`PESQUISADORES`: id Lattes, nome, período, grupo). Dependências:
  `web_scraping/requirements.txt` (venv local em `web_scraping/.venv`, fora do Git).
- Diferenças do v1: autores cortados ("et.al") dos artigos novos completados pelo OpenAlex
  (`fonte_autores`); fotos só para quem não tem (o site novo só dá miniaturas); 30 s de pausa
  entre currículos por padrão (`--pausa`), porque o CNPq bloqueia acessos seguidos.
- `.github/workflows/lattes.yml` (pedido do usuário em 2026-12-01): toda segunda-feira às 2h (Brasília; pedido do usuário em 2026-12-03; antes foi toda segunda às 4h e, depois, de segunda a sexta às 3h)
  ou à mão, roda o v2 e, se `npm run validar` passar, faz **commit e push direto na `main`**
  (sem pull request; mudança pedida pelo usuário em 2026-12-01), com o relatório em
  `web_scraping/relatorio-lattes-<data>.md`. Grava a data em `site.json` (`atualizacao_lattes`,
  seção 6.9).

### 11.5 Comandos

- `npm run dev` — ver o site em `http://localhost:3000`.
- `npm run validar` — conferir todos os JSON e as notícias sem gerar o site.
  `npm run validar -- --en` lista cada campo sem tradução para o inglês;
  `npm run validar -- --en-estrito` faz desses campos um erro (seção 13.8).
- `npm run build` — gerar o site. Roda `npm run validar` antes (`prebuild`) e
  falha com mensagem clara se algum dado estiver errado.
- `npm run schemas` — regenerar `content/schemas/` depois de mudar `esquemas.ts`.

---

## 12. Regras de trabalho para o Claude Code

- Não reabrir as decisões da seção 2 por conta própria.
- Não criar CMS, painel administrativo, formulários de edição, banco de dados
  nem funções de servidor.
- Não configurar deploy, Vercel, DNS ou GitHub Actions até o usuário pedir.
- Não adicionar remoto Git nem fazer `push` até o usuário pedir.
- Não modificar o repositório antigo nem nada dentro de `_legado/`.
- Não inventar conteúdo: textos, nomes, cargos e dados vêm do site antigo ou de
  fontes fornecidas pelo usuário. Se algo estiver faltando ou ambíguo,
  perguntar.
- Antes de mudanças estruturais (formato dos JSON, rotas, dependências novas),
  explicar a proposta e esperar o "ok". Se o formato de um JSON mudar,
  atualizar `esquemas.ts`, regenerar os schemas e atualizar a seção 6 deste
  arquivo.     
- Ao terminar cada etapa: rodar o build, conferir no navegador e resumir em
  poucas linhas o que foi feito e o que falta.
- Commits pequenos e descritivos, em português.

---

## 13. Versão em inglês

Pedido do usuário em 2026-11-09: criar a versão em inglês do site. Esta seção
é o plano dessa etapa (seção 10, etapa 10). Siga-a junto com as seções 2, 3 e
12; nada aqui reabre as decisões da seção 2.

### 13.1 Restrições que moldam a solução

- **Export estático** (`output: "export"`): não há servidor, então **não usar
  `middleware.ts`**, detecção de idioma pelo navegador, cookies de idioma nem
  o `i18n` do `next.config` (não funciona com export). Também **não instalar
  `next-intl`** nem outra biblioteca de i18n: um dicionário próprio tipado
  basta e mantém o projeto simples (princípio 7).
- **Conteúdo é dado** (princípio 1): toda tradução de conteúdo fica em
  `content/`, nunca nos componentes.
- **Uma coleção = um arquivo JSON** (princípio 2): as traduções ficam **no
  mesmo item**, não em arquivos paralelos (exceto notícias, ver 13.4).
- Esta versão do Next.js tem mudanças de API: leia o guia em
  `node_modules/next/dist/docs/` antes de mexer em layouts, rotas ou
  `generateStaticParams` (ver bloco ao fim deste arquivo).

### 13.2 URLs

- O português continua **exatamente nas URLs atuais** (raiz), sem prefixo.
- O inglês fica sob **`/en/`**, com nomes de seção traduzidos e os mesmos
  `slug`/`id` dos itens (que nunca mudam, seção 6.0):

| Português               | Inglês                       |
| ----------------------- | ---------------------------- |
| `/`                     | `/en/`                       |
| `/sobre-o-interas/`     | `/en/about/`                 |
| `/equipe/[slug]/`       | `/en/team/[slug]/`           |
| `/alunos/`              | `/en/students/`              |
| `/areas-de-pesquisa/`   | `/en/research-areas/`        |
| `/grupos/[slug]/`       | `/en/groups/[slug]/`         |
| `/publicacoes/[id]/`    | `/en/publications/[id]/`     |
| `/noticias/[id]/`       | `/en/news/[id]/`             |
| `/videos/[slug]/`       | `/en/videos/[slug]/`         |
| `/interas-em-numeros/`  | `/en/interas-in-numbers/`    |
| `/contato/`             | `/en/contact/`               |

- O mapa fica num só lugar, `src/lib/i18n/rotas.ts` (`rota(chave, idioma,
  slug?)`), usado pelo menu, pelos links internos, pelo seletor de idioma,
  pelo sitemap e pelo hreflang. **Nenhum componente monta URL à mão.**
- Links internos escritos no conteúdo (menu de `site.json`, botões de
  `home.json`) continuam com a rota em português; `linkNoIdioma(link, idioma)`
  (mesmo arquivo) os converte para o idioma da página (`/grupos/?tema=x` →
  `/en/groups/?tema=x`). Arquivos de `public/` (caminho com extensão), links
  externos e âncoras ficam como estão. Assim o menu não tem `link_en`: um item
  novo vale para os dois idiomas. `menuNoIdioma` (`src/lib/menu.ts`) aplica isso
  ao menu inteiro.

### 13.3 Estrutura de rotas (dois layouts raiz)

Para ter `<html lang="pt-BR">` e `<html lang="en">` sem servidor, usar dois
layouts raiz:

```
src/app/
├── (pt)/            # grupo de rotas: não aparece na URL
│   ├── layout.tsx   # <html lang="pt-BR">
│   ├── page.tsx, equipe/, grupos/, ...   (as rotas de hoje, movidas para cá)
├── en/
│   ├── layout.tsx   # <html lang="en">
│   ├── page.tsx, team/, groups/, ...
├── sitemap.ts, robots.ts
src/paginas/         # o JSX de cada página, compartilhado pelos dois idiomas
```

- Cada `page.tsx` vira um arquivo fino que só chama o componente de
  `src/paginas/` passando `idioma="pt"` ou `idioma="en"`. A lógica e o
  markup **não podem ser duplicados** entre as duas árvores.
- `generateStaticParams` das rotas `[slug]`/`[id]` é o mesmo nos dois idiomas.
- **Como ficou (etapa 1, 2026-11-09):** cada módulo de `src/paginas/` exporta
  o componente (`{ idioma }`, mais `slug`/`id` nas rotas dinâmicas),
  `metadados(idioma[, slug])` e, nas rotas dinâmicas, `parametros()`. Os
  `page.tsx` só repassam esses valores. O HTML comum (`<html lang>`, anúncio,
  menu, rodapé, Analytics) está em `src/paginas/Documento.tsx`, usado pelos
  dois `layout.tsx`. `CabecalhoPagina` descobre o idioma pelo `caminho` que
  recebe (`idiomaDoCaminho`); os componentes que geram links recebem `idioma`.
- 404: com dois layouts raiz não há um layout único para o `not-found.tsx`.
  Usa-se `src/app/global-not-found.tsx` (opção `experimental.globalNotFound`
  no `next.config.ts`), que monta o documento inteiro com `Documento`. O export
  estático gera um único `404.html`, então o 404 fica **só em português**.
- Os arquivos internos de navegação do Next (`out/**/__next.*.txt`) passaram a
  ter `!KHB0KQ` no nome (o grupo `(pt)` codificado). Não são URLs públicas.
- Links internos dentro de textos em Markdown (ex.: `nota` da home, abas dos
  grupos com `/equipe/<slug>/`): `markdownParaHtml(texto, idioma)` e
  `markdownEmLinha(texto, idioma)` os convertem com `linkNoIdioma` (etapa 3).
  O conteúdo continua escrevendo as rotas em português, também nos campos `_en`.
- `src/app/en/not-found.tsx`: 404 em inglês para `notFound()` chamado dentro de
  `/en/`. Hoje só é usado pelo id provisório das notícias (13.4).
- Trocar de idioma recarrega a página inteira (mudança de layout raiz); isso
  é esperado.

### 13.4 Onde ficam as traduções

**Rótulos de interface** (botões, filtros, cabeçalhos de tabela, "Citações",
"Ver DOI", meses, mensagens vazias, aria-labels, textos dos gráficos etc.):
`src/lib/i18n/rotulos.ts`, um objeto `{ pt: {...}, en: {...} }` tipado de
forma que **faltar uma chave em `en` seja erro de TypeScript**. Mover para lá
os `ROTULOS_TIPO_*` de `formatadores.ts` e os textos fixos hoje espalhados em
`FiltroPublicacoes`, `alunos/page.tsx`, `RedeCoautoria`, `MapaInternacional`,
`Espectro`, `ListaPatentes`, `FiltroPorCategoria`, `publicacoes/page.tsx` e
`interas-em-numeros/page.tsx` (conferir com `grep` se há outros).

**Como ficou (etapa 2, 2026-11-09):** todos os textos fixos de `src/components/`
e `src/paginas/` estão em `rotulos.ts`, agrupados por área (`comum`, `layout`,
`perfil`, `alunos`, `filtroPublicacoes`, `numeros`, `rede`, `mapa`...). Textos com
número ou nome são funções (`contagem(n)`, `fotoDe(nome)`). Componentes de
servidor e de cliente recebem `idioma` e chamam `rotulos(idioma)`; o dicionário
vai junto no JavaScript dos componentes de cliente (é pequeno). Os títulos das
categorias de pessoas e os rótulos dos temas dos grupos **continuam em
`site.json`** (`categorias_pessoas`, `temas_grupos`): já são dados do JSON, então
ganham `titulo_en`/`rotulo_en` na etapa 3, em vez de uma segunda cópia aqui.
O texto do 404 também está em `rotulos.ts`, mas o `404.html` é um só (português).

**Conteúdo dos JSON:** campos com sufixo **`_en`** ao lado do original, no
mesmo item. Exemplos:

```json
{ "slug": "contato", "titulo": "Contato", "titulo_en": "Contact",
  "conteudo": "## Sede do INTERAS\n...", "conteudo_en": "## INTERAS headquarters\n..." }
```

```json
{ "rotulo": "Coordenação e equipe", "rotulo_en": "Coordination and team", "link": "/equipe/" }
```

- Traduzir: `site.json` (descrição, menu, anúncio, rodapé), `home.json`,
  `paginas.json` (todos os textos, incluindo `missao`, `etapas`, `cartoes`),
  `grupos.json` (`titulo`, `resumo`, `temas`, `abas`, `conteudo`),
  `videos.json` (`titulo`, `resumo`, `categorias`, `conteudo`),
  `pessoas.json` (`cargo`, `areas`, `atuacao`), `patentes.json` (`titulo`
  quando estiver em português, `categorias`).
- **Não traduzir:** nomes de pessoas e instituições, siglas (INCT, IPEN,
  CNPq...), `alunos.json` (títulos de trabalhos ficam no original), e
  **`publicacoes.json`** — títulos, resumos e periódicos ficam como foram
  publicados (quase todos já em inglês).
- Categorias e cargos que são valores fixos do esquema (ex.: `categoria` de
  pessoa) se traduzem em `rotulos.ts`, não no JSON.
- Uma função única `traduzir(item, campo, idioma)` em `src/lib/i18n/` lê
  `campo_en` quando `idioma === "en"` e cai no original se estiver vazio.

**Notícias:** a versão em inglês é um arquivo com **o mesmo nome** em
`content/noticias/en/` (mesmo `id`, cabeçalho só com os campos traduzidos:
`titulo`, `resumo`, `categorias`; data e imagem vêm do original). Em `/en/news/`
aparecem **só as notícias traduzidas**; as demais não geram página em inglês
(decisão do usuário em 2026-11-09). Isso vale também para as "últimas
notícias" da home em inglês e para o sitemap.

**Esquemas:** acrescentar os campos `_en` opcionais em `src/lib/esquemas.ts`,
rodar `npm run schemas`, atualizar a seção 6. Ajustar `conteudo.ts` para ler
`content/noticias/en/` e validar que todo arquivo de lá tem um original.

**Como ficou (etapa 3, 2026-11-09):**

- `esquemas.ts` declara cada `_en` explicitamente (auxiliares `en("campo")` e
  `enLista("campo")`). **É traduzível todo campo que tem o irmão `_en` no esquema**;
  não há outra lista. Campos com `_en` hoje:
  - `site.json`: `descricao`, `logo_alt`, `menu[].rotulo` (e `itens[].rotulo`),
    `anuncio.texto`, `rodape.texto`, `categorias_pessoas[].titulo`, `temas_grupos[].rotulo`;
  - `home.json`: `hero.titulo`/`texto`/`botoes[].rotulo`, `apresentacao_sobretitulo`,
    `apresentacao`, `secao_destaques.*`, `destaques[].titulo`/`texto`/`rotulo_faixa`/
    `etiquetas`/`botao.rotulo`, `nota`, `noticias.titulo`, `publicacoes.titulo`;
  - `paginas.json`: `titulo`, `descricao`, `conteudo`, `missao.*`, `etapas.*` (e
    `itens[]`), `cartoes[].titulo`/`conteudo`, `titulo_artigos`, `titulo_patentes`
    (esses três últimos passaram a ser campos formais do esquema);
  - `grupos.json`: `titulo`, `resumo`, `conteudo`, `abas[].titulo`/`conteudo`;
  - `pessoas.json`: `cargo`, `areas`, `atuacao`;
  - `videos.json`: `titulo`, `resumo`, `categorias`, `conteudo`, `links[].rotulo`;
  - `patentes.json`: `titulo`, `categorias`, `conteudo`.
- `src/lib/i18n/traduzir.ts`: `traduzir(item, campo, idioma)` (o tipo só aceita
  campos com `_en`); `localizar(esquema, dados, idioma)` percorre os dados guiado pelo
  esquema e troca cada campo pela versão `_en` preenchida; `verificarTraducoes` dá
  as pendências e os erros de tamanho das listas.
- `conteudoNoIdioma(idioma)` (`conteudo.ts`) é o conteúdo que as páginas leem: em
  português é o próprio `carregarConteudo()`; em inglês, os campos traduzidos e só as
  notícias com versão em inglês (título, resumo, categorias e texto delas). As
  consultas (`paginaPorSlug`, `equipePorCategoria`, `gruposDaPessoa`...) recebem o
  idioma. Campo `_en` vazio = a página em inglês mostra o português.
- Sem nenhuma notícia traduzida, a home em inglês esconde a seção de notícias e
  `/en/news/` mostra um aviso. O export estático exige ao menos uma página em
  `/en/news/[id]/`, então `parametros` devolve o id provisório `_sem-noticias`, que
  responde 404 (`notFound`, com `noindex`); ele some com a primeira notícia traduzida.
- `web_scraping/get_lattes_data.py` regrava os itens inteiros, então preserva os
  `_en`. As patentes novas que ele cria vêm só em português; o relatório lista a
  tradução pendente.

### 13.5 Formatação por idioma

- `formatadores.ts`, `GraficoBarras`, `interas-em-numeros`, `publicacoes/[id]`
  e as ordenações com `localeCompare` recebem o idioma em vez de `"pt-BR"`
  fixo (`"pt-BR"` / `"en"`). Datas em inglês: "Sep 24, 2026".
- Plurais ("1 citação / 3 citações") via `rotulos.ts`, não com `if` no
  componente.
- **Como ficou:** `LOCALE` (`rotas.ts`) dá o código do `Intl` de cada idioma;
  `formatadores.ts` tem `formatarData`, `formatarDataLonga`, `formatarNumero`,
  `formatarJcr`, `formatarCitacoes` e `compararTexto`, todos com o idioma. Ficam
  em `"pt-BR"` de propósito: as funções de ordem dos arquivos (`conteudo.ts`) e a
  ordem dos nós da rede de coautoria (`rede.ts`), da qual dependem as posições
  do desenho. O mapa-múndi em inglês troca os nomes de `mapa-mundi.json`
  (português) pelos de `Intl.DisplayNames` no build.

### 13.6 SEO e navegação

- `metadadosPagina` (`src/lib/metadados.ts`) recebe o idioma e gera
  `alternates.languages` com `pt-BR`, `en` e `x-default` (→ pt-BR), e
  `openGraph.locale` (`pt_BR` / `en_US`).
- `sitemap.ts` lista as URLs dos dois idiomas com os `alternates`.
- **Seletor de idioma** (PT | EN) na `Navbar`, que leva à **página
  equivalente** no outro idioma (via `rotas.ts`). Se a página não existir no
  outro idioma (notícia não traduzida), leva à listagem.
  **Feito em 2026-11-09** (antecipado a pedido do usuário): `SeletorIdioma`, no fim do
  menu, depois de "INTERAS em números" (`Navbar.tsx`; estilo `.seletor-idioma` em
  `_layout.scss`). `caminhoEquivalente(caminho, destino, existe)` e `secaoDoCaminho`
  ficam em `rotas.ts`; a lista de notícias traduzidas vem do `Documento`. O clique
  mantém `?filtros` e `#âncora`. No celular, o seletor aparece dentro do menu aberto.
- Logo: hoje é `logo_pt_transparente.png`. Se existir versão em inglês,
  usar `logo_en` em `site.json`; se não, perguntar ao usuário.
- **Como ficou (etapa 5, 2026-11-09):** `src/lib/i18n/versoes.ts` diz em que idiomas
  cada página existe (`versoesDaPagina`; notícia sem tradução só em português) e monta o
  hreflang (`idiomasAlternativos`: `pt-BR`, `en` e `x-default` → português).
  `metadadosPagina` usa isso em `alternates.languages` e põe `og:locale` (`pt_BR` /
  `en_US`) e `og:locale:alternate`. O `sitemap.xml` lista as páginas dos dois idiomas
  (1.970 URLs em 2026-11-09), cada uma com as versões alternativas. Logo: nenhum
  arquivo do projeto nem de `_legado/images/` tem versão em inglês (todos com o texto
  em português); pendente com o usuário.

### 13.7 Como traduzir

- Inglês acadêmico natural, não literal; manter o tom institucional.
- Termos fixos (manter consistentes; ampliar a lista se surgirem outros):
  INCT → "National Institute of Science and Technology (INCT)";
  "Radiações na Saúde" → "Radiation in Health";
  "líder de laboratório" → "laboratory leader";
  "bolsista" → "fellow"; "iniciação científica" → "undergraduate research";
  "pós-doutorado" → "postdoctoral".
- **Não inventar conteúdo** (seção 12): traduzir só o que existe. Ao final
  de cada lote, listar para o usuário os termos em que houve dúvida.
- Traduções feitas pelo Claude Code devem ser **revisadas pelo usuário**:
  mostrar um resumo por arquivo antes do commit.

### 13.8 Validação

- `npm run validar` passa a **avisar** (sem falhar) quantos campos traduzíveis
  estão sem `_en`, por arquivo e item. Com `npm run validar -- --en-estrito`
  esses avisos viram erro (usar antes de publicar).
- **Como ficou:** por padrão, uma linha por arquivo ("pessoas.json: 259 campos sem
  tradução em 93 itens") e a contagem de notícias sem versão em inglês; a lista por
  item e campo sai com `npm run validar -- --en`. O `--en-estrito` não conta as
  notícias sem tradução (não ter versão em inglês é permitido).
- Checar também que nenhum link em `/en/` aponta para rota em português, e
  que não sobrou texto em português nas páginas `/en/` (procurar no `out/en/`
  por palavras comuns: " de ", "ção", "ões", "Página").

### 13.9 Etapas (uma por vez, com aprovação e commit ao fim de cada uma)

1. **Estrutura** (feita em 2026-11-09): `(pt)/` + `en/`, `src/paginas/`, `rotas.ts`, `rotulos.ts`
   com o português; `/en/` ainda mostrando português. Conferir que o site em
   português ficou **idêntico** (mesmas URLs no `out/`). `rotulos.ts` tem por
   enquanto só os textos do layout e do 404 (completado na etapa 2).
2. **Rótulos** (feita em 2026-11-09): extrair todos os textos fixos dos componentes para
   `rotulos.ts` e preencher `en`. Formatação por idioma (13.5).
3. **Esquemas** (feita em 2026-11-09): campos `_en`, notícias em `content/noticias/en/`,
   `traduzir()`, avisos do validador.
4. **Tradução do conteúdo** (feita em 2026-11-09; `validar -- --en-estrito` passa), em lotes revisados pelo usuário: `site.json` e
   `home.json` → `paginas.json` → `grupos.json` → `pessoas.json` →
   `videos.json` e `patentes.json` → notícias.
5. **SEO e seletor** (feita em 2026-11-09, menos o logo em inglês): hreflang, Open Graph, sitemap, seletor de idioma, logo.
6. **Verificação**: `npm run build` sem erros, `validar -- --en-estrito`,
   links internos, navegação completa nos dois idiomas no `npm run dev`.

### 13.10 Manutenção depois da versão em inglês

Acrescenta-se à seção 11:
- Ao **incluir ou alterar** conteúdo traduzível (página, grupo, pessoa,
  vídeo, notícia), perguntar ao usuário se deve traduzir já. Se ele não
  responder, deixar o `_en` vazio (o validador avisa) e listar o pendente.
- Ao alterar um texto em português que já tem `_en`, avisar que a tradução
  ficou desatualizada e propor a atualização.